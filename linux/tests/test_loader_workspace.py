import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
import zve10_jiritsu as jit
import zve10_loader_workspace as lw


class Store:
    """Fake firmware workspace: missing paths raise the GET_FILE absent status."""

    def __init__(self, files=None):
        self.files = dict(files or {})
        self.reads = []

    def __call__(self, camera, path, limit):
        self.reads.append(path)
        if path == '/version.txt':
            return jit.FIRMWARES['2.03']
        if path in self.files:
            return self.files[path]
        raise RuntimeError('GET_FILE status 0x10000006')


def camera(events, store):
    cam = Mock()

    def command(group, code, data):
        events.append((code, data))
        if code == 16 and data.startswith(b'\0\xff\0'):
            store.files.clear()          # fake firmware: write triggers cleanup
        return bytes(4)

    cam._sendAdjustControlPacket.side_effect = command
    return cam


class LoaderWorkspaceTests(unittest.TestCase):
    def test_inspect_reports_every_path_without_writing(self):
        payload = lw.load_loader()
        store = Store({lw.PATHS[0]: b'script', lw.PATHS[1]: payload})
        with patch.object(jit, 'read_file', side_effect=store), \
             patch.object(jit, 'jcmd') as jcmd:
            rows = lw.inspect_workspace(Mock())
            jcmd.assert_not_called()
        self.assertEqual([row['path'] for row in rows], list(lw.PATHS))
        self.assertEqual([row['exists'] for row in rows], [True, True, False])
        self.assertEqual(rows[0]['bytes'], 6)
        self.assertTrue(rows[1]['matches_loader'])
        self.assertEqual(len(store.reads), 3)   # no early stop

    def test_inspect_flags_an_unknown_loader(self):
        store = Store({lw.PATHS[1]: b'not our loader'})
        with patch.object(jit, 'read_file', side_effect=store):
            rows = lw.inspect_workspace(Mock())
        self.assertTrue(rows[1]['exists'])
        self.assertFalse(rows[1]['matches_loader'])

    def test_prepare_requires_two_exact_versions_before_mount(self):
        with patch.object(jit, 'read_file', return_value=b'wrong'), \
             patch.object(jit, 'jcmd') as jcmd:
            with self.assertRaisesRegex(RuntimeError, 'exact firmware'):
                lw.prepare(Mock(), '2.03')
            jcmd.assert_not_called()

    def test_reset_mounts_writes_cleanup_and_triggers_without_readback(self):
        payload = lw.load_loader()
        store = Store({lw.PATHS[0]: b'old script', lw.PATHS[1]: payload})
        events = []
        cam = camera(events, store)
        with patch.object(jit, 'read_file', side_effect=store), \
             patch.object(jit, 'upload_verified') as upload:
            lw.prepare(cam, '2.03')
            result = lw.reset_workspace(cam, timeout=1, sleep=0)
        self.assertEqual(result['result'], 'reset-ok')
        self.assertTrue(result['requires_power_cycle'])
        self.assertIn(b'while :; do sleep 60; done\n', lw.CLEANUP)
        self.assertEqual([code for code, _ in events], [2, 15, 16])
        self.assertEqual(events[1][1], b'\0' + lw.LOADER.encode('ascii') + b'\0')
        self.assertTrue(events[2][1].startswith(b'\0\xff\0'))
        self.assertTrue(events[2][1].endswith(payload))
        self.assertNotIn(18, [code for code, _ in events])
        upload.assert_called_once_with(cam, lw.PATHS[0], lw.CLEANUP)

    def test_reset_refuses_an_unknown_existing_loader(self):
        store = Store({lw.PATHS[1]: b'unknown payload'})
        events = []
        cam = camera(events, store)
        with patch.object(jit, 'read_file', side_effect=store), \
             patch.object(jit, 'upload_verified') as upload:
            with self.assertRaisesRegex(RuntimeError, 'refusing to overwrite'):
                lw.reset_workspace(cam, timeout=0)
        upload.assert_not_called()
        self.assertEqual(events, [])

    def test_reset_stops_when_cleanup_script_readback_fails(self):
        payload = lw.load_loader()
        store = Store({lw.PATHS[0]: b'old script', lw.PATHS[1]: payload})
        events = []
        cam = camera(events, store)
        with patch.object(jit, 'read_file', side_effect=store), \
             patch.object(jit, 'upload_verified',
                          side_effect=RuntimeError('Upload readback mismatch')):
            with self.assertRaisesRegex(RuntimeError, 'readback'):
                lw.reset_workspace(cam, timeout=0)
        self.assertNotIn(16, [code for code, _ in events])

    def test_reset_without_residue_is_a_noop(self):
        store = Store()
        events = []
        cam = camera(events, store)
        with patch.object(jit, 'read_file', side_effect=store), \
             patch.object(jit, 'upload_verified') as upload:
            result = lw.reset_workspace(cam, timeout=0)
        self.assertEqual(result['result'], 'nothing-to-reset')
        upload.assert_not_called()
        self.assertEqual(events, [])

    def test_reset_timeout_reports_remaining_paths(self):
        payload = lw.load_loader()
        store = Store({lw.PATHS[0]: b'old script', lw.PATHS[1]: payload,
                       lw.PATHS[2]: b'loader log'})
        cam = Mock()
        cam._sendAdjustControlPacket.return_value = bytes(4)   # never clears
        with patch.object(jit, 'read_file', side_effect=store), \
             patch.object(jit, 'upload_verified'):
            result = lw.reset_workspace(cam, timeout=0)
        self.assertEqual(result['result'], 'reset-unconfirmed')
        self.assertEqual(result['remaining'], list(lw.PATHS))

    def test_cli_refuses_reset_without_cold_boot_confirmation(self):
        with patch.object(sys, 'argv', ['zve10_loader_workspace.py', 'reset']):
            with self.assertRaises(SystemExit):
                lw.main()

    def test_cli_exits_nonzero_when_reset_is_unconfirmed(self):
        payload = lw.load_loader()
        store = Store({lw.PATHS[0]: b'old script', lw.PATHS[1]: payload})
        cam = Mock()
        cam._sendAdjustControlPacket.return_value = bytes(4)   # never clears
        with patch.object(sys, 'argv', ['x', 'reset', '--confirm-cold-boot',
                                        '--timeout', '0']), \
             patch.object(jit, 'read_file', side_effect=store), \
             patch.object(jit, 'upload_verified'), \
             patch.object(lw.common, 'connect',
                          side_effect=lambda done, driver: done(cam)):
            with self.assertRaises(SystemExit) as caught:
                lw.main()
        self.assertEqual(caught.exception.code, 1)

    def test_cli_inspect_returns_normally(self):
        store = Store()
        cam = Mock()
        with patch.object(sys, 'argv', ['x', 'inspect']), \
             patch.object(jit, 'read_file', side_effect=store), \
             patch.object(jit, 'jcmd'), \
             patch.object(lw.common, 'connect',
                          side_effect=lambda done, driver: done(cam)) as connect:
            lw.main()                                          # no SystemExit
        connect.assert_called_once()


if __name__ == '__main__':
    unittest.main()
