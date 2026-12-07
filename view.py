"""VIEW program. Run: python view.py sheet|pie|bar [MODEL_URL] [MY_HOST]"""
import json, sys, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORTS = {"sheet": 9001, "pie": 9002, "bar": 9003}
KIND = sys.argv[1] if len(sys.argv) > 1 else "sheet"
MODEL = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8000"
HOST = sys.argv[3] if len(sys.argv) > 3 else "127.0.0.1"


class View:
    def __init__(self):
        self.data = {"items": [], "total": 0}
        self.online = False
        self.version = 0
        self.cond = threading.Condition()

    def show(self, data=None, online=True):
        with self.cond:
            changed = online != self.online
            if data is not None and data != self.data:
                self.data, changed = data, True
            self.online = online
            if changed:
                self.version += 1
                self.cond.notify_all()

    def subscribe(self):
        callback = f"http://{HOST}:{PORTS[KIND]}/notify"
        body = json.dumps({"callback": callback}).encode()
        while True:
            try:
                url = MODEL + "/api/register"
                with urllib.request.urlopen(url, body, timeout=2) as r:
                    self.show(json.load(r))
            except (OSError, ValueError):
                self.show(online=False)
            time.sleep(2)

    def wait(self, seen):
        with self.cond:
            if self.version == seen:
                self.cond.wait(timeout=10)
            state = dict(self.data, online=self.online)
            return state, self.version


PAGE = """<!doctype html><meta charset="utf-8"><title>View</title>
<style>body{font:15px sans-serif;margin:18px}td,th{border:1px solid #999;
padding:4px 16px}table{border-collapse:collapse}</style>
<h3>__TITLE__</h3><p id="st"></p><div id="out"></div>
<script>
const KIND="__KIND__", COL=["#3b6fb6","#d9773a","#48a35a","#8a5bb5","#c44"];
const safe=s=>s.replace(/[&<>"]/g,c=>"&#"+c.charCodeAt(0)+";");
function draw(d){
st.textContent=d.online?"Model: ONLINE":"Model: OFFLINE (last known data)";
st.style.color=d.online?"green":"red";
const a=d.items,t=d.total||1,max=Math.max(1,...a.map(x=>x.qty));
let h="";
if(KIND=="sheet"){
h="<table><tr><th>Item</th><th>Qty</th></tr>"+a.map(x=>
`<tr><td>${safe(x.item)}</td><td>${x.qty}</td></tr>`).join("")+
`<tr><th>Total</th><th>${d.total}</th></tr></table>`;
}else if(KIND=="pie"){
let s=0;
const g=a.map((x,i)=>{const p=s/t*100;s+=x.qty;
return `${COL[i%5]} ${p}% ${s/t*100}%`}).join();
h=`<div style="width:190px;height:190px;border-radius:50%;
background:conic-gradient(${g||"#ddd 0 100%"})"></div>`+a.map((x,i)=>
`<p style="color:${COL[i%5]}">&#9632; ${safe(x.item)}:
${(x.qty/t*100).toFixed(1)}%</p>`).join("");
}else{
h='<div style="display:flex;gap:22px;align-items:flex-end;height:230px">'+
a.map((x,i)=>`<div style="text-align:center"><div style="width:48px;
height:${x.qty/max*180}px;background:${COL[i%5]}"></div>
${safe(x.item)}<br>${x.qty}</div>`).join("")+"</div>";
}
out.innerHTML=h;
}
new EventSource("/events").onmessage=e=>draw(JSON.parse(e.data));
</script>"""


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/notify":
            return self.send_error(404)
        size = int(self.headers.get("Content-Length", 0))
        view.show(json.loads(self.rfile.read(size)))
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        if self.path == "/":
            title = {"sheet": "Data Sheet View", "pie": "Pie Chart View",
                     "bar": "Bar Chart View"}[KIND]
            page = PAGE.replace("__TITLE__", title).replace("__KIND__", KIND)
            self.send("text/html", page)
        elif self.path == "/state":
            state = dict(view.data, online=view.online)
            self.send("application/json", json.dumps(state))
        elif self.path == "/events":
            self.stream()
        else:
            self.send_error(404)

    def send(self, kind, text):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(text.encode())

    def stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        seen = -1
        try:
            while True:
                state, seen = view.wait(seen)
                self.wfile.write(f"data: {json.dumps(state)}\n\n".encode())
                self.wfile.flush()
        except OSError:
            pass

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    view = View()
    threading.Thread(target=view.subscribe, daemon=True).start()
    print(f"{KIND} view on port {PORTS[KIND]}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORTS[KIND]), Handler).serve_forever()
