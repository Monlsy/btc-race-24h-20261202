# BTC 24h Race Bot

Entry for make.fun `btc-race-24h-20261202-1800`: race a BTC trading bot live for 24 hours (1-minute bars, cbBTC/USDC, $1000 paper start).

## Strategy — 60-bar breakout trend rider

Long only, one position at a time, no leverage:

- **Entry:** the close breaks above the highest high of the previous 60 bars **and** above the previous close → buy **$800** (80% of starting equity).
- **Exit:** sell everything at **+1.2%** take-profit, **−1.2%** stop-loss (vs. position cost), or after **720 bars** (12 h) max hold.
- **Nothing else.** No trades in chop, no scaling, no shorts.

## Why this shape

Tested on two independent 24h windows (this competition's dev window, Dec 1–2, and the Nov 29–30 window from the earlier 24h race kit):

| Window | PnL | Trades (orders) | Max drawdown |
|---|---|---|---|
| Dev (Dec 1–2) | **+$3.06** | 3 | 1.09% |
| Nov 29–30 | **+$9.09** | 6 | 1.58% |

It was the only family tested that was profitable on **both** windows. Everything faster lost on dev: mean-reversion (best −$2.30), pullback scalps (best −$2.47), 1-minute momentum (−$10 or worse), EMA-cross (loses). One-minute returns are ~unpredictable and a round trip costs ~26–36 bps at full size, so the money sits in a few multi-hour up-legs (dev's biggest rally: +161 bps over ~52 min). The breakout entry with a wide 1.2% target catches those legs; the 1.2% stop caps losers.

$800 sizing keeps the fill's own price impact near 10 bps each way at the pool's ~$828k median depth.

## Files

- `main.py` — the bot (Python 3.13, stdlib only + vendored shim)
- `vendor/makefun_bars.py` — byte copy of the kit's `sdk/makefun_bars.py` shim
- `LICENSE` — MIT

## Run locally

```sh
node cli/makefun.mjs grade-local --kit <kit-dir> --bot . --driver process
```
