"""Свой маленький сервер для проверок: отдаёт куски, переадресует, рвёт связь и отвечает отказами, как GitHub."""
import http.server
import threading


class Server:
    """answers — {путь: функция(запрос) либо данные}. seen — всё, о чём просили: (путь, заголовки)."""

    def __init__(self, answers):
        self.answers, self.seen, self.links = answers, [], 0          # links — сколько раз к нам подключались
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def setup(self):
                outer.links += 1
                super().setup()

            def do_GET(self):
                outer.seen.append((self.path, dict(self.headers)))
                a = outer.answers.get(self.path)
                if a is None:
                    return self.send(404, b"")
                a(self) if callable(a) else self.file(a)

            def do_POST(self):
                self.body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                self.do_GET()

            def send(self, code, body, **headers):
                self.send_response(code)
                for k, v in headers.items():
                    self.send_header(k.replace("_", "-"), str(v))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def file(self, data, cut=None):
                """Кусок по Range; cut — столько байт отдать и оборвать связь."""
                r = self.headers.get("Range")
                at, end = 0, len(data) - 1
                if r:
                    a, b = r.split("=")[1].split("-")
                    at, end = int(a), min(int(b), len(data) - 1) if b else len(data) - 1
                    if at >= len(data):
                        return self.send(416, b"")
                part = data[at:end + 1]
                self.send_response(206 if r else 200)
                if r:
                    self.send_header("Content-Range", "bytes %d-%d/%d" % (at, end, len(data)))
                self.send_header("Content-Length", str(len(part)))
                self.end_headers()
                self.wfile.write(part if cut is None else part[:cut])
                if cut is not None and cut < len(part):
                    self.wfile.flush()
                    self.close_connection = True

            def to(self, path):
                self.send(302, b"", Location=path)

        class Quiet(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, *a):         # наша же сторона закрыла связь на полуслове: так и задумано
                pass

        self.http = Quiet(("127.0.0.1", 0), Handler)
        self.url = "http://127.0.0.1:%d" % self.http.server_port
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.http.shutdown()
        self.http.server_close()
