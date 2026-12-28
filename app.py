import time
import requests
from flask import Flask, jsonify, render_template_string

app = Flask(__name__)

# PENGATURAN DEMO
START_BALANCE = 10.0
TP = 25.0
SL = -15.0
MAX_POSITIONS = 3
TRADE_SIZE = 1.0
SCAN_INTERVAL = 30

balance = START_BALANCE
positions = []
history = []
coins = []
last_scan = 0
scan_error = ""
last_scan_count = 0

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GROK SOLANA MEME BOT V2</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#090713;color:#eee;font-family:Arial}
header{padding:22px;background:#171027;border-bottom:1px solid #38235c}
h2{color:#bd8cff;margin:0}
small{color:#aaa}
main{padding:14px;max-width:850px;margin:auto}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.card{background:#171027;border:1px solid #38235c;
border-radius:12px;padding:15px;margin-bottom:12px}
.value{font-size:24px;color:#70f5a2;font-weight:bold;margin-top:8px}
h3{font-size:15px;color:#bd8cff;margin-top:0}
button{background:#8d42db;color:white;border:0;
padding:12px 18px;border-radius:8px;font-weight:bold}
table{width:100%;font-size:12px;border-collapse:collapse}
td,th{padding:9px 5px;border-bottom:1px solid #38235c;text-align:left}
.green{color:#70f5a2}.red{color:#ff7474}
.muted{color:#aaa;font-size:12px}
</style>
</head>
<body>
<header>
<h2>GROK SOLANA MEME BOT V2</h2>
<small>LIVE MARKET SCANNER | DEMO TRADING</small>
</header>
<main>
<div class="grid">
<div class="card"><h3>DEMO BALANCE</h3>
<div class="value" id="balance">$10.00</div></div>
<div class="card"><h3>OPEN POSITIONS</h3>
<div class="value" id="count">0 / 3</div></div>
<div class="card"><h3>REALIZED P/L</h3>
<div class="value" id="profit">$0.00</div></div>
<div class="card"><h3>SCANNER</h3>
<div class="value" id="scanner">Starting...</div></div>
</div>

<div class="card">
<h3>LIVE SOLANA SCANNER</h3>
<div class="muted" id="message">Connecting to DexScreener...</div>
<br>
<table>
<thead><tr><th>COIN</th><th>PRICE</th><th>24H VOL</th><th>CHANGE</th></tr></thead>
<tbody id="coins"></tbody>
</table>
</div>

<div class="card">
<h3>DEMO OPEN POSITIONS</h3>
<table>
<thead><tr><th>COIN</th><th>ENTRY</th><th>NOW</th><th>P/L</th></tr></thead>
<tbody id="positions"></tbody>
</table>
</div>

<div class="card">
<h3>TRADE HISTORY</h3>
<div id="history" class="muted">No trades yet</div>
</div>

<div class="card">
<h3>BOT SETTINGS</h3>
<div class="muted">
Strategy: Aggressive<br>
Virtual position: $1<br>
Take Profit: +25%<br>
Stop Loss: -15%<br>
Maximum positions: 3<br>
Scan interval: 30 seconds<br>
Network: Solana<br>
Mode: Demo only
</div>
<br>
<button onclick="loadData()">REFRESH SCANNER</button>
</div>
<p class="muted">
Market data: DexScreener. Demo trades only.
No wallet connection. No real transactions.
</p>
</main>
<script>
async function loadData(){
  document.getElementById("scanner").innerText="Scanning...";
  try{
    const r=await fetch("/api/status");
    const d=await r.json();
    if(!r.ok) throw new Error(d.error || "Request failed");

    document.getElementById("balance").innerText=
      "$"+Number(d.balance).toFixed(2);
    document.getElementById("count").innerText=
      d.positions.length+" / 3";
    document.getElementById("profit").innerText=
      "$"+Number(d.profit).toFixed(2);
    document.getElementById("scanner").innerText=
      d.error ? "API ERROR" : "ONLINE";
    document.getElementById("message").innerText=
      d.error || ("Last scan: "+d.scan_time+
      " | Coins found: "+d.coins.length);

    document.getElementById("coins").innerHTML=
      d.coins.map(c=>`<tr>
      <td>${c.symbol}</td>
      <td>$${Number(c.price).toFixed(8)}</td>
      <td>$${Number(c.volume).toLocaleString()}</td>
      <td class="${c.change>=0?'green':'red'}">
      ${Number(c.change).toFixed(2)}%</td>
      </tr>`).join("") || "<tr><td colspan='4'>No coins found</td></tr>";

    document.getElementById("positions").innerHTML=
      d.positions.map(p=>`<tr>
      <td>${p.symbol}</td>
      <td>$${Number(p.entry).toFixed(8)}</td>
      <td>$${Number(p.price).toFixed(8)}</td>
      <td class="${p.pnl>=0?'green':'red'}">
      ${Number(p.pnl).toFixed(2)}%</td>
      </tr>`).join("") || "<tr><td colspan='4'>No open positions</td></tr>";

    document.getElementById("history").innerHTML=
      d.history.map(h=>`${h.symbol}: ${h.result} (${h.pnl.toFixed(2)}%)`)
      .join("<br>") || "No trades yet";
  }catch(e){
    document.getElementById("scanner").innerText="ERROR";
    document.getElementById("message").innerText=e.message;
  }
}
loadData();
setInterval(loadData,30000);
</script>
</body>
</html>
"""

def market_scan():
    global coins, last_scan, scan_error

    try:
        profiles_url = (
            "https://api.dexscreener.com/token-profiles/latest/v1"
        )
        response = requests.get(profiles_url, timeout=8)
        response.raise_for_status()
        profiles = response.json()

        addresses = []
        for item in profiles:
            if item.get("chainId") == "solana":
                address = item.get("tokenAddress")
                if address and address not in addresses:
                    addresses.append(address)
            if len(addresses) >= 15:
                break

        if not addresses:
            coins = []
            scan_error = "Belum ada token Solana terbaru."
            last_scan = time.time()
            return

        url = (
            "https://api.dexscreener.com/tokens/v1/solana/"
            + ",".join(addresses)
        )
        response = requests.get(url, timeout=8)
        response.raise_for_status()
        pairs = response.json()

        found = []
        for pair in pairs:
            base = pair.get("baseToken", {})
            address = base.get("address", "")

            if address not in addresses:
                continue

            liquidity = (pair.get("liquidity") or {}).get("usd", 0)
            volume = (pair.get("volume") or {}).get("h24", 0)
            change = (pair.get("priceChange") or {}).get("h24", 0)
            price = pair.get("priceUsd")

            try:
                price = float(price)
                liquidity = float(liquidity or 0)
                volume = float(volume or 0)
                change = float(change or 0)
            except (TypeError, ValueError):
                continue

            if price <= 0:
                continue

            found.append({
                "symbol": base.get("symbol", "UNKNOWN"),
                "address": address,
                "price": price,
                "volume": volume,
                "liquidity": liquidity,
                "change": change
            })

        found.sort(
            key=lambda x: x["volume"],
            reverse=True
        )
        coins = found[:15]
        scan_error = ""
        last_scan = time.time()

    except Exception as e:
        scan_error = "Market API: " + str(e)[:180]
        last_scan = time.time()


def update_trades():
    global balance, positions, history

    for p in positions[:]:
        coin = next(
            (c for c in coins if c["address"] == p["address"]),
            None
        )

        if not coin:
            continue

        price = coin["price"]
        pnl = ((price - p["entry"]) / p["entry"]) * 100
        p["price"] = price
        p["pnl"] = pnl

        if pnl >= TP or pnl <= SL:
            result = "TAKE PROFIT" if pnl >= TP else "STOP LOSS"
            balance += TRADE_SIZE * (1 + pnl / 100)

            history.insert(0, {
                "symbol": p["symbol"],
                "result": result,
                "pnl": pnl
            })
            history = history[:30]
            positions.remove(p)


def open_demo_trades():
    global balance, positions

    for coin in coins:
        if len(positions) >= MAX_POSITIONS:
            break

        already_open = any(
            p["address"] == coin["address"] for p in positions
        )

        if already_open:
            continue

        # Filter sederhana untuk simulasi strategi agresif
        if (
            coin["liquidity"] < 5000
            or coin["volume"] < 5000
            or coin["change"] < 1
            or balance < TRADE_SIZE
        ):
            continue

        positions.append({
            "symbol": coin["symbol"],
            "address": coin["address"],
            "entry": coin["price"],
            "price": coin["price"],
            "pnl": 0.0
        })

        balance -= TRADE_SIZE


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/api/status")
def status():
    global last_scan

    if time.time() - last_scan >= SCAN_INTERVAL:
        market_scan()
        if not scan_error:
            update_trades()
            open_demo_trades()

    return jsonify({
        "balance": round(balance, 2),
        "profit": round(
            sum(h["pnl"] * TRADE_SIZE / 100 for h in history), 2
        ),
        "coins": coins,
        "positions": positions,
        "history": history,
        "scan_time": (
            time.strftime("%H:%M:%S", time.gmtime(last_scan))
            + " UTC"
        ) if last_scan else "Not scanned",
        "error": scan_error
    })


# Vercel uses the Flask app object above.
# This block is only for local testing.
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
