"""Offline tests for the owner-authorized single-file upload action."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
import zve10_common as common
import zve10_jiritsu as jit
import zve10_terminal_client as client
import zve10_upload as upload

TOKEN = 'a' * 32 + '.bin'


class FakeBackend:
    ram = '/tmp_network/zve10-0123456789ab'


class FakeCamera:
    dev = object()


class TerminalCamera(FakeCamera):
    def __init__(self):
        self.writes = []

    def writeFile(self, path, data):
        self.writes.append((path, data))


def make_session(folder: Path, data: bytes, token: str = TOKEN) -> Path:
    session = folder / 'session'
    (session / 'uploads').mkdir(parents=True)
    (session / 'uploads' / token).write_bytes(data)
    return session


class ValidationTests(unittest.TestCase):
    def check(self, data=b'payload', **overrides):
        with tempfile.TemporaryDirectory() as folder:
            session = make_session(Path(folder), data)
            request = {
                'action': 'upload-file', 'dest': '/setting/zvc/test.bin',
                'source': TOKEN, 'sha256': hashlib.sha256(data).hexdigest(),
                'mode': '600',
            }
            request.update(overrides)
            return upload._validate(request, session)

    def test_rejects_foreign_paths(self):
        for dest in ('/etc/ld.so.preload', '/setting/other/x', '/setting/zvc/../x',
                     '/setting/zvc/', '/setting/zvm/', '/setting/zvc/a/b/c',
                     '/setting/zvc//x', 'setting/zvc/x'):
            with self.subTest(dest=dest), self.assertRaises(ValueError):
                self.check(dest=dest)

    def test_accepts_scope_paths(self):
        for dest in ('/setting/zvc/zvc_fl4.ko', '/setting/zvc/stage-ab12/0',
                     '/setting/zvm/libzvm_preload.so', '/setting/zvm/stage-1234/0'):
            with self.subTest(dest=dest):
                self.assertEqual(self.check(dest=dest)[0], dest)

    def test_rejects_bad_mode_token_digest(self):
        for field, value in (('mode', '777'), ('source', 'x.bin'),
                             ('source', '../' + TOKEN), ('sha256', '0' * 63)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check(**{field: value})

    def test_rejects_size_and_hash_mismatch(self):
        with self.assertRaises(ValueError):
            self.check(data=b'x' * (upload.MAX_BYTES + 1))
        self.assertEqual(len(self.check(data=b'x' * 70000)[2]), 70000)
        with self.assertRaises(ValueError):
            self.check(sha256='b' * 64)


class DispatchTests(unittest.TestCase):
    def run_dispatch(self, data=b'payload', write_mode=True, backend=None, readback=None):
        with tempfile.TemporaryDirectory() as folder:
            session = make_session(Path(folder), data)
            request = {
                'action': 'upload-file', 'dest': '/setting/zvc/stage-ab12/0',
                'source': TOKEN, 'sha256': hashlib.sha256(data).hexdigest(),
                'mode': '600',
            }
            with patch.object(jit, 'upload_verified') as verified, \
                 patch.object(common, 'command',
                              return_value={'exit_code': 0, 'output': ''}) as command, \
                 patch.object(common, 'read_path',
                              return_value=(0, data if readback is None else readback)):
                result = upload.dispatch(FakeCamera(), request, session, write_mode,
                                         backend or FakeBackend())
            return result, verified, command

    def test_happy_path_uploads_once_and_verifies(self):
        result, verified, command = self.run_dispatch()
        self.assertEqual(result['dest'], '/setting/zvc/stage-ab12/0')
        self.assertEqual(result['bytes'], 7)
        self.assertEqual(result['chunks'], 1)
        self.assertTrue(result['readback'])
        self.assertEqual(verified.call_count, 1)
        _, path, data = verified.call_args.args
        self.assertTrue(path.startswith('/tmp_network/zve10-'))
        self.assertTrue(path.endswith('/upload-' + 'a' * 32))
        self.assertEqual(data, b'payload')
        line = command.call_args.args[2]
        self.assertIn('busybox cp', line)
        self.assertIn('busybox chmod 600', line)
        self.assertIn('busybox mv -f', line)
        self.assertIn('busybox rm -f', line)
        self.assertIn("'/setting/zvc/stage-ab12/0'", line)
        self.assertIn("'/setting/zvc/stage-ab12/0.zvu-aaaaaaaa'", line)

    def test_jiritsu_multichunk_upload_verifies_sha_and_promotes_atomically(self):
        data = bytes((i * 31) & 0xff for i in range(150 * 1024))
        expected_sha = hashlib.sha256(data).hexdigest()
        cmds = []

        def fake_cmd(dev, label, cmd, timeout):
            cmds.append(cmd)
            if cmd.startswith('busybox sha256sum '):
                return {'exit_code': 0, 'output': expected_sha + '  /setting/zvc/stage-ab12/0.zvu-aaaaaaaa\n'}
            return {'exit_code': 0, 'output': ''}

        with tempfile.TemporaryDirectory() as folder:
            session = make_session(Path(folder), data)
            request = {
                'action': 'upload-file', 'dest': '/setting/zvc/stage-ab12/0',
                'source': TOKEN, 'sha256': expected_sha, 'mode': '644',
            }
            with patch.object(jit, 'upload_verified') as verified, \
                 patch.object(common, 'command', side_effect=fake_cmd), \
                 patch.object(common, 'read_path', return_value=(0, data)):
                result = upload.dispatch(FakeCamera(), request, session, True, FakeBackend())
        self.assertEqual(result['chunks'], 3)
        self.assertEqual(result['bytes'], len(data))
        self.assertTrue(result['readback'])
        self.assertEqual(verified.call_count, 3)
        self.assertEqual(b''.join(c.args[2] for c in verified.call_args_list), data)
        self.assertTrue(all(len(c.args[2]) <= upload.CHUNK_BYTES for c in verified.call_args_list))
        self.assertIn('ZV_POLL=0.02', cmds[0])
        self.assertEqual(cmds[-1], 'ZV_POLL=1')
        self.assertTrue(any('busybox sha256sum' in c for c in cmds))
        self.assertTrue(any('busybox mv -f' in c for c in cmds))

    def test_jiritsu_large_multichunk_uses_chunked_readback(self):
        data = b'Z' * (300 * 1024)
        expected_sha = hashlib.sha256(data).hexdigest()
        backend = FakeBackend()
        read_calls = []

        def fake_chunks(path, size, chunk_kib=256):
            read_calls.append((path, size, chunk_kib))
            return data

        backend.read_regular_chunks = fake_chunks

        def fake_cmd(dev, label, cmd, timeout):
            if cmd.startswith('busybox sha256sum '):
                return {'exit_code': 0, 'output': expected_sha + '  tmp\n'}
            return {'exit_code': 0, 'output': ''}

        with tempfile.TemporaryDirectory() as folder:
            session = make_session(Path(folder), data)
            request = {
                'action': 'upload-file', 'dest': '/setting/zvc/big.bin',
                'source': TOKEN, 'sha256': expected_sha, 'mode': '644',
            }
            with patch.object(jit, 'upload_verified'), \
                 patch.object(common, 'command', side_effect=fake_cmd), \
                 patch.object(common, 'read_path') as rp:
                result = upload.dispatch(FakeCamera(), request, session, True, backend)
        self.assertTrue(result['readback'])
        self.assertEqual(read_calls, [('/setting/zvc/big.bin', len(data), 256)])
        rp.assert_not_called()

    def test_jiritsu_staged_sha_mismatch_leaves_dest_untouched_and_cleans_tmp(self):
        data = b'A' * (70 * 1024)
        expected_sha = hashlib.sha256(data).hexdigest()
        cmds = []

        def fake_cmd(dev, label, cmd, timeout):
            cmds.append(cmd)
            if cmd.startswith('busybox sha256sum '):
                return {'exit_code': 0, 'output': '0' * 64 + '  tmp\n'}
            return {'exit_code': 0, 'output': ''}

        with tempfile.TemporaryDirectory() as folder:
            session = make_session(Path(folder), data)
            request = {
                'action': 'upload-file', 'dest': '/setting/zvc/test.bin',
                'source': TOKEN, 'sha256': expected_sha, 'mode': '644',
            }
            with patch.object(jit, 'upload_verified'), \
                 patch.object(common, 'command', side_effect=fake_cmd):
                with self.assertRaisesRegex(RuntimeError, 'staged upload sha256 mismatch'):
                    upload.dispatch(FakeCamera(), request, session, True, FakeBackend())
        self.assertFalse(any('busybox mv -f' in c for c in cmds))
        self.assertTrue(any('busybox rm -f' in c and 'test.bin.zvu-' in c for c in cmds))
        self.assertEqual(cmds[-1], 'ZV_POLL=1')

    def test_requires_write_mode_and_jiritsu(self):
        result, _, _ = self.run_dispatch(write_mode=False)
        self.assertIn('owner-authorized-write', result['error'])
        result, _, _ = self.run_dispatch(backend=type('B', (), {})())
        self.assertIn('not supported', result['error'])

    def test_terminal_backend_uses_filecontrol_write(self):
        data = b'payload'
        with tempfile.TemporaryDirectory() as folder:
            session = make_session(Path(folder), data)
            request = {
                'action': 'upload-file', 'dest': '/setting/zvc/stage-ab12/0',
                'source': TOKEN, 'sha256': hashlib.sha256(data).hexdigest(),
                'mode': '600',
            }
            camera = TerminalCamera()
            with patch.object(common, 'command',
                              return_value={'exit_code': 0, 'output': ''}) as command, \
                 patch.object(common, 'read_path', return_value=(0, data)):
                result = upload.dispatch(camera, request, session, True, None)
        self.assertEqual(camera.writes, [('/setting/zvc/stage-ab12/0.zvu-aaaaaaaa', data)])
        self.assertTrue(result['readback'])
        line = command.call_args.args[2]
        self.assertIn('busybox chmod 600', line)
        self.assertIn('busybox mv -f', line)
        self.assertNotIn('busybox cp', line)

    def test_terminal_multichunk_upload_verifies_sha_and_promotes(self):
        data = b'T' * (130 * 1024)
        expected_sha = hashlib.sha256(data).hexdigest()

        def fake_cmd(dev, label, cmd, timeout):
            if cmd.startswith('busybox sha256sum '):
                return {'exit_code': 0, 'output': expected_sha + '  tmp\n'}
            return {'exit_code': 0, 'output': ''}

        with tempfile.TemporaryDirectory() as folder:
            session = make_session(Path(folder), data)
            request = {
                'action': 'upload-file', 'dest': '/setting/zvc/mod.so',
                'source': TOKEN, 'sha256': expected_sha, 'mode': '644',
            }
            camera = TerminalCamera()
            with patch.object(common, 'command', side_effect=fake_cmd), \
                 patch.object(common, 'read_path', return_value=(0, data)):
                result = upload.dispatch(camera, request, session, True, None)
        self.assertEqual(result['chunks'], 3)
        self.assertEqual(len(camera.writes), 3)
        self.assertEqual(b''.join(chunk for _, chunk in camera.writes), data)
        self.assertTrue(result['readback'])

    def test_validation_error_is_structured_not_fatal(self):
        with tempfile.TemporaryDirectory() as folder:
            session = make_session(Path(folder), b'payload')
            request = {'action': 'upload-file', 'dest': '/etc/passwd',
                       'source': TOKEN,
                       'sha256': hashlib.sha256(b'payload').hexdigest(), 'mode': '600'}
            result = upload.dispatch(FakeCamera(), request, session, True, FakeBackend())
            self.assertIn('error', result)

    def test_readback_mismatch_stops(self):
        with self.assertRaises(RuntimeError):
            self.run_dispatch(readback=b'other')


class ClientStagingTests(unittest.TestCase):
    def test_stage_upload_writes_session_copy_and_removes_it(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / 'session'
            session.mkdir()
            source = Path(folder) / 'payload.bin'
            source.write_bytes(b'hello')
            captured = {}

            def fake_submit(session_dir, payload, timeout=45.0):
                captured['session'] = session_dir
                captured['payload'] = payload
                staged = session_dir / 'uploads' / payload['source']
                captured['staged_exists'] = staged.is_file()
                captured['staged_bytes'] = staged.read_bytes()
                return {'action': 'upload-file', 'dest': payload['dest'], 'readback': True}

            with patch.object(client, 'submit', side_effect=fake_submit):
                result = client.stage_upload(session, source, '/setting/zvc/x', '644')
            self.assertEqual(result['dest'], '/setting/zvc/x')
            self.assertEqual(captured['payload']['sha256'],
                             hashlib.sha256(b'hello').hexdigest())
            self.assertEqual(captured['payload']['mode'], '644')
            self.assertTrue(captured['staged_exists'])
            self.assertEqual(captured['staged_bytes'], b'hello')
            self.assertFalse(any((session / 'uploads').iterdir()))

    def test_stage_upload_size_bounds(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / 'session'
            session.mkdir()
            source = Path(folder) / 'big.bin'
            source.write_bytes(b'x' * (70 * 1024))
            with patch.object(client, 'submit', return_value={'action': 'upload-file', 'readback': True}):
                res = client.stage_upload(session, source, '/setting/zvc/big.bin', '644')
            self.assertTrue(res['readback'])
            source.write_bytes(b'x' * (1024 * 1024 + 1))
            with self.assertRaises(ValueError):
                client.stage_upload(session, source, '/setting/zvc/big.bin', '644')


if __name__ == '__main__':
    unittest.main()
