import os, json, urllib.request, urllib.parse
from flask import Flask, request, jsonify, session, redirect, render_template_string

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "change-this-secret-before-deploy")
TOKEN = os.environ.get("OANDA_API_TOKEN", "").strip()
APP_PASSWORD = os.environ.get("APP_PASSWORD", "").strip()

LOGIN = """<!doctype html><html lang="bn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Private OANDA Bot Login</title><style>body{background:#0d1422;color:#edf2fa;font:16px system-ui;padding:24px}.box{max-width:420px;margin:15vh auto;background:#172235;padding:24px;border-radius:16px}input,button{width:100%;padding:13px;margin-top:12px;border-radius:9px;border:1px solid #496080;font-size:16px}button{background:#176b54;color:white;border:0}p{color:#adbbce}</style>
<div class="box"><h2>OANDA Signal Bot</h2><p>ব্যক্তিগত অ্যাপ—পাসওয়ার্ড দিয়ে প্রবেশ করো।</p><form method="post"><input name="password" type="password" placeholder="App password" required><button>Login</button></form><p>{{error}}</p></div></html>"""

@app.route("/", methods=["GET","POST"])
def home():
    if not APP_PASSWORD:
        return "Server setup incomplete: set APP_PASSWORD in hosting environment.", 503
    if request.method == "POST":
        if request.form.get("password","") == APP_PASSWORD:
            session["ok"] = True
            return redirect("/")
        return render_template_string(LOGIN, error="পাসওয়ার্ড সঠিক নয়।"), 401
    if not session.get("ok"):
        return render_template_string(LOGIN, error="")
    return open(os.path.join(os.path.dirname(__file__), "templates", "index.html"), encoding="utf-8").read()

@app.post("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.get("/api/candles")
def candles():
    if not session.get("ok"):
        return jsonify(error="Login required"), 401
    if not TOKEN:
        return jsonify(error="OANDA_API_TOKEN is not configured on hosting server"), 503
    env = request.args.get("env","practice")
    if env not in ("practice","live"):
        return jsonify(error="Invalid account environment"), 400
    try:
        count = max(100, min(int(request.args.get("count","600")), 5000))
    except ValueError:
        count = 600
    host = "https://api-fxpractice.oanda.com" if env == "practice" else "https://api-fxtrade.oanda.com"
    url = f"{host}/v3/instruments/EUR_USD/candles?granularity=M1&count={count}&price=M"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}", "Accept":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode())
        out=[]
        for c in data.get("candles",[]):
            if c.get("complete") and "mid" in c:
                out.append({"time":c.get("time"),"open":float(c["mid"]["o"]),"high":float(c["mid"]["h"]),
                            "low":float(c["mid"]["l"]),"close":float(c["mid"]["c"]),"volume":int(c.get("volume",0))})
        return jsonify(source="OANDA",instrument="EUR_USD",granularity="M1",price_component="midpoint",candles=out)
    except Exception as e:
        return jsonify(error=f"OANDA request failed: {type(e).__name__}: {e}"), 502

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT","5000")))
