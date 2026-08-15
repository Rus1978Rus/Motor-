# SmoothGuard

*Languages: **English** · [Русский](README.ru.md)*

**An execution layer for trading bots: kills whipsaw and cuts fees.**
Not a signal, not a prediction, not a profit promise — a tiny module that
makes your existing strategy trade less and behave calmer.

---

## The problem

Bots don't only lose on bad trades — they bleed on **churn**. When a signal
hovers around the buy/sell line, the bot flips back and forth and burns the
account on fees. That's *whipsaw*.

## What SmoothGuard does

It replaces the hard switch with a **dead zone** around the line: the state
flips only once the signal clears ±`band`. Inside the zone the bot holds and
stays quiet. Plus an optional **smooth position size** instead of all-or-nothing.

```python
from deadband import DeadbandGate

gate = DeadbandGate(band=0.02)   # 2% dead zone
state = gate.update(signal)      # signal centered on 0, e.g. (fast - slow) / slow
# state == 1 -> in position, 0 -> flat. Flips only outside ±band.
```

Pure standard-library Python, zero dependencies — drops into any bot loop.

## Proof (real data)

Same strategy (SMA 20/60 cross), the **only** difference is the ±2% dead
zone. Data: real daily prices from [Coin Metrics](https://github.com/coinmetrics/data),
2017–2026, fee 0.1% (Binance spot taker).

| Market | Trades | Fees | Max drawdown |
|--------|:------:|:----:|:------------:|
| BTC    | 67 → **51** | 6.7% → **5.1%** | 68.9 → **65.9** |
| ETH    | 55 → **45** | 5.5% → **4.5%** | 72.8 → **70.3** |
| LTC    | 61 → **49** | 6.1% → **4.9%** | 86.8 → **85.8** |
| **Average** | **−21%** | **−21%** | slightly better on all |

![Real backtest](charts/real.png)

Reproduce:

```bash
python backtest.py              # pulls real data from GitHub
python backtest.py --synthetic  # offline, on synthetic data
```

## What it does NOT do (honest boundary)

- **It does not predict the market.** On a bad signal the dead zone just
  loses money more slowly. The edge is in *your* strategy, not here.
- **It does not reliably improve profit.** In the width sweep, PnL wanders
  with no pattern; plain buy & hold even beat the strategy. SmoothGuard makes
  a strategy **cheaper and calmer**, not smarter.
- The one thing proven solid: **−21% trades and fees across all three real
  markets**, with slightly lower drawdown.

## The one knob

`band` is the *turnover ↔ responsiveness* trade-off. Sweep on real BTC:

| Dead zone | Trades | Fees |
|:---------:|:------:|:----:|
| 0% (hard) | 67 | 6.7% |
| 2% | 51 | 5.1% |
| 5% | 33 | 3.3% |

Wider zone → less turnover but more lag. The payoff is biggest on
**high-frequency** and **high-fee** setups where turnover eats the account
(intraday saves more than daily — many more trades to cut).

For a width that adapts to the signal's current noise, use
`adaptive_band(recent_signals)`.

## Files

| File | What it is |
|------|-----------|
| `deadband.py` | Core: `DeadbandGate`, `soft_position`, `adaptive_band`. No dependencies. |
| `backtest.py` | Reproducible backtest on real data (or synthetic fallback). |
| `example.py` | 30-second demo: same signal, hard threshold vs dead zone. |
| `charts/` | `real.png` (real data), `synthetic.png` (30-path Monte Carlo). |

## Install

```bash
git clone <this-repo> && cd motor-
python example.py                 # core has no dependencies
python backtest.py                # reproduce the results on real data
pip install -r requirements.txt   # only needed to regenerate the chart
```

> The trading bot that uses this smoothness core lives in a separate
> repository — this repo is just the engine.

## Tests & metrics

```bash
python -m unittest discover -s tests -v      # 15 tests, pure stdlib
```

Tests cover the gate (hysteresis, edges, `band=0`, errors), `soft_position`
and `adaptive_band`. The gate also tracks execution quality — read it any
time via `gate.stats`:

```python
gate.stats  # {'updates': 16, 'flips': 2, 'in_zone_fraction': 0.56, 'avg_hold': 5.5}
```

`flips` is the whipsaw count, `in_zone_fraction` how often the signal sat in
the dead zone, `avg_hold` the mean run length between flips.

## Disclaimer

Educational execution / risk-management tool. **Not financial advice.**
Crypto trading carries risk of loss. Past — let alone synthetic — results do
not guarantee future performance. No profit is promised.

## License

MIT — see [LICENSE](LICENSE).
