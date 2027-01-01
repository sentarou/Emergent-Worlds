"""Private controls for queuing gifts. Always bound to a separate loopback socket."""
import argparse
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile
import threading

import archive
import gifts

PAGE = Path(__file__).with_name("web") / "keeper.html"


def private_file(path, text):
    """Write only to a fresh, owner-readable file, then replace the shortcut atomically."""
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf8",
                                     delete=False) as fp:
        fp.write(text)
    os.replace(fp.name, path)


def shortcut(directory, port, token):
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token) or not 0 < port < 65536:
        raise ValueError("Parámetros de acceso directo no válidos.")
    path = directory / "Gifts.html"
    url = f"http://127.0.0.1:{port}/#key={token}"
    private_file(path, f"""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="referrer" content="no-referrer"><title>Emergent Worlds · Regalos</title>
<body style="background:#10151d;color:white"><script>location.replace({json.dumps(url)})</script>
<a style="color:#efca88" rel="noreferrer" href="{url}">Abrir panel privado de regalos</a></body></html>""")
    return path


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data):
        html = isinstance(data, bytes)
        body = data if html else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ("text/html" if html else "application/json")+"; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                         "img-src data:; connect-src 'self'; frame-ancestors 'none'; "
                         "base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        host = self.headers.get('Host', '')
        origin = self.headers.get('Origin')
        if (not re.fullmatch(r'127\.0\.0\.1:\d{1,5}', host)
                or origin is not None and origin != 'http://' + host
                or self.headers.get("Sec-Fetch-Site", "none") not in ("same-origin", "none")):
            self.reply(403, {"error": "Usa el acceso directo privado en este ordenador."})
            return False
        auth = self.headers.get('Authorization', '').encode()
        if not secrets.compare_digest(auth, self.server.authorization):
            self.reply(401, {"error": "Abre el acceso directo actual Gifts.html para iniciar sesión."})
            return False
        return True

    def do_GET(self):
        if self.path == '/':
            return self.reply(200, PAGE.read_bytes())
        if self.path != '/api/status':
            return self.reply(404, {"error": "Página desconocida."})
        if not self.authorized():
            return
        try:
            with closing(archive.connect(True)) as db:
                db.execute("BEGIN")
                world = archive.latest(db)
                people = [p for p in archive.residents(db, world['tick']) if not p.get('died')]
                records = gifts.history(db)
        except (sqlite3.Error, TypeError):
            return self.reply(503, {"error": "El mundo está iniciando. Inténtalo de nuevo en breve."})
        self.reply(200, dict(world=world, people=people, resources=gifts.RESOURCES,
                             personal=gifts.PERSONAL, gifts=records))

    def do_POST(self):
        if self.path != '/api/gifts':
            return self.reply(404, {"error": "Página desconocida."})
        if not self.authorized():
            return
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Envía JSON."})
        length = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[0-9]{1,4}", length) or not 1 <= int(length) <= 1024:
            return self.reply(413, {"error": "Longitud de solicitud no válida."})
        try:
            body = json.loads(self.rfile.read(int(length)))
            if not isinstance(body, dict) or set(body) != {'resource','amount','pid','request_id'}:
                raise ValueError("Se esperaba un regalo y un ID de solicitud.")
            with closing(archive.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                record = gifts.enqueue(db, **body)
        except (TypeError, json.JSONDecodeError, UnicodeDecodeError, RecursionError):
            return self.reply(400, {"error": "Solicitud de regalo no válida."})
        except ValueError as exc:
            return self.reply(400, {"error": str(exc)})
        except sqlite3.Error:
            return self.reply(503, {"error": "Mundo no disponible. Reintenta con la misma solicitud."})
        self.reply(200, {"gift": record})


def server(port, token):
    http = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    http.authorization = ("Bearer " + token).encode()
    return http


@contextmanager
def desktop(directory):
    token = secrets.token_urlsafe(32)
    with server(0, token) as http:
        path = shortcut(directory, http.server_port, token)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            yield path
        finally:
            http.shutdown()
            path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=17882)
    parser.add_argument('--forwarded-port', type=int, help='local port on the viewing computer')
    args = parser.parse_args()
    directory = archive.DB.parent
    keyfile = directory / '.keeper-key'
    if not keyfile.exists():
        private_file(keyfile, secrets.token_urlsafe(32))
    token = keyfile.read_text().strip()
    with server(args.port, token) as http:
        shortcut(directory, args.forwarded_port or http.server_port, token)
        http.serve_forever()


if __name__ == '__main__':
    main()
