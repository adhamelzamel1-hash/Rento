"""Android bootstrap: start the Rento HTTP server inside the APK process."""
import os
import threading


def start(db_path, web_root, export_root, port=8765, collection_test=False):
    import server as srv
    import service

    srv.WEB_ROOT = web_root
    srv.EXPORT_ROOT = export_root
    service.TEST_BUILD = bool(collection_test)
    if collection_test:
        service.APP_VERSION = "4.1-test-android"
    os.makedirs(export_root, exist_ok=True)
    httpd = srv.make_server(db_path, "127.0.0.1", int(port))
    threading.Thread(target=httpd.serve_forever, name="rento-http", daemon=True).start()
    return True
