# -*- coding: utf-8 -*-
"""
30-second drop-in demo: same signal, hard threshold vs SmoothGuard gate.
Run: python example.py
"""
from deadband import DeadbandGate, soft_position

# A noisy signal that jitters across the 0 fence, then trends up, then down.
# In a real bot this would be (fast_sma - slow_sma) / slow_sma, an RSI offset,
# a z-score — anything centered on 0.
signal = [0.01, -0.01, 0.02, -0.02, 0.015, -0.03, 0.05, 0.06, 0.04,
          0.02, -0.01, -0.04, -0.06, -0.02, 0.01, -0.03]

# --- hard threshold: flip on every sign change (the whipsaw machine) ---
hard_state, hard_trades = 0, 0
for x in signal:
    new = 1 if x > 0 else 0
    hard_trades += new != hard_state
    hard_state = new

# --- SmoothGuard: only flip outside the +-2% dead zone ---
gate = DeadbandGate(band=0.02)
soft_trades, prev = 0, 0
for x in signal:
    s = gate.update(x)
    soft_trades += s != prev
    prev = s

print(f"hard threshold : {hard_trades} trades")
print(f"SmoothGuard     : {soft_trades} trades  "
      f"({(1 - soft_trades / hard_trades) * 100:.0f}% fewer)")
print(f"gate stats      : {gate.stats}")

# Smooth position sizing instead of on/off:
print("\nsoft position sizing (0..1) for the same signal:")
print("  ".join(f"{soft_position(x, 0.03):.2f}" for x in signal[:8]))
