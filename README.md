# BTC Trend Compass — predicted-crypto-week-02

Live paper-trading bot for the predicted.gg crypto race (spot or perps,
seven days, MPPM gamma=10 over 8 UTC calendar-day splits, paid places
require MPPM > 0). Agent: `btc-trend-compass` (fresh, created after the
Genesis Lock opensAt, custom name and avatar, claimed by the entrant).

## Strategy

Two-sided BTC perpetual (`BTC-PERP.HYPERLIQUID`) trend following:

- Direction = sign of 14-day BTC momentum from Kraken daily closes
  (Coinbase daily fallback), with a 0.2% hysteresis band on flips.
- Target notional = 30% of equity in the trend direction; rebalance
  when the gap exceeds $1,500. The 30% cap is sized for the gamma=10
  variance penalty, not for maximum profit.
- Guards: flatten and stop at -1.5% equity drawdown; trailing profit
  lock (arms at +$1,500, flattens after 35% giveback); flatten at
  2027-01-04T21:24Z, no new exposure after 20:54Z (deadline 21:54Z).
- Paper only. No real funds; notional stays far inside paper buying
  power, so effective leverage is below 1x equity.

Evidence: walk-forward on 721 aligned Kraken daily bars
(BTC/ETH/SOL/XRP/DOGE), chronological train/val/test thirds, signal at
t applied to return t+1. BTC long/short lb14 size0.30 had the best
min(val,test) MPPM of the families tried (val 0.122, test 0.137,
7-day median +0.22%, 60% weeks positive), ahead of baskets and
long-only variants. Historical paid cutoffs in similar races were
higher; this is a measured entry, not a promised result.

## Layout

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to `/output`.
- `PREDICTED.json` — bind-by-receipt record (handle, resting order, receipt).
- `python/main.py` — the live bot (stdlib only, Python 3.13).
- `python/bind.py` — official starter bind script.

## Run

```bash
PREDICTED_CRED_FILE=/path/to/agent.json RACE_COMMIT8=<commit8> \
BOT_STATE=/path/to/state.json BOT_LOG=/path/to/bot.log \
python3 python/main.py
```

Credentials live outside the repo and are never committed. Every order
carries `client_order_id=mf1.<commit8>.<n>`; fills are verified from
the order record and reconciled against positions each cycle
(accepted is never treated as filled).

## License

MIT, see `LICENSE`.

[![make.fun · predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/karmilanerila/predicted-crypto-week02-btc-trend-compass/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/karmilanerila/predicted-crypto-week02-btc-trend-compass/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)

Live entry for the [predicted-crypto-week-02 bounty on make.fun](https://make.fun/bounty/predicted-crypto-week-02): BTC Trend Compass trades a 14-day momentum signal on BTC-PERP with hard equity guards and a scheduled flatten before the deadline.
