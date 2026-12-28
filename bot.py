import os, time, json, threading, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

TOKEN = os.environ["BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}/"
TIME_LIMIT = 120

from questions import QUESTIONS

def api(method, **kw):
    data = urllib.parse.urlencode(kw).encode()
    try:
        with urllib.request.urlopen(API + method, data=data, timeout=35) as r:
            return json.loads(r.read())
    except Exception as e:
        print(e); return {}

def send(chat, text, buttons=None):
    kw = dict(chat_id=chat, text=text)
    if buttons:
        kw["reply_markup"] = json.dumps({"inline_keyboard": buttons})
    return api("sendMessage", **kw)

def show(chat):
    s = state[chat]
    if s["i"] >= s["end"]:
        send(chat, f"خلصت ✅\nنتيجتك: {s['score']} من {s['end']-s['start']}")
        del state[chat]; return
    q = QUESTIONS[s["i"]]
    s["deadline"] = time.time() + s["left"]
    btns = [[{"text": f"{c}) {q[1][j]}", "callback_data": f"a{j}"}] for j, c in enumerate("ABCD")]
    btns.append([{"text": "⏸ إيقاف مؤقت", "callback_data": "pause"}])
    r = send(chat, f"سؤال {s['i']+1} من {s['end']}\n\n{q[0]}", btns)
    s["msg"] = r.get("result", {}).get("message_id")

def start(chat, part):
    a = part * 50
    state[chat] = dict(start=a, end=min(a+50, len(QUESTIONS)), i=a, score=0, left=TIME_LIMIT, paused=False)
    show(chat)

def handle(u):
    if "message" in u:
        chat = u["message"]["chat"]["id"]
        parts = (len(QUESTIONS) + 49) // 50
        btns = [[{"text": f"الجزء {i+1}: {i*50+1} - {min((i+1)*50,len(QUESTIONS))}", "callback_data": f"p{i}"}] for i in range(parts)]
        send(chat, "بنك تكنولوجيا الألبان 🥛\nاختار الجزء:", btns)
    if "callback_query" in u:
        cq = u["callback_query"]; chat = cq["message"]["chat"]["id"]; d = cq["data"]
        api("answerCallbackQuery", callback_query_id=cq["id"])
        if d.startswith("p"):
            start(chat, int(d[1:])); return
        s = state.get(chat)
        if not s: return
        if d == "pause" and not s["paused"]:
            s["left"] = max(1, int(s["deadline"] - time.time())); s["paused"] = True
            send(chat, f"⏸ وقفنا عند سؤال {s['i']+1}، باقيلك {s['left']} ثانية",
                 [[{"text": "▶️ كمل", "callback_data": "resume"}]])
        elif d == "resume" and s["paused"]:
            s["paused"] = False; show(chat)
        elif d.startswith("a") and not s["paused"]:
            q = QUESTIONS[s["i"]]
            if int(d[1:]) == q[2]:
                s["score"] += 1; send(chat, "✅ صح")
            else:
                send(chat, f"❌ غلط، الصح: {'ABCD'[q[2]]}) {q[1][q[2]]}")
            s["i"] += 1; s["left"] = TIME_LIMIT; show(chat)

def poll():
    off = 0
    while True:
        r = api("getUpdates", offset=off, timeout=30)
        for u in r.get("result", []):
            off = u["update_id"] + 1; handle(u)
        now = time.time()
        for chat, s in list(state.items()):
            if not s["paused"] and now > s.get("deadline", now+1):
                q = QUESTIONS[s["i"]]
                send(chat, f"⏰ الوقت خلص، الصح: {'ABCD'[q[2]]}) {q[1][q[2]]}")
                s["i"] += 1; s["left"] = TIME_LIMIT; show(chat)

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass

threading.Thread(target=poll, daemon=True).start()
HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), H).serve_forever()
