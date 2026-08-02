# -*- coding: utf-8 -*-
"""
Reproducible backtest: does the dead zone actually cut trades and fees?

Same strategy (SMA-cross), the ONLY difference is the dead zone. Reports
trades, fee drag, and max drawdown — hard threshold vs SmoothGuard.

Data: real daily prices from the public Coin Metrics community repo on
GitHub (BTC/ETH/LTC). Falls back to clearly-labelled synthetic data if the
network is unavailable, so it always runs.

    python backtest.py            # real data if reachable, else synthetic
    python backtest.py --synthetic

Not financial advice. Shows execution mechanics, not profitability.
"""
from __future__ import annotations
import sys, csv, io, urllib.request

from deadband import DeadbandGate

FEE = 0.001          # 0.1% per trade (Binance spot taker)
FAST, SLOW = 20, 60  # daily SMA windows
BAND = 0.02          # dead zone: +-2% of the relative SMA spread
CM = "https://raw.githubusercontent.com/coinmetrics/data/master/csv/{}.csv"


# ---------- data ----------
def fetch_real(asset: str, start_year: int = 2017):
    url = CM.format(asset)
    raw = urllib.request.urlopen(url, timeout=60).read().decode()
    rdr = csv.reader(io.StringIO(raw))
    head = next(rdr)
    ip = head.index("PriceUSD")
    px = []
    for row in rdr:
        if len(row) > ip and row[ip] and int(row[0][:4]) >= start_year:
            px.append(float(row[ip]))
    return px


def make_synthetic(seed: int = 1000, n: int = 2500):
    """Deterministic regime-switching random walk. LABELLED synthetic."""
    import random
    rng = random.Random(seed)
    mu, sigma, p, out = 0.0, 0.009, 100.0, []
    for _ in range(n):
        if rng.random() < 1 / 250:
            mu = rng.choice([0.0006, 0.0, -0.0006, 0.0])
        if rng.random() < 1 / 400:
            sigma = rng.choice([0.009, 0.016, 0.006])
        p *= 2.718281828 ** (mu + sigma * rng.gauss(0, 1))
        out.append(p)
    return out


# ---------- engine ----------
def sma(x, w):
    out = [None] * len(x)
    s = 0.0
    for i, v in enumerate(x):
        s += v
        if i >= w:
            s -= x[i - w]
        if i >= w - 1:
            out[i] = s / w
    return out


def run(price, band):
    f, s = sma(price, FAST), sma(price, SLOW)
    gate = DeadbandGate(band)
    pos = [0] * len(price)
    for t in range(len(price)):
        if f[t] is None or s[t] is None:
            gate.reset(0)
            pos[t] = 0
        else:
            pos[t] = gate.update((f[t] - s[t]) / s[t])
    eq = [1.0] * len(price)
    trades = 0
    peak = 1.0
    maxdd = 0.0
    for t in range(1, len(price)):
        e = eq[t - 1]
        if pos[t] != pos[t - 1]:
            e *= (1 - FEE)
            trades += 1
        e *= (1 + (price[t] / price[t - 1] - 1) * pos[t - 1])
        eq[t] = e
        peak = max(peak, e)
        maxdd = max(maxdd, 1 - e / peak)
    return dict(eq=eq, pos=pos, trades=trades,
                fees=trades * FEE * 100, dd=maxdd * 100,
                pnl=(eq[-1] - 1) * 100)


# ---------- report ----------
def main():
    synthetic = "--synthetic" in sys.argv
    series = {}
    if not synthetic:
        try:
            for a in ("btc", "eth", "ltc"):
                series[a.upper()] = fetch_real(a)
            source = "REAL daily prices, Coin Metrics (GitHub), 2017-2026"
        except Exception as exc:                       # noqa: BLE001
            print(f"[!] network unavailable ({exc}); using synthetic.\n")
            synthetic = True
    if synthetic:
        series = {f"SYN{i}": make_synthetic(1000 + i) for i in range(3)}
        source = "SYNTHETIC (not a real market) — mechanism demo only"

    print("SmoothGuard backtest ·", source)
    print("=" * 68)
    print(f"{'market':>7} | {'trades H->S':>13} | {'fees% H->S':>13} | {'maxDD% H->S':>14}")
    print("-" * 68)
    d_tr = d_fe = 0.0
    for name, px in series.items():
        h, s = run(px, 0.0), run(px, BAND)
        d_tr += (s["trades"] - h["trades"]) / h["trades"]
        d_fe += (s["fees"] - h["fees"]) / max(h["fees"], 1e-9)
        print(f"{name:>7} | {h['trades']:>5} -> {s['trades']:<4} | "
              f"{h['fees']:>5.1f} -> {s['fees']:<5.1f} | "
              f"{h['dd']:>5.1f} -> {s['dd']:<5.1f}")
    n = len(series)
    print("-" * 68)
    print(f"Average over {n} markets: trades {d_tr/n*100:+.0f}%, "
          f"fees {d_fe/n*100:+.0f}%  (dead zone = +-{BAND*100:.0f}%)")
    print("\nNo profit is promised: the dead zone cuts turnover and fees, "
          "it does not predict the market.")


if __name__ == "__main__":
    main()
