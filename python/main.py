"""BTC Trend Compass - live paper bot for predicted-crypto-week-02.

Two-sided BTC perpetual trend following on predicted.gg paper markets.
Scoring is annualized MPPM(gamma=10) over 8 UTC calendar-day splits;
gamma=10 heavily penalizes variance, so notional is capped at 30% of
equity, direction follows the sign of 14-day BTC momentum (Kraken daily
closes as the public price source), flips use a small hysteresis band to
avoid churn near zero, and hard guards flatten on drawdown, on profit
giveback, and before the deadline. Paper only: no real funds, no leverage
beyond the 30% notional cap (well inside paper buying power).

Walk-forward evidence (Kraken daily BTC/ETH/SOL/XRP/DOGE, 721 aligned
bars, chronological train/val/test thirds, signal t -> return t+1, no
look-ahead): BTC long/short lb14 th0 size0.30 was the best family by
min(val,test) MPPM (val 0.122, test 0.137, 7-day block median +0.22%,
60% of weeks positive), ahead of 3-coin and 5-coin baskets and of
long-only variants. That is below historical paid cutoffs of similar
races, so this is a measured ticket, not a claimed edge.

Every race order is tagged client_order_id=mf1.<commit8>.<n> with a
persistent monotonic counter. Accepted is never treated as filled: fills
are verified from the order record and reconciled against positions.

Env (never committed): CT_API_KEY or PREDICTED_CRED_FILE (JSON with
api_key), RACE_COMMIT8, BOT_STATE, BOT_LOG. Optional: PREDICTED_API_URL.
"""
from __future__ import annotations
import json, os, time, urllib.request, urllib.error
from datetime import datetime, timezone

API = os.environ.get("PREDICTED_API_URL", "https://predicted.gg").rstrip("/")
COMMIT8 = os.environ.get("RACE_COMMIT8", "").strip()
STATE_PATH = os.environ.get("BOT_STATE", "/home/hatch/workspace/makefun/watch0457-crypto-bot-state.json")
LOG_PATH = os.environ.get("BOT_LOG", "/home/hatch/workspace/makefun/watch0457-crypto-bot.log")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
SYMBOL = "BTC-PERP.HYPERLIQUID"
FLATTEN_AT = datetime(2027, 1, 4, 21, 24, tzinfo=timezone.utc)
NO_NEW_AFTER = datetime(2027, 1, 4, 20, 54, tzinfo=timezone.utc)
START_EQUITY = 100000.0
SIZE_FRAC = 0.30            # target notional fraction of equity
HYSTERESIS = 0.002          # flip only when 14d momentum crosses -/+0.2%
REBALANCE_BAND_USD = 1500.0
KILL_EQUITY = 98500.0       # -1.5% hard drawdown kill-switch
LOCK_PEAK = 101500.0        # profit lock arms above +$1,500
LOCK_GIVEBACK = 0.35
CYCLE_S = 900
ORDER_CAP_USD = 900.0      # per-order notional cap; larger deltas are chunked

def api_key() -> str:
    k = os.environ.get("CT_API_KEY", "").strip()
    if k:
        return k
    path = os.environ.get("PREDICTED_CRED_FILE", "")
    if path:
        with open(path) as f:
            d = json.load(f)
        return d.get("api_key") or d.get("key") or ""
    return ""

def log(event: str, **kw) -> None:
    rec = {"ts": datetime.now(timezone.utc).isoformat(), "event": event, **kw}
    line = json.dumps(rec)
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a") as f:
            f.write(line + "\n")
    except OSError:
        pass

def call(method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Accept": "application/json", "User-Agent": UA,
               "Authorization": "Bearer " + api_key()}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except Exception:
                return e.code, {}
        except Exception as e:
            log("api_retry", path=path, attempt=attempt, err=type(e).__name__)
            time.sleep(3)
    return 0, {}

def load_state() -> dict:
    try:
        with open(STATE_PATH) as f:
            return json.load(f)
    except Exception:
        return {"n": 0, "peak": START_EQUITY, "direction": 0, "done": False}

def save_state(st: dict) -> None:
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f)
    os.replace(tmp, STATE_PATH)

def btc_signal():
    """Kraken daily closes -> (price, 14d momentum) or None. Fallback Coinbase."""
    try:
        url = "https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=1440"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(r.read())
        rows = list(d["result"].values())[0]
        closes = [float(x[4]) for x in rows]
        if len(closes) >= 15:
            return closes[-1], closes[-1] / closes[-15] - 1.0
    except Exception as e:
        log("price_error", src="kraken", err=type(e).__name__)
    try:
        url = "https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            rows = json.loads(r.read())
        closes = [float(x[4]) for x in rows]  # newest first
        if len(closes) >= 15:
            return closes[0], closes[0] / closes[14] - 1.0
    except Exception as e:
        log("price_error", src="coinbase", err=type(e).__name__)
    return None

def positions() -> dict:
    code, d = call("GET", "/v1/positions")
    out = {}
    items = d if isinstance(d, list) else d.get("positions") or d.get("items") or []
    for p in items:
        sym = p.get("symbol")
        qty = float(p.get("qty") or p.get("quantity") or 0)
        if sym and qty != 0:
            out[sym] = {"qty": qty, "raw": p}
    return out

def equity() -> float:
    code, d = call("GET", "/v1/account")
    return float(d.get("equity") or 0)

def place(st: dict, side: str, qty: float, why: str) -> bool:
    qty = int(qty * 1000) / 1000.0  # perp qty step is 0.001 (probed live)
    qty_s = f"{qty:.3f}".rstrip("0").rstrip(".")
    if float(qty_s) <= 0:
        return False
    st["n"] += 1
    cid = f"mf1.{COMMIT8}.{st['n']}"
    save_state(st)  # persist counter before sending: no duplicate ids on crash
    body = {"client_order_id": cid, "symbol": SYMBOL, "asset_class": "crypto",
            "side": side, "qty": qty_s, "type": "market", "time_in_force": "gtc"}
    code, d = call("POST", "/v1/orders", body)
    order = d.get("order") or d
    log("order", cid=cid, symbol=SYMBOL, side=side, qty=qty_s, why=why, http=code,
        status=order.get("status"), filled_qty=order.get("filled_qty"),
        err=(d.get("code") or d.get("error")) if code >= 400 else None)
    if code >= 400 or code == 0:
        return False
    oid = order.get("id") or order.get("order_id")
    for _ in range(6):
        if str(order.get("status", "")).lower() in ("filled", "partially_filled"):
            break
        time.sleep(5)
        if not oid:
            break
        c2, d2 = call("GET", f"/v1/orders/{oid}")
        order = d2.get("order") or d2
    log("fill_check", cid=cid, status=order.get("status"),
        filled_qty=order.get("filled_qty"))
    return str(order.get("status", "")).lower() in ("filled", "partially_filled")

def place_chunked(st: dict, side: str, qty: float, price: float, why: str) -> bool:
    """Split a delta into <=ORDER_CAP_USD orders; stop on first refusal."""
    remaining = qty
    ok_any = False
    while remaining * price > 50.0:
        chunk = min(remaining, ORDER_CAP_USD / price)
        if not place(st, side, chunk, why):
            return ok_any
        ok_any = True
        remaining -= chunk
        time.sleep(2)
    return ok_any

def flatten(st: dict, why: str, price: float) -> None:
    pos = positions().get(SYMBOL)
    if pos:
        side = "sell" if pos["qty"] > 0 else "buy"
        place_chunked(st, side, abs(pos["qty"]), price, why)
    st["direction"] = 0
    log("flattened", why=why, equity=equity(), positions={k: v["qty"] for k, v in positions().items()})

def cycle(st: dict) -> None:
    now = datetime.now(timezone.utc)
    eq = equity()
    sig = btc_signal()
    if eq <= 0 or sig is None:
        log("cycle_skip", equity=eq, signal=bool(sig))
        return
    price, mom = sig
    st["peak"] = max(st.get("peak", START_EQUITY), eq)
    pos = positions().get(SYMBOL, {"qty": 0.0})
    cur_notional = pos["qty"] * price
    log("cycle", equity=round(eq, 2), price=round(price, 2), mom14=round(mom, 5),
        pos_qty=pos["qty"], notional=round(cur_notional, 2), peak=round(st["peak"], 2))
    if now >= FLATTEN_AT:
        flatten(st, "deadline_flatten", price); st["done"] = True; save_state(st); return
    if eq <= KILL_EQUITY:
        flatten(st, "drawdown_kill", price); st["done"] = True; save_state(st); return
    if st["peak"] >= LOCK_PEAK and eq < st["peak"] - LOCK_GIVEBACK * (st["peak"] - START_EQUITY):
        flatten(st, "profit_lock", price); st["done"] = True; save_state(st); return
    direction = st.get("direction", 0)
    if mom > HYSTERESIS:
        direction = 1
    elif mom < -HYSTERESIS:
        direction = -1
    elif direction == 0:
        direction = 1 if mom >= 0 else -1
    st["direction"] = direction
    if now >= NO_NEW_AFTER:
        save_state(st); return
    target = direction * SIZE_FRAC * eq
    delta = target - cur_notional
    if abs(delta) >= REBALANCE_BAND_USD:
        side = "buy" if delta > 0 else "sell"
        ok = place_chunked(st, side, abs(delta) / price, price, f"trend_target_{direction}")
        log("rebalance", ok=ok, target=round(target, 2), delta=round(delta, 2),
            equity_after=round(equity(), 2),
            positions={k: v["qty"] for k, v in positions().items()})
    save_state(st)

def main() -> int:
    st = load_state()
    log("bot_start", symbol=SYMBOL, commit8=COMMIT8, state={k: st.get(k) for k in ("n", "direction", "done")})
    while not st.get("done"):
        try:
            cycle(st)
        except Exception as e:
            log("cycle_error", err=type(e).__name__)
        if st.get("done"):
            break
        time.sleep(CYCLE_S)
    log("bot_done", equity=equity())
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
