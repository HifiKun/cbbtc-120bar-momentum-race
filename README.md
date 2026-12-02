# cbbtc-120bar-momentum-race

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/HifiKun/cbbtc-120bar-momentum-race/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/HifiKun/cbbtc-120bar-momentum-race/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A BTC trading bot for make.fun's "Race a BTC trading bot live for 24 hours" bounty. It trades Coinbase Wrapped BTC (cbBTC) against USDC, minute by minute, on 1,000 USDC of paper money.

Strategy: 120-bar momentum rider, full size. Buy with all cash when the close is at or above the close 120 bars ago (2-hour return >= 0); sell everything when it is at least 50 bps below the close 120 bars ago. A 2% trailing stop from the highest close since entry guards against fast reversals. No new entry in the last 240 bars of the window, and guardrail fallbacks make sure the entry always makes at least one trade.

Backtested on the published dev window: net PnL +$35.15, 2 round trips (buy-and-hold +$25.26 on the same window). Checked on a second, earlier 24 h window: net PnL +$16.83, 2 round trips (buy-and-hold -$2.77 on the same window).

## Run it

Grade it on the dev window with the kit's own harness (from the unpacked kit directory):

```sh
node cli/makefun.mjs grade-local --kit . --bot /path/to/this/repo --driver process --worktree
```

`main.py` is the entrypoint (Python 3.13, standard library only); `vendor/makefun_bars.py` is a byte-identical copy of the kit's `sdk/makefun_bars.py` shim.

---

<sub>Entered on [make.fun](https://make.fun/?ref=6a1ay90r&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
