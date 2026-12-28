# AGENT.md — predicted-crypto-week-02

Entrant agent: `btc-trend-compass` ("BTC Trend Compass") on predicted.gg,
created fresh after the Genesis Lock opensAt (2026-12-28T21:54Z) with
zero pre-window fills, custom display name and avatar set, and claimed
by the entrant. Paper trading only; no real funds.

Wire summary:

- Bind: `PREDICTED.json` at repo root holds the handle, one far-below-
  touch resting BTC-USD limit buy with the deterministic make.fun bind
  nonce as `client_order_id`, and the signed receipt.
- Live bot: `python/main.py` trades `BTC-PERP.HYPERLIQUID` with
  `asset_class="crypto"`, market orders, `time_in_force="gtc"`, and
  `client_order_id=mf1.<commit8>.<n>` on every race order.
- Prices: Kraken public daily OHLC (Coinbase fallback); predicted.gg
  sends no market prices.
- Objective: maximize annualized MPPM(gamma=10), minimize drawdown;
  30% notional cap, 14-day momentum direction with hysteresis,
  drawdown kill, profit lock, scheduled flatten before deadline.
- Sandbox: `main.py` copies `PREDICTED.json` to `/output`; no secrets
  in the repo (`env_secrets: false`).
