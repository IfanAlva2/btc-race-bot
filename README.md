# btc-race-bot

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/IfanAlva2/btc-race-bot/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/IfanAlva2/btc-race-bot/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A dip-reversion trading bot for make.fun's Race a BTC trading bot live for 24 hours. It trades cbBTC/USDC on 1-minute bars with $1,000 of paper money, long only. The bot sits in cash and buys only after a dip of at least 50 bps below the trailing 120-bar high, scaling in quarters; it banks half the position at +80 bps and lets the rest run on a 150 bps trailing stop.

## Strategy

- **Entry (dip):** close ≥ 50 bps below the trailing 120-bar high, and the last two closes rose in a row.
- **Scale-in:** a quarter of the cash at the signal, then a quarter each at +5, +10 and +15 bars, each only if the close is still ≥ 20 bps below the trailing 120-bar high.
- **Scale-out:** sell half the position once the close is ≥ 80 bps above the entry price.
- **Stops:** trailing 150 bps below the peak since entry; hard stop 100 bps below entry; time stop 240 bars (4h). No new entries after bar 1200.

## Dev-window result (grade-local, process driver)

| | v1 | v2 | v3 | **this bot** |
|---|---|---|---|---|
| Full window | +$34.98 | +$35.07 | +$36.31 | **+$37.00** |
| First half (trending +2.54%) | +$26.34 | +$25.11 | +$25.11 | **+$25.57** |
| Second half (flat +0.11%) | −$3.74 | +$1.14 | +$2.30 | **+$3.57** |
| Round trips / win rate | 3 / 66.7% | 5 / 80% | 4 / 100% | 4 / 100% |
| Max drawdown | 1.28% | 0.92% | 0.92% | **0.80%** |

Every change was kept only if it improved or did not hurt both halves of the dev window. Rejected along the way: volatility-adaptive thresholds, breakout entries, scale-out in thirds, and time-of-day filters. See the docstring in `main.py` for the full tested-and-rejected list.

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=nybv12xe&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
