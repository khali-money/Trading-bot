import hashlib, hmac, os, time, urllib.parse, urllib.request, json

BASE = "https://testnet.binance.vision"
KEY = os.environ["BINANCE_TESTNET_KEY"]
SECRET = os.environ["BINANCE_TESTNET_SECRET"].encode()
PAIRS = ["BTCUSDT", "ETHUSDT"]
QUOTE_PER_TRADE = 100.0

def call(method, path, params=None, signed=False):
    params = dict(params or {})
    headers = {"X-MBX-APIKEY": KEY}
    if signed:
        params["timestamp"] = int(time.time() * 1000)
        qs = urllib.parse.urlencode(params)
        params["signature"] = hmac.new(SECRET, qs.encode(), hashlib.sha256).hexdigest()
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())

def ema(vals, n):
    k = 2 / (n + 1); out = [vals[0]]
    for v in vals[1:]: out.append(v * k + out[-1] * (1 - k))
    return out

def rsi(vals, n=14):
    gains = losses = 0.0
    for i in range(1, n + 1):
        d = vals[i] - vals[i-1]
        gains += max(d, 0); losses += max(-d, 0)
    if losses == 0: return 100.0
    rs = (gains / n) / (losses / n)
    return 100 - 100 / (1 + rs)

def main():
    acct = call("GET", "/api/v3/account", signed=True)
    balances = {b["asset"]: float(b["free"]) for b in acct["balances"]}
    print("USDT free:", balances.get("USDT", 0))
    for pair in PAIRS:
        asset = pair[:-4]
        kl = call("GET", "/api/v3/klines", {"symbol": pair, "interval": "1h", "limit": 100})
        closes = [float(k[4]) for k in kl]
        price = closes[-1]
        e9, e21, r = ema(closes, 9), ema(closes, 21), rsi(closes)
        cross_up = e9[-2] <= e21[-2] and e9[-1] > e21[-1]
        cross_dn = e9[-2] >= e21[-2] and e9[-1] < e21[-1]
        holding = balances.get(asset, 0) * price > 10
        print(pair, "price", price, "RSI", round(r), "holding", holding)
        if holding and (cross_dn or r > 75):
            qty = balances[asset]
            print("SELL", pair, qty)
            print(call("POST", "/api/v3/order",
                       {"symbol": pair, "side": "SELL", "type": "MARKET", "quantity": qty},
                       signed=True))
        elif not holding and cross_up and r < 70:
            print("BUY", pair, QUOTE_PER_TRADE, "USDT")
            print(call("POST", "/api/v3/order",
                       {"symbol": pair, "side": "BUY", "type": "MARKET",
                        "quoteOrderQty": QUOTE_PER_TRADE}, signed=True))
        else:
            print("HOLD / no signal", pair)

if __name__ == "__main__":
    main()
