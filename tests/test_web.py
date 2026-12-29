import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from vitrine import web


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.path == "/hang-up":
                self.connection.close()
                return
            code = int(self.path.strip("/"))
            self.send_response(code)
            self.end_headers()
            self.wfile.write(b'{"ok": true}' if code == 200 else b"nope")

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def test_success(server):
    assert web.request("POST", f"{server}/200", data={"a": 1}, publishes=True) == {"ok": True}


@pytest.mark.parametrize(
    "path, publishes, error",
    [
        ("422", True, web.Refused),
        ("503", True, web.Uncertain),
        ("503", False, web.Refused),
        ("hang-up", True, web.Uncertain),
        ("hang-up", False, web.Refused),
    ],
)
def test_failures(server, path, publishes, error):
    with pytest.raises(error):
        web.request("POST", f"{server}/{path}", form={"a": "1"}, publishes=publishes)
