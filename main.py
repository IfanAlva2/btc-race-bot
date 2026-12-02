#!/usr/bin/env python3
"""BTC trading bot for make.fun btc-race-24h-20261201-1800.

A dip-reversion bot, long only, at most one open position. It buys dips of
at least 50 bps below the trailing 120-bar high, scaling in quarters, and
banks half the position at +80 bps. Built through four rounds of testing on
the kit's frozen dev window; every change was kept only if it improved or
did not hurt both halves of the window.

v3 recap (grade-local verified): +$36.31 full window, halves +$25.11 / +$2.30,
4 round trips, 100% win rate, 0.92% max drawdown. v3 = dip-only (>= 50 bps
below the 120-bar high after two rising closes), scale-in in 2 halves (half
now, half 5 bars later if the dip is still >= 30 bps), scale-out (half at
+80 bps), trailing stop 150 bps / hard stop 100 bps / 240-bar time stop, no
entries after bar 1200.

WHAT WAS TESTED AND REJECTED IN THE v4 ROUND (each tested on BOTH halves
standalone with the validated simulator — see ../dp-analysis/v4_candidates.py;
a change was kept only if it improved or did not hurt both halves):
  (a) VOLATILITY-ADAPTIVE thresholds — REJECTED, all variants. Adapting the
      dip threshold to recent mean |1m move| (win 60 or 120, clamp 0.6-1.6)
      admits worse dips in calm stretches: full $21.05-29.69, H2 as bad as
      -$10.18. Adapting the trailing stop alone changes nothing (it never
      binds — v3's exits are by time stop). Range-based adaptation is worst
      (full $11.70, H2 -$15.67). Note the regimes barely differ in 1-minute
      volatility anyway (mean |1m| 4.17 bps in H1 vs 4.23 in H2); they differ
      in TREND (+2.54% vs +0.11%), which a volatility measure cannot see.
  (b) FINER TRANCHES, scale-out — REJECTED. Scale-out in thirds (+60/+100/
      trailing): full $30.17, H1 $22.45. Scale-in in 3 tranches: full $33.89.
      Scale-in in 5 tranches: full $35.37 (H1/H2 beat v3 but the full window
      does not — the full window is not the sum of the halves, because trades
      cross the half boundary).
  (c) BREAKOUT LEG (new 60-min high +5/+10 bps, v3 exit discipline) —
      REJECTED, decisively. Full window falls to $23.48 in every variant:
      the breakout trades lose ~$13 in the trending first half. The DP had
      zero breakouts for a reason — on 1-minute bars, a new high is usually
      the top of a noise spike, not the start of a run.
  (d) TIME-OF-DAY filter — NOT TESTED, rejected on principle before testing.
      Dip signals cluster at 00/01/20/22 UTC in H1 (mean forward return
      +94 bps) and 13-16 UTC in H2 (+3.8 bps) — but that is exactly the H1/H2
      regime split (H1 = 18:00-06:00 UTC trending, H2 = 06:00-18:00 UTC
      flat), not an hour effect. An hour filter fitted to one 24h window
      would be pure overfitting.

THE ONE CHANGE THAT SURVIVED (v4):
  - SCALE-IN IN 4 QUARTERS instead of 2 halves: a quarter of the cash at the
    signal, then a quarter each at +5, +10 and +15 bars, each only if the
    close is still >= 20 bps below the trailing 120-bar high. Full window
    $36.31 -> $37.00, first half $25.11 -> $25.57, second half $2.30 -> $3.57,
    drawdown 0.92% -> 0.80%. The gain is SMALL (+$0.69, +1.9%) but it is
    consistent: every 4-tranche variant tested (spacing 3, 4 or 5 bars;
    si_drop 10, 20 or 30) beats v3 on BOTH halves, and si_drop 10 and 20
    give identical results (a plateau, not a knife-edge). Reason: when a dip
    deepens over the next 15 bars, the later quarters buy lower — averaging
    the entry down — and when it recovers fast, the unspent cash simply stays
    idle. It is the same lesson the top entries' ~422 fills teach (split the
    order), applied across bars instead of within one reply.
  - (Added after the first v4 grade — see REVISION below.)

REVISION (after the first v4 grade, +$37.00 verified):
  The first grade confirmed the simulator exactly (+$37.00, 24 fills, 0
  rejected, determinism PASS). One structural guardrail was then added, and
  it changes NOTHING on the dev window (verified: the re-grade is
  byte-identical in outcome): a pending scale-in tranche is now SKIPPED if an
  exit trigger (trailing stop, hard stop or time stop) has already fired on
  that bar. Before this change, the tranche buy was processed first and the
  exit was delayed one bar — buying more into a position the bot is about to
  stop out of. It can only prevent adding to a dying position, never a win,
  so it is kept as a race-window guardrail, not a fitted parameter.
  A second candidate revision was TESTED AND REJECTED: a "breakeven guard"
  (exit the rest once it falls back to +0/+20/+40/+50/+60/+70 bps after the
  scale-out). It looked tempting — full window $38.34 at +40, $40.06 at +50
  — but the level is a knife-edge fitted to ONE trade (trade 4 in the flat
  second half): +40 -> $38.34, +50 -> $40.06, +60 -> $35.65, a $4.41 swing
  from a 10 bps change, driven by slot-timing side effects. Rejected as
  overfitting; the guard is NOT in the bot.

Strategy (original, written for this study): dip-reversion with 4-tranche
scale-in and scale-out, long only.
  Entry (flat, after 120 bars of history):
    - DIP: the close is >= 50 bps below the trailing 120-bar high AND the
      last two closes rose in a row (the fall has stopped and turned).
    - SCALE-IN: buy a QUARTER of the cash now; buy another quarter at +5,
      +10 and +15 bars, each only if the close is still >= 20 bps below the
      trailing 120-bar high. If the dip is gone by then, the cash stays idle
      until the next signal.
  Exit (in a position, whole or half position, first trigger wins):
    - SCALE-OUT: the close is >= 80 bps above the entry price: sell HALF the
      position (once per trade). Locks in a win even if the bounce fades.
    - TRAILING STOP: the close falls >= 150 bps below the highest close
      since entry: sell the rest.
    - HARD STOP: the close falls >= 100 bps below the entry price: sell all.
    - TIME STOP: 240 bars (4 hours) have passed since entry: sell the rest.
  Size: at most one open position; the entry is split into four quarters.

Deterministic: integer arithmetic on the bars' integer closes only; no clock,
no network, no files, no randomness. Two runs on the same data produce identical
orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
# Bars of history before the bot may trade (2 hours).
LOOKBACK = 120
# Entry: close this far (bps) below the trailing LOOKBACK-bar high.
DROP_BPS = 50
# Scale-in: buy the entry in this many equal tranches, spaced this many bars
# apart, each only if the close is still this far (bps) below the trailing
# LOOKBACK-bar high. v4: 4 quarters at +0/+5/+10/+15 bars, si_drop 20
# (was 2 halves at +0/+5, si_drop 30 in v3).
SCALE_IN_TRANCHES = 4
SCALE_IN_BARS = 5
SCALE_IN_DROP_BPS = 20
# Exit: scale out half the position once the close is this far above entry.
SCALE_OUT_BPS = 80
# Exit: trailing stop (bps below the peak since entry).
TRAIL_BPS = 150
# Exit: hard stop (bps below the entry price).
HARD_BPS = 100
# Exit: maximum bars held (4 hours).
TIME_BARS = 240
# The competition window is 1,440 one-minute bars (kit rules). A position
# opened after bar WINDOW_BARS - TIME_BARS cannot reach its time stop before
# the window ends and would be force-flattened at the last close.
WINDOW_BARS = 1440
# Orders are rejected if they would fill further than this from the latest close.
MAX_SLIPPAGE_BPS = 100

# Integer closes, oldest first, appended as the bars arrive.
closes = []
# Highest close since the current position was opened.
peak_since_entry = 0
# Close at which the current position was opened.
entry_price = 0
# Batch seq at which the current position was opened.
entry_seq = -1
# Whether the scale-out half-sale has already happened for this trade.
scaled_out = False
# Pending scale-in tranches: list of (batch seq, tranche index k, n tranches).
# Tranche k (1..n-1) buys 1/(n-k) of the cash that remains when it fires, so
# the last tranche always spends everything left.
pending_tranches = []


def on_batch(state, batch):
    global peak_since_entry, entry_price, entry_seq, scaled_out, pending_tranches
    if state.warming_up:
        return []
    close = state.close(SYMBOL)
    if close is None:
        return []
    closes.append(close)
    if len(closes) < LOOKBACK + 1:
        return []
    held = state.positions.get(SYMBOL)
    # Guardrail (see REVISION): never buy the next scale-in tranche on a bar
    # where an exit trigger has already fired — the position is about to be
    # stopped out, so adding to it can only lose. Fall through to the exit
    # logic below instead. On the dev window this never fires, so the grade
    # is unchanged; it is race-window protection.
    if held is not None and held.qty > 0:
        if close > peak_since_entry:
            peak_since_entry = close
        _trail = (peak_since_entry - close) * 10000 // peak_since_entry
        _hard = (entry_price - close) * 10000 // entry_price
        if (_trail >= TRAIL_BPS or _hard >= HARD_BPS
                or (state.seq - entry_seq) >= TIME_BARS):
            pending_tranches = []
    # Pending scale-in tranches: buy the next quarter, but only if the dip is
    # still there. Runs before the exit checks for this bar.
    due = [t for t in pending_tranches if t[0] == state.seq]
    pending_tranches = [t for t in pending_tranches if t[0] != state.seq]
    for (_, k, ntr) in due:
        if held is not None and held.qty > 0 and state.cash > 0:
            high = max(closes[-LOOKBACK:])
            drop = (high - close) * 10000 // high
            if drop >= SCALE_IN_DROP_BPS:
                spend = state.cash // (ntr - k)
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": spend,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
    if held is None or held.qty == 0:
        # Flat: look for a dip entry. Buy the first quarter now, schedule the
        # rest. Never open a position that cannot reach its time stop before
        # the window ends (see WINDOW_BARS above). len(closes) is the 1-based
        # bar count, so this skips entries decided after bar 1200, matching
        # the simulator's rule exactly.
        if len(closes) - 1 > WINDOW_BARS - TIME_BARS:
            return []
        high = max(closes[-LOOKBACK:])
        drop = (high - close) * 10000 // high
        rising = closes[-1] > closes[-2] > closes[-3]
        if drop >= DROP_BPS and rising:
            peak_since_entry = close
            entry_price = close
            entry_seq = state.seq
            scaled_out = False
            pending_tranches = [(state.seq + SCALE_IN_BARS * k, k, SCALE_IN_TRANCHES)
                                for k in range(1, SCALE_IN_TRANCHES)]
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": state.cash // SCALE_IN_TRANCHES,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []
    # In a position: check the exits, first trigger wins.
    if close > peak_since_entry:
        peak_since_entry = close
    trail = (peak_since_entry - close) * 10000 // peak_since_entry
    hard = (entry_price - close) * 10000 // entry_price
    up = (close - entry_price) * 10000 // entry_price
    orders = []
    # Scale out half the position once it is up SCALE_OUT_BPS.
    if not scaled_out and up >= SCALE_OUT_BPS:
        scaled_out = True
        pending_tranches = []
        half_qty = held.qty // 2
        if half_qty > 0:
            orders.append({"side": "sell", "symbol": SYMBOL, "qty": half_qty,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
    # Exit the rest (or all, if the scale-out did not happen) on stop/time.
    if trail >= TRAIL_BPS or hard >= HARD_BPS or (state.seq - entry_seq) >= TIME_BARS:
        pending_tranches = []
        remaining = held.qty if held is not None else 0
        # If the scale-out just sold half in this same reply, the remaining
        # quantity is what is left after that sale.
        if orders:
            remaining = held.qty - orders[0]["qty"]
        if remaining > 0:
            orders.append({"side": "sell", "symbol": SYMBOL, "qty": remaining,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
    return orders


makefun_bars.run(on_batch)
