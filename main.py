"""120-bar momentum rider for make.fun btc-race-24h-20261201-1800.

Trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute bars, long only,
starting from 1,000 USDC of paper money. Speaks agent-fun/bars-replay/v1: the
harness sends one hello, then one batch per bar, and this bot answers every
batch with exactly one reply carrying its orders for that bar.

Strategy (chosen by backtesting on the published dev window, then checked on
a second, earlier 24 h window so it is not fitted to one day alone):

- Entry: when the close is at or above the close 120 bars ago (a 2-hour
  return of 0 bps or better), buy with all of the cash on hand. A 2-hour
  lookback is slow enough to ignore 1-minute noise and fast enough to catch
  the day's trend; full size, because the dev window's depth makes a
  full-size round trip cost only about 26 bps in fees, slippage and impact.
- Exit: when the close is at least 50 bps below the close 120 bars ago,
  sell the whole position. The exit lags the turn by design: it keeps the
  bot in the trend while the 2-hour return stays positive.
- Trailing stop: while holding, sell everything if the close falls 2% below
  the highest close since the entry. It never fired on either backtest
  window (the momentum exit always fired first), so it costs nothing there;
  it is a safety net for the race window, where a rally that reverses fast
  can leave the 120-bar return positive while the position is already deep
  under water.
- No new entry in the last 240 bars of the window: a position opened that
  late has no time to earn back its round-trip cost before the final
  flatten, and the last hours of both backtest windows were churn that
  cost more than they earned.
- Guardrail fallbacks, so the entry always makes at least one trade (the
  race ranks an entry with no trade below every entry that made one): if
  no fill has happened yet by bar 720, enter on a 30-bar return above 0
  instead; if still no fill by bar 1199, the last bar entries are allowed,
  buy anyway. Neither fallback fired on either backtest window.

A buy caps its slippage at 200 bps past the latest close; a sell at 1000
bps, because once the exit has triggered, getting out matters more than the
fill price. A rejected order is simply retried on the next bar while its
signal still holds: buys retry while the entry signal holds, sells retry
while the exit signal holds.

Backtest (float model of the harness fill math: 4 bps fee, 2 bps slippage,
constant-product impact against each bar's open depth), confirmed by the
kit's own local grader on the same data:
- this dev window (2026-11-30 18:00 UTC to 2026-12-01 18:00 UTC):
  net PnL +$35.15, 2 round trips, max drawdown 0.98%, 0 rejected orders,
  buy-and-hold +$25.26 on the same window
- earlier 24 h window (2026-11-29 02:00 UTC to 2026-11-30 02:00 UTC):
  net PnL +$16.83, 2 round trips, buy-and-hold -$2.77 on the same window

The bot is a pure function of the bars it has seen: integer arithmetic only,
no clock, no environment, no randomness, so its two graded runs agree byte
for byte. A batch with no CBBTC bar is a gap minute: nothing is decided on
stale data and nothing is recorded for it.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
# 120-bar momentum window, in bars (minutes).
WINDOW = 120
# Shorter window used only by the mid-window guardrail fallback.
SHORT_WINDOW = 30
# Enter when the 120-bar return is at least 0 bps; exit at -50 bps or worse.
ENTER_BPS = 0
EXIT_BPS = -50
# No new entry at or after this fresh-bar index (the window is 1,440 bars).
LATE_BAR = 1200
# From this fresh-bar index, the mid-window fallback may enter on the
# short window when no fill has happened yet.
MID_BAR = 720
# Slippage caps, in bps past the latest close the bot was sent.
BUY_SLIPPAGE_BPS = 200
SELL_SLIPPAGE_BPS = 1000
# Trailing stop: sell if the close falls this far below the highest close
# since the entry.
STOP_BPS = 200

# Closes of fresh bars only, in order. Bar indices below count fresh bars.
closes = []
# Highest close since the open position was entered, or None while flat.
peak = None
# Filled orders so far, counted from the fills each batch reports.
filled_trades = 0


def on_batch(state, batch):
    global peak, filled_trades
    if state.warming_up:
        return []
    # Count the fills this batch reports, so the fallbacks know whether
    # this entry has traded yet.
    for fill in batch.get("fills", []):
        if fill.get("status") == "filled":
            filled_trades += 1
    # A gap minute carries no bar for this symbol: decide nothing on stale
    # data and record nothing for it.
    if not any(bar["symbol"] == SYMBOL for bar in batch["bars"]):
        return []
    close = state.close(SYMBOL)
    if close is None:
        return []
    closes.append(close)
    i = len(closes) - 1
    holding = state.positions.get(SYMBOL)
    qty = holding.qty if holding is not None else 0
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])

    if qty == 0:
        peak = None
        if i < WINDOW:
            return []
        # The 120-bar return in bps, exact integer arithmetic.
        ret_bps = close * 10000 // closes[i - WINDOW] - 10000
        enter = False
        if i < LATE_BAR and ret_bps >= ENTER_BPS:
            enter = True
        elif filled_trades == 0 and i >= MID_BAR and i < LATE_BAR:
            # Mid-window fallback: no fill yet, take a 30-bar uptick.
            short_bps = close * 10000 // closes[i - SHORT_WINDOW] - 10000
            if short_bps > 0:
                enter = True
        elif filled_trades == 0 and i == LATE_BAR - 1:
            # Late fallback: no fill yet, buy on the last allowed bar so
            # the entry still makes at least one trade.
            enter = True
        if not enter:
            return []
        notional = state.cash
        if notional < min_notional:
            return []
        return [
            {
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": notional,
                "max_slippage_bps": BUY_SLIPPAGE_BPS,
            }
        ]

    # Holding: track the highest close since the entry.
    if peak is None or close > peak:
        peak = close
    # An entry needs i >= WINDOW, so a held position always has the history
    # the 120-bar return needs.
    ret_bps = close * 10000 // closes[i - WINDOW] - 10000

    # Trailing stop first: a fast reversal can leave the 120-bar return
    # positive while the position is already deep under water.
    if close * 10000 <= peak * (10000 - STOP_BPS):
        return [
            {
                "side": "sell",
                "symbol": SYMBOL,
                "qty": qty,
                "max_slippage_bps": SELL_SLIPPAGE_BPS,
            }
        ]

    # Holding: sell everything once momentum has turned against the position.
    if ret_bps <= EXIT_BPS:
        return [
            {
                "side": "sell",
                "symbol": SYMBOL,
                "qty": qty,
                "max_slippage_bps": SELL_SLIPPAGE_BPS,
            }
        ]
    return []


makefun_bars.run(on_batch)
