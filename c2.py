"""CONTROLLER C2 program. Run: python c2.py [MODEL_URL]"""
import json, sys, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 9102
MODEL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"


class Controller2:
    ACTIONS = ("update", "add", "delete",)

    def handle(self, action, form):
        if action not in self.ACTIONS:
            return 404, {"error": "action not supported by C2"}
        if not str(form.get("item", "")).strip():
            return 400, {"error": "item is required"}
        if action != "delete":
            try:
                form["qty"] = float(form.get("qty", ""))
            except (ValueError, TypeError):
                return 400, {"error": "quantity must be a number"}
        return self.send(action, form)

    def send(self, action, form):
        try:
            url = f"{MODEL}/api/{action}"
            body = json.dumps(form).encode()
            with urllib.request.urlopen(url, body, timeout=8) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)
        except OSError:
            return 503, {"error": "Model is not reachable"}


PAGE = """<!doctype html><meta charset="utf-8"><title>C2</title>
<style>body{font:15px sans-serif;margin:18px}input,button{padding:5px;
margin:3px}</style><h3>C2 - Bar Chart Controller</h3>
<input id="item" placeholder="Item name">
<input id="qty" placeholder="Quantity"><br>
<button onclick="go('update')">Update</button>
<button onclick="go('add')">Add item</button>
<button onclick="go('delete')">Delete item</button>
<p id="msg"></p>
<script>
async function go(a){
const r=await fetch("/"+a,{method:"POST",
body:JSON.stringify({item:item.value,qty:qty.value})});
const d=await r.json();
msg.textContent=r.ok?"Accepted by Model":"Error: "+d.error;
msg.style.color=r.ok?"green":"red";
}
</script>"""


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, kind, text):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(text.encode())

    def do_GET(self):
        self.reply(200, "text/html", PAGE)

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", 0))
            form = dict(json.loads(self.rfile.read(size)))
            status, out = controller.handle(self.path.strip("/"), form)
        except (ValueError, TypeError):
            status, out = 400, {"error": "malformed request"}
        self.reply(status, "application/json", json.dumps(out))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    controller = Controller2()
    print(f"C2 running on port {PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
