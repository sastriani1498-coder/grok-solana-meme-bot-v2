import os
import time
import threading
import requests
from flask import Flask, jsonify, render_template_string

app = Flask(__name__)

START_BALANCE = 10.0
TP = 25
SL = -15
MAX_POSITIONS = 3
TRADE_SIZE = 1.0

balance = START_BALANCE
positions = []
history = []
last_scan = 0
coins = []

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GROK SOLANA MEME BOT V2</title>
<style>
body{background:#090711;color:white;font-family:Arial;margin:0;padding:18px}
h1{color:#a78bfa;font-size:23px}
.card{background:#171326;padding:16px;border-radius:13px;margin:12px 0}
.green{color:#35e89a}
.red{color:#ff647c}
button{background:#8b5cf6;color:white;border:0;padding:12px;border-radius:9px}
small{color:#aaa}
</style>
</head>
<body>
<h1>GROK SOLANA MEME BOT V2</h1>
<small>LIVE MARKET SCANNER • DEMO TRADING</small>
<div class="card">
<h3>DEMO BALANCE</h3>
<h1 class="green" id="balance">$10.00</h1>
<p>Mode: Aggressive Demo</p>
</div>
<div class="card">
<h3>BOT SETTINGS</h3>
TP: +25% | SL: -15%<br>
Max positions: 3<br>
Trade size: $1<br>
Scan interval: 30 seconds
</div>
<div class="card">
<h3>LIVE MEME COIN SCANNER</h3>
<div id="coins">Loading market data...</div>
</div>
<div class="card">
<h3>OPEN POSITIONS</h3>
<div id="positions">No positions</div>
</div>
<div class="card">
<h3>TRADE HISTORY</h3>
<div id="history">No trades yet</div>
</div>
<script>
async function update(){
 try{
 let r=await fetch('/api/status');
 let d=await r.json();
 document.getElementById('balance').innerText='$'+d.balance.toFixed(2);
 document.getElementById('coins').innerHTML=d.coins.map(c=>
 '<p><b>'+c.symbol+'</b> — $'+Number(c.price).toFixed(8)+'</p>'
 ).join('') || 'No coins found';
 document.getElementById('positions').innerHTML=d.positions.map(p=>
 '<p>'+p.symbol+' | Entry $'+p.entry.toFixed(8)+' | P/L '+p.pnl.toFixed(2)+'%</p>'
 ).join('') || 'No positions';
 document.getElementById('history').innerHTML=d.history.map(h=>
 '<p>'+h.symbol+' | '+h.result+' | '+h.pnl.toFixed(2)+'%</p>'
 ).join('') || 'No trades yet';
 }catch(e){}
}
update();
setInterval(update,5000);
</script>
</body>
</html>
"""

def get_market():
    try:
        url = "https://api.dexscreener.com/token-profiles/latest/v1"
        data = requests.get(url, timeout=15).json()
        found = []
        for item in data:
            if item.get("chainId") == "solana":
                address = item.get("tokenAddress")
                pairs = requests.get(
                    "https://api.dexscreener.com/latest/dex/tokens/" + address,
                    timeout=10
                ).json().get("pairs") or []
                if pairs:
                    pair = max(pairs, key=lambda x: float(x.get("liquidity", {}).get("usd") or 0))
                    found.append({
                        "symbol": pair.get("baseToken", {}).get("symbol", "UNKNOWN"),
                        "price": float(pair.get("priceUsd") or 0),
                        "address": address
                    })
            if len(found) >= 20:
                break
        return found
    except Exception:
        return []

def trading_loop():
    global balance, coins, last_scan
    while True:
        coins = get_market()
        last_scan = time.time()

        for p in positions[:]:
            coin = next((c for c in coins if c["address"] == p["address"]), None)
            if coin and p["entry"] > 0:
                pnl = (coin["price"] / p["entry"] - 1) * 100
                p["pnl"] = pnl
                if pnl >= TP or pnl <= SL:
                    result = "TP" if pnl >= TP else "SL"
                    profit = TRADE_SIZE * pnl / 100
                    balance += TRADE_SIZE + profit
                    history.insert(0, {
                        "symbol": p["symbol"],
                        "result": result,
                        "pnl": pnl
                    })
                    positions.remove(p)

        if len(positions) < MAX_POSITIONS:
            for c in coins:
                if any(p["address"] == c["address"] for p in positions):
                    continue
                if c["price"] > 0 and balance >= TRADE_SIZE:
                    positions.append({
                        "symbol": c["symbol"],
                        "address": c["address"],
                        "entry": c["price"],
                        "pnl": 0
                    })
                    balance -= TRADE_SIZE
                    if len(positions) >= MAX_POSITIONS:
                        break
        time.sleep(30)

@app.route("/")
def home():
    return render_template_string(HTML)

@app.route("/api/status")
def status():
    return jsonify({
        "balance": balance,
        "coins": coins,
        "positions": positions,
        "history": history
    })

if __name__ == "__main__":
    threading.Thread(target=trading_loop, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
