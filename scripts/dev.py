"""Serve the website locally, choosing the next port if one is busy."""

import errno
import hashlib
import io
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


RELOAD_SCRIPT = b"""<script>
(() => {
  let revision;
  async function check() {
    try {
      const response = await fetch('/__dev_revision', {cache: 'no-store'});
      if (!response.ok) return;
      const next = await response.text();
      if (revision !== undefined && revision !== next) location.reload();
      revision = next;
    } catch (_) { /* Retry when the local server returns. */ }
  }
  check();
  setInterval(check, 1000);
})();
</script>"""


class DevHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def send_head(self):
        path = self.path.split('?', 1)[0]
        if path == '/__dev_revision':
            root = Path(self.directory)
            digest = hashlib.sha256()
            for file in sorted(root.rglob('*')):
                if any(part.startswith('.') or part in ('node_modules', '__pycache__')
                       for part in file.relative_to(root).parts):
                    continue
                try:
                    if not file.is_file():
                        continue
                    stat = file.stat()
                except FileNotFoundError:
                    continue
                digest.update(f'{file.relative_to(root)}:{stat.st_mtime_ns}:{stat.st_size}'.encode())
            content = digest.hexdigest().encode()
        else:
            file = Path(self.translate_path(self.path))
            if file.is_dir():
                file = file / 'index.html'
            if file.suffix.lower() != '.html' or not file.is_file():
                return super().send_head()
            content = file.read_bytes().replace(b'</body>', RELOAD_SCRIPT + b'</body>')
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain' if path == '/__dev_revision' else 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        return io.BytesIO(content)

    def log_message(self, format, *args):
        if self.path.split('?', 1)[0] != '/__dev_revision':
            super().log_message(format, *args)


def main():
    root = Path(__file__).resolve().parent.parent
    handler = partial(DevHandler, directory=str(root))
    for port in range(4173, 4273):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), handler)
            break
        except OSError as error:
            if error.errno != errno.EADDRINUSE:
                raise
    else:
        raise SystemExit("No available local port between 4173 and 4272.")

    if port != 4173:
        print(f"Port 4173 is busy; using port {port} instead.", flush=True)
    print(f"Website: http://127.0.0.1:{port}\nPress Ctrl+C to stop.", flush=True)
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
