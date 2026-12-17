"""Offline tests for Jiritsu per-sequence output isolation, overflow recovery, and 2.03 read_file CLI."""
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
import zve10_common as common
import zve10_jiritsu as jit
import zve10_read_file_jiritsu as rfj
import zve10_terminal_server as server


class JiritsuOutputIsolationTests(unittest.TestCase):
    def make_backend(self):
        camera = Mock()
        camera.dev = Mock()
        backend = jit.JiritsuBackend(camera, Path('.'), '2.03')
        backend.started = True
        return backend

    def test_root_daemon_script_isolates_seq_and_caps_output(self):
        with tempfile.TemporaryDirectory() as folder:
            camera = Mock()
            camera._sendAdjustControlPacket.return_value = bytes(4)
            b = jit.JiritsuBackend(camera, folder, '2.03')

            def fake_read(cam, path, limit):
                if path == '/version.txt':
                    return b.expected
                if path == b.ram + '/ready':
                    return b'Uid:\t0\t0\t0\t0\n'
                raise RuntimeError('GET_FILE status 0x10000006')

            with patch.object(jit, 'read_file', side_effect=fake_read), \
                 patch.object(jit, 'upload_verified'), \
                 patch.object(common, 'restore_owner'):
                b.start()
            script = (Path(folder) / 'root-daemon.sh').read_text(encoding='utf-8')
            self.assertIn("__zv_seq=$(cat '" + b.ram + "/go')", script)
            self.assertIn("rm -f '" + b.ram + "'/output.* '" + b.ram + "/output.tmp'", script)
            self.assertIn(f'-gt {jit.SHELL_OUTPUT_LIMIT}', script)
            self.assertIn('__ZV_OVERFLOW__:%s', script)
            self.assertIn(f'"{b.ram}/output.$__zv_seq"', script)

    def test_stale_large_output_cannot_poison_subsequent_command_or_close(self):
        """Model delayed daemon (sleep 1) leaving stale >64 KiB output.1 while close() polls output.2."""
        b = self.make_backend()
        files = {}
        polls = []
        seq2_polls = 0

        def fake_jcmd(cam, code, data=b''):
            return b''

        def fake_upload(cam, path, data):
            files[path] = data
            if path == b.ram + '/go':
                seq = data.decode().strip()
                if seq == '1':
                    # Simulate >64 KiB file left at output.1
                    files[b.ram + '/output.1'] = b'X' * 70000

        def fake_read(cam, path, max_bytes):
            nonlocal seq2_polls
            polls.append(path)
            if path in ('/tmp/jiritsu/run.sh', '/tmp/jiritsu/libJit.so', '/tmp/jiritsu/out.txt'):
                raise RuntimeError('GET_FILE status 0x10000006')
            if path == b.ram + '/output.2':
                seq2_polls += 1
                if seq2_polls < 3:
                    # Daemon still sleeping; output.1 is still >64 KiB, output.2 not written yet.
                    raise RuntimeError('GET_FILE status 0x10000006')
                return b'__ZV_CMD_2__\n\n__ZV_RC__:0\n'
            if path in files:
                body = files[path]
                if len(body) > max_bytes:
                    raise RuntimeError('response larger than --max-bytes (%d)' % max_bytes)
                return body
            raise RuntimeError('GET_FILE status 0x10000006')

        with patch.object(jit, 'jcmd', side_effect=fake_jcmd), \
             patch.object(jit, 'upload_verified', side_effect=fake_upload), \
             patch.object(jit, 'read_file', side_effect=fake_read):
            with self.assertRaises(common.RecoverableCommandError):
                b.command('shell', 'dmesg')
            # Now close() runs command #2; it must poll output.2 and never hit stale output.1.
            b.close()

        self.assertTrue(b.status['loader_files_removed'])
        self.assertFalse(b.started)
        self.assertIn(b.ram + '/output.1', polls)
        self.assertIn(b.ram + '/output.2', polls)
        self.assertGreaterEqual(seq2_polls, 3)

    def test_camera_overflow_marker_raises_recoverable_error(self):
        b = self.make_backend()
        with patch.object(jit, 'jcmd'), \
             patch.object(jit, 'upload_verified'), \
             patch.object(jit, 'read_file',
                          return_value=b'__ZV_CMD_1__\n__ZV_OVERFLOW__:81920\n__ZV_RC__:0\n'):
            with self.assertRaisesRegex(common.RecoverableCommandError, '81920 bytes produced'):
                b.command('shell', 'dmesg')

    def test_pre_io_rejection_raises_recoverable_value_error(self):
        b = self.make_backend()
        with patch.object(jit, 'upload_verified') as up:
            with self.assertRaises(common.RecoverableCommandError) as ctx:
                b.command('shell', 'kill 1')
            self.assertIsInstance(ctx.exception, ValueError)
            up.assert_not_called()


class ServerRecoveryTests(unittest.TestCase):
    def _write_req(self, session: Path, name: str, payload: dict) -> Path:
        req = session / 'requests' / name
        req.write_text(json.dumps(payload), encoding='utf-8')
        return session / 'responses' / name

    def _run_serve_with_commands(self, backend_name: str, side_effect, requests_list):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / 'sess'
            (session / 'requests').mkdir(parents=True)
            (session / 'responses').mkdir(parents=True)
            fake_cam = Mock()
            fake_cam.dev = Mock()
            fake_backend = Mock()
            fake_backend.status = {'backend': backend_name, 'loader_files_removed': True}

            def fake_connect(callback, driver='libusb'):
                callback(fake_cam)

            def feed_requests():
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    st_file = session / 'state.json'
                    if st_file.exists():
                        st = json.loads(st_file.read_text(encoding='utf-8'))
                        if st.get('state') == 'ready':
                            break
                    time.sleep(0.02)
                for idx, payload in enumerate(requests_list):
                    name = f'{idx:032x}.json'
                    resp = self._write_req(session, name, payload)
                    wait_end = time.monotonic() + 5
                    while time.monotonic() < wait_end:
                        if resp.exists():
                            break
                        st = json.loads((session / 'state.json').read_text(encoding='utf-8'))
                        if st.get('state') in ('closed', 'failed'):
                            return
                        time.sleep(0.02)

            t = threading.Thread(target=feed_requests, daemon=True)
            t.start()
            fw = '2.03' if backend_name == 'jiritsu' else '2.02'
            with patch.object(server, 'IDLE_TIMEOUT', 5), \
                 patch.object(common, 'connect', side_effect=fake_connect), \
                 patch.object(common, 'check_version'), \
                 patch.object(common, 'drain'), \
                 patch.object(common, 'command', side_effect=side_effect), \
                 patch.object(jit, 'JiritsuBackend', return_value=fake_backend):
                try:
                    server.serve(
                        session,
                        write_mode=True,
                        allow_module_ops=False,
                        driver='libusb',
                        backend_name=backend_name,
                        firmware=fw,
                        authorized_exec=(backend_name == 'jiritsu'),
                    )
                except Exception:
                    pass
            t.join(timeout=5)
            state = json.loads((session / 'state.json').read_text(encoding='utf-8'))
            responses = [
                json.loads((session / 'responses' / f'{idx:032x}.json').read_text(encoding='utf-8'))
                for idx in range(len(requests_list))
                if (session / 'responses' / f'{idx:032x}.json').exists()
            ]
            return state, responses

    def test_recoverable_error_keeps_session_ready_for_next_command_and_close(self):
        calls = [
            common.RecoverableCommandError('Shell output exceeded 61440 bytes'),
            {'name': 'shell', 'command': 'echo ok', 'exit_code': 0, 'output': 'ok\n'},
        ]
        state, responses = self._run_serve_with_commands(
            'jiritsu',
            calls,
            [
                {'action': 'shell', 'command': 'dmesg'},
                {'action': 'shell', 'command': 'echo ok'},
                {'action': 'close'},
            ],
        )
        self.assertEqual(state['state'], 'closed')
        self.assertTrue(state['service_returned'])
        self.assertEqual(state['commands_completed'], 1)
        self.assertTrue(responses[0]['recoverable'])
        self.assertIn('61440', responses[0]['error'])
        self.assertEqual(responses[1]['output'], 'ok\n')
        self.assertTrue(responses[2]['accepted'])

    def test_timeout_and_202_stream_overflow_still_fail_closed(self):
        for backend_name, exc in (
            ('jiritsu', TimeoutError('Root command timed out')),
            ('jiritsu', RuntimeError('USB transport error')),
            ('terminal', RuntimeError('Terminal output exceeded 131072 bytes')),
        ):
            with self.subTest(backend=backend_name, exc=type(exc).__name__):
                state, responses = self._run_serve_with_commands(
                    backend_name,
                    [exc],
                    [
                        {'action': 'shell', 'command': 'dmesg'},
                        {'action': 'shell', 'command': 'echo should-not-run'},
                    ],
                )
                self.assertEqual(state['state'], 'failed')
                self.assertEqual(len(responses), 1)
                self.assertIn('error', responses[0])
                self.assertNotIn('recoverable', responses[0])


class ReadFileJiritsuVersionTests(unittest.TestCase):
    def test_check_version_accepts_202_and_203_via_get_file(self):
        cam = Mock()
        for ver in (b'30110_05.2025031501\n', b'30110_06.2026060501\n'):
            with patch.object(rfj, 'read_file', return_value=ver) as rf:
                self.assertEqual(rfj.check_version(cam), ver.strip())
                rf.assert_called_once_with(cam, '/version.txt', 64)
        with patch.object(rfj, 'read_file', return_value=b'99999_00.0000000000\n'):
            with self.assertRaises(RuntimeError):
                rfj.check_version(cam)


if __name__ == '__main__':
    unittest.main()
