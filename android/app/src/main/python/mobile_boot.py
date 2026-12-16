"""Android bootstrap: start the Rento HTTP server inside the APK process."""
import os
import threading


def start(db_path, web_root, export_root, port=8765):
    import server as srv

    srv.WEB_ROOT = web_root
    srv.EXPORT_ROOT = export_root
    os.makedirs(export_root, exist_ok=True)
    httpd = srv.make_server(db_path, "127.0.0.1", int(port))
    threading.Thread(target=httpd.serve_forever, name="rento-http", daemon=True).start()
    return True
