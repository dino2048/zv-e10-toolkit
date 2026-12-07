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
            self.check(data=b'x' * 65537)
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
        self.assertTrue(result['readback'])
        self.assertEqual(verified.call_count, 1)
        _, path, data = verified.call_args.args
        self.assertTrue(path.startswith('/tmp_network/zve10-'))
        self.assertTrue(path.endswith('/upload-' + 'a' * 32))
        self.assertEqual(data, b'payload')
        line = command.call_args.args[2]
        self.assertIn('busybox cp', line)
        self.assertIn('busybox chmod 600', line)
        self.assertIn('busybox rm -f', line)
        self.assertIn("'/setting/zvc/stage-ab12/0'", line)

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
        self.assertEqual(camera.writes, [('/setting/zvc/stage-ab12/0', data)])
        self.assertTrue(result['readback'])
        line = command.call_args.args[2]
        self.assertIn('busybox chmod 600', line)
        self.assertNotIn('busybox cp', line)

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


if __name__ == '__main__':
    unittest.main()
