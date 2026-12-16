"""Shared GitHub Releases update logic for desktop and Android."""
import hashlib
import http.server
import json
import os
import socketserver
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mobile"))
import rento_core as core
import service as mobile_service


def _rel(tag, names, draft=False, prerelease=False, body="notes"):
    return {
        "tag_name": tag,
        "draft": draft,
        "prerelease": prerelease,
        "html_url": f"https://github.com/adhamelzamel1-hash/Rento/releases/tag/{tag}",
        "body": body,
        "assets": [{"name": n, "browser_download_url": f"https://example.test/{n}",
                    "size": 123, "digest": "sha256:abc"} for n in names],
    }


class VersionTest(unittest.TestCase):
    def test_normalized_comparison(self):
        self.assertEqual(core.version_tuple("4.1"), (4, 1, 0))
        self.assertEqual(core.version_tuple("v4.1.0"), (4, 1, 0))
        self.assertEqual(core.version_tuple("android-v4.1"), (4, 1, 0))
        self.assertGreater(core.version_tuple("v4.10.0"), core.version_tuple("v4.9.9"))
        self.assertEqual(core.version_tuple(None), (0, 0, 0))

    def test_latest_display(self):
        self.assertEqual(core.select_update_release([_rel("v4.0.0", ["Rento-4.0.exe"])], "4.0", ".exe")["latest"], "4.0.0")
        self.assertEqual(core.select_update_release([_rel("android-v4.0", ["Rento-4.0.apk"])], "4.0", ".apk")["latest"], "4.0")


class SelectReleaseTest(unittest.TestCase):
    def test_desktop_ignores_android_assets_and_picks_highest_exe(self):
        releases = [
            _rel("v3.0.0", ["Rento-3.0.exe"]),
            _rel("android-v4.9", ["Rento-4.9.apk"]),
            _rel("v4.0.0", ["Rento-4.0.exe", "checksums.txt"]),
        ]
        r = core.select_update_release(releases, "3.5", ".exe")
        self.assertTrue(r["available"])
        self.assertEqual(r["latest"], "4.0.0")
        self.assertEqual(r["name"], "Rento-4.0.exe")
        self.assertEqual(r["url"], "https://example.test/Rento-4.0.exe")
        self.assertEqual(r["url_page"], "https://github.com/adhamelzamel1-hash/Rento/releases/tag/v4.0.0")
        self.assertEqual(r["size"], 123)

    def test_android_ignores_desktop_assets(self):
        releases = [
            _rel("v4.5.0", ["Rento-4.5.exe"]),
            _rel("android-v4.0", ["Rento-4.0.apk"]),
        ]
        r = core.select_update_release(releases, "4.0-android", ".apk")
        self.assertFalse(r["available"])
        self.assertEqual(r["latest"], "4.0")
        self.assertEqual(r["name"], "Rento-4.0.apk")
        r2 = core.select_update_release(releases, "3.9-android", ".apk")
        self.assertTrue(r2["available"])

    def test_same_version_not_available(self):
        releases = [_rel("v4.1.0", ["Rento-4.1.exe"])]
        self.assertFalse(core.select_update_release(releases, "4.1", ".exe")["available"])
        self.assertFalse(core.select_update_release(releases, "4.1.0", ".exe")["available"])

    def test_skips_draft_and_prerelease(self):
        releases = [
            _rel("v5.0.0", ["Rento-5.0.exe"], draft=True),
            _rel("v4.9.0", ["Rento-4.9.exe"], prerelease=True),
            _rel("v4.1.0", ["Rento-4.1.exe"]),
        ]
        r = core.select_update_release(releases, "4.0", ".exe")
        self.assertEqual(r["latest"], "4.1.0")

    def test_no_matching_release(self):
        r = core.select_update_release([_rel("android-v4.1", ["Rento-4.1.apk"])], "4.0", ".exe")
        self.assertFalse(r["available"])
        self.assertIsNone(r["latest"])
        r2 = core.select_update_release([], "4.0", ".apk")
        self.assertFalse(r2["available"])

    def test_bad_payload_shapes_ignored(self):
        releases = [None, "x", {}, {"tag_name": "v9.0.0", "assets": None},
                    _rel("v4.1.0", ["RENTO-4.1.EXE"])]
        r = core.select_update_release(releases, "4.0", ".exe")
        self.assertEqual(r["name"], "RENTO-4.1.EXE")


class _Server:
    def __init__(self, routes):
        self.routes = routes
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                status, body = outer.routes.get(self.path, (404, b"missing"))
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def base(self):
        return f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class NetworkTest(unittest.TestCase):
    def test_github_update_info_fetches_json(self):
        payload = json.dumps([_rel("v4.2.0", ["Rento-4.2.exe"])]).encode("utf-8")
        srv = _Server({"/releases": (200, payload)})
        try:
            r = core.github_update_info("4.1", ".exe", api_url=srv.base + "/releases")
            self.assertTrue(r["available"])
            self.assertEqual(r["latest"], "4.2.0")
            self.assertEqual(r["name"], "Rento-4.2.exe")
        finally:
            srv.close()

    def test_download_verifies_size_and_sha256(self):
        data = b"MZ" + b"payload" * 20000
        digest = "sha256:" + hashlib.sha256(data).hexdigest()
        srv = _Server({"/Rento-4.2.exe": (200, data)})
        try:
            with tempfile.TemporaryDirectory() as td:
                dest = os.path.join(td, "sub", "Rento-4.2.exe")
                calls = []
                path = core.download_update_file(srv.base + "/Rento-4.2.exe", dest,
                                                 expected_size=len(data), expected_digest=digest,
                                                 progress=lambda got, total: calls.append((got, total)))
                self.assertEqual(path, dest)
                with open(path, "rb") as fh:
                    self.assertEqual(fh.read(), data)
                self.assertFalse(os.path.exists(dest + ".part"))
                self.assertTrue(calls)
                self.assertEqual(calls[-1], (len(data), len(data)))
        finally:
            srv.close()

    def test_download_rejects_bad_hash_and_size(self):
        data = b"not-an-exe" * 100
        srv = _Server({"/bad": (200, data)})
        try:
            with tempfile.TemporaryDirectory() as td:
                dest = os.path.join(td, "update.exe")
                with self.assertRaises(ValueError):
                    core.download_update_file(srv.base + "/bad", dest, expected_digest="sha256:" + "0" * 64)
                self.assertFalse(os.path.exists(dest))
                self.assertFalse(os.path.exists(dest + ".part"))
                with self.assertRaises(ValueError):
                    core.download_update_file(srv.base + "/bad", dest, expected_size=len(data) + 1)
                self.assertFalse(os.path.exists(dest))
        finally:
            srv.close()


class SwapScriptTest(unittest.TestCase):
    def test_script_retries_and_restarts(self):
        text = core.update_swap_script(r"C:\Apps\Rento.exe", r"C:\Temp\RentoUpdate\Rento-4.2.exe")
        self.assertIn('set "OLD=C:\\Apps\\Rento.exe"', text)
        self.assertIn('set "NEW=C:\\Temp\\RentoUpdate\\Rento-4.2.exe"', text)
        self.assertIn('move /Y "%NEW%" "%OLD%"', text)
        self.assertIn('start "" "%OLD%"', text)
        self.assertIn('del "%~f0"', text)
        self.assertIn("\r\n", text)

    def test_script_clears_pyinstaller_env_before_restart(self):
        text = core.update_swap_script(r"C:\Apps\Rento.exe", r"C:\Temp\RentoUpdate\Rento-4.2.exe")
        start = text.index('start "" "%OLD%"')
        for name in ("_PYI_ARCHIVE_FILE", "_PYI_APPLICATION_HOME_DIR", "_PYI_PARENT_PROCESS_LEVEL"):
            self.assertIn(f'set "{name}="', text)
            self.assertLess(text.index(f'set "{name}="'), start)

    def test_child_env_drops_pyinstaller_vars(self):
        env = {"PATH": "x", "_PYI_APPLICATION_HOME_DIR": r"C:\Temp\_MEI1",
               "_PYI_ARCHIVE_FILE": r"C:\Apps\Rento.exe", "_PYI_PARENT_PROCESS_LEVEL": "1",
               "_MEIPASS": r"C:\Temp\_MEI1", "_meipass2": "2"}
        out = core.update_child_env(env)
        self.assertEqual(out, {"PATH": "x"})


class MobileServiceTest(unittest.TestCase):
    def test_update_check_uses_core_and_wraps_errors(self):
        with mock.patch.object(mobile_service.core, "github_update_info",
                               return_value={"available": False}) as m:
            self.assertEqual(mobile_service.update_check(), {"available": False})
            args, kwargs = m.call_args
            self.assertEqual(args[0], mobile_service.APP_VERSION)
            self.assertEqual(args[1], ".apk")
        with mock.patch.object(mobile_service.core, "github_update_info", side_effect=OSError("offline")):
            with self.assertRaises(mobile_service.ApiError) as cm:
                mobile_service.update_check()
            self.assertEqual(cm.exception.status, 502)
            self.assertIn("GitHub:", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
