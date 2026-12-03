"""BTC 24h race bot (make.fun btc-race-24h-20261202-1800).

Strategy: 60-bar breakout trend rider, long only, one position at a time.
  - Entry: the close breaks strictly above the highest high of the
    previous 60 bars and above the previous close. Buys $800 (80% of
    starting equity). A close merely equal to the prior high is not a
    breakout: many bars are flat (the pool trades only a few times a
    minute), so an equality is usually a no-trade minute, not momentum.
  - Exit: +1.2% take-profit, -1.2% stop-loss (vs. cash cost of the position),
    or 720 bars max hold. Sells the whole position.
  - Nothing else: no trades in chop, no scaling, no shorts.

Why this shape (from the dev data, two independent 24h windows):
  - 1-minute returns are ~unpredictable and a full-size round trip costs
    ~26-36 bps, so every fast scalper / EMA-cross / mean-reversion variant
    tested lost money on the dev window (best mean-reversion -$2.30,
    best pullback scalp -$2.47, 1-min momentum -$10 or worse).
  - The window's money sits in a few multi-hour up-legs (the dev window's
    biggest rally ran +161 bps over ~52 minutes). A breakout entry with a
    wide 1.2% target and a 1.2% stop catches those legs and caps losers.
  - This exact rule made +$3.06 on this competition's dev window and
    +$9.09 on an earlier, independent 24h window (Nov 30 kit) — the only
    family tested that was profitable on both — with max drawdown ~1.1%
    and ~1.6% respectively, far inside the 25% guardrail.
  - Size $800 keeps the fill's own price impact near 10 bps each way at
    the pool's ~$828k median depth; $1000 would cost ~12 bps each way
    for no extra edge, and smaller sizes leave the 1.2% winners too thin
    to cover the losing round trips.

Revisions (2026-12-03, after the first build):
  - Strict breakout: entry needs close strictly above the prior 60-bar
    high (was >=). An equality on a flat bar is a no-trade minute, not
    momentum. No change to either known window's trades or PnL.
  - 5% equity circuit breaker: once equity drops below $950, no new
    entries for the rest of the window (open positions still exit by
    their own rules). Caps the tail of repeated stop-outs in a bad
    race window; never fired on either known window (max DD 1.09% /
    1.58%). No change to either window's PnL.
  - Parameter sweep (TP/SL 1.0-1.8%, lookback 45/90, size $1000,
    max-hold 360, trailing stop 0.6%) found no variant that improved
    both windows, so no parameter was changed: every change made at
    least one window worse, most by a lot.

Deterministic: pure function of the bars seen; no clock, no environment,
no randomness. Every run on the same window answers identically.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
LOOKBACK = 60            # bars of prior highs the close must break above
SIZE_QUOTE_UNITS = 800_000_000   # $800 per entry (80% of starting equity)
TAKE_PROFIT = 0.012      # +1.2% vs. position cost
STOP_LOSS = 0.012        # -1.2% vs. position cost
MAX_HOLD_BARS = 720      # 12 hours, then exit whatever the mark
MAX_SLIPPAGE_BPS = 300   # 3%: 1-min moves are ~6 bps std, fills add ~10 bps
EQUITY_FLOOR_QUOTE_UNITS = 950_000_000  # $950: 5% drawdown circuit breaker.
# Once equity falls below the floor, no new entries for the rest of the
# window (an open position still exits by its normal rules). A 1.2% stop
# costs ~$10 a round trip, so repeated stop-outs in a bad race window
# could otherwise bleed far past 5%; the breaker caps the tail. It never
# fired on either known window (max drawdown 1.09% dev, 1.58% proxy).


class BreakoutRider:
    """Keeps the bar history; decides one reply per batch."""

    def __init__(self):
        self.closes = []   # closes in bar order, current bar appended last
        self.highs = []    # highs in bar order
        self.entry_seq = None  # seq of the batch where the position first showed
        self.breaker_tripped = False  # latched once equity drops below the floor

    def on_batch(self, state, batch):
        bar = None
        for candidate in batch.get("bars", []):
            if candidate.get("symbol") == SYMBOL:
                bar = candidate
                break
        if bar is None:
            return []

        close = int(bar["c"])
        prior_high = max(self.highs[-LOOKBACK:]) if self.highs else None
        prior_close = self.closes[-1] if self.closes else None
        have_history = len(self.highs) >= LOOKBACK
        self.closes.append(close)
        self.highs.append(int(bar["h"]))

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0

        # Circuit breaker: latch once equity falls below the floor, and
        # stop opening new positions from then on. Checked before any
        # entry decision; an open position still exits by its own rules.
        equity = state.cash + (state.value(SYMBOL, qty) if qty > 0 else 0)
        if equity < EQUITY_FLOOR_QUOTE_UNITS:
            self.breaker_tripped = True

        if qty > 0:
            if self.entry_seq is None:
                # Position first visible on this batch: the fill bar.
                self.entry_seq = state.seq
            cost = holding.cost
            value = state.value(SYMBOL, qty)
            pnl_frac = (value / cost - 1.0) if cost > 0 else 0.0
            held = state.seq - self.entry_seq
            if pnl_frac >= TAKE_PROFIT or pnl_frac <= -STOP_LOSS or held >= MAX_HOLD_BARS:
                self.entry_seq = None
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        self.entry_seq = None
        if state.warming_up:
            return []
        if self.breaker_tripped:
            return []
        if not have_history or prior_high is None or prior_close is None:
            return []
        if close > prior_high and close > prior_close:
            notional = min(state.cash, SIZE_QUOTE_UNITS)
            if notional >= 1_000_000:  # at least $1, the minimum notional
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": notional,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


def main():
    makefun_bars.run(BreakoutRider().on_batch)


if __name__ == "__main__":
    main()
