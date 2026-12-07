"""MODEL program - canteen sales data. Run: python model.py"""
import json, math, sqlite3, sys, threading, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8000
DB = sys.argv[1] if len(sys.argv) > 1 else "canteen.db"


class Model:
    def __init__(self, path):
        self._observers = set()
        self._lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS sales("
                         "item TEXT PRIMARY KEY, qty REAL NOT NULL)")
        if not self._db.execute("SELECT COUNT(*) FROM sales").fetchone()[0]:
            self._db.executemany("INSERT INTO sales VALUES (?,?)",
                                 [("Tea", 10), ("Coffee", 20), ("Juice", 30)])
            self._db.commit()

    def attach(self, url):
        with self._lock:
            self._observers.add(url)

    def detach(self, url):
        with self._lock:
            self._observers.discard(url)

    def get_data(self):
        with self._lock:
            rows = self._db.execute(
                "SELECT item, qty FROM sales ORDER BY rowid").fetchall()
        items = [{"item": i, "qty": q} for i, q in rows]
        return {"items": items, "total": sum(q for _, q in rows)}

    @staticmethod
    def _check(qty):
        qty = float(qty)
        if not math.isfinite(qty) or qty < 0 or qty > 1000000:
            raise ValueError("quantity must be between 0 and 1000000")
        return qty

    def _write(self, sql, args, missing):
        with self._lock:
            changed = self._db.execute(sql, args).rowcount
            self._db.commit()
        if not changed:
            raise ValueError(missing)
        self.notify()

    def update(self, item, qty):
        self._write("UPDATE sales SET qty=? WHERE item=?",
                    (self._check(qty), item), "unknown item")

    def add(self, item, qty):
        item = str(item).strip()
        if not 0 < len(item) <= 20:
            raise ValueError("item name must have 1 to 20 characters")
        self._write("INSERT OR IGNORE INTO sales VALUES (?,?)",
                    (item, self._check(qty)), "item already exists")

    def delete(self, item):
        self._write("DELETE FROM sales WHERE item=?", (item,), "unknown item")

    def notify(self):
        with self._send_lock:
            body = json.dumps(self.get_data()).encode()
            with self._lock:
                targets = list(self._observers)
            for url in targets:
                try:
                    urllib.request.urlopen(url, body, timeout=2).close()
                except OSError:
                    self.detach(url)


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/data":
            self.reply(model.get_data())
        else:
            self.reply({"error": "not found"}, 404)

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(size))
            if self.path == "/api/register":
                model.attach(req["callback"])
                return self.reply(model.get_data())
            if self.path == "/api/update":
                model.update(req["item"], req["qty"])
            elif self.path == "/api/add":
                model.add(req["item"], req["qty"])
            elif self.path == "/api/delete":
                model.delete(req["item"])
            else:
                return self.reply({"error": "not found"}, 404)
            self.reply({"ok": True})
        except (ValueError, KeyError, TypeError) as e:
            self.reply({"error": str(e)}, 400)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    model = Model(DB)
    print(f"Model running on port {PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
