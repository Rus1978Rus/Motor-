# -*- coding: utf-8 -*-
"""
SmoothGuard — execution layer for trading bots.

Two tiny, dependency-free primitives that stop a bot from bleeding on
whipsaw and fees around a decision threshold:

  * DeadbandGate  — hysteresis: flip state only when the signal clears ±band.
  * soft_position — smooth 0..1 position size instead of hard on/off.

This is an EXECUTION / RISK layer. It does not predict the market and does
not promise profit. It makes an existing strategy trade less and calmer.
Pure standard library — drop it into any bot loop.
"""
from __future__ import annotations
import math

__all__ = ["DeadbandGate", "soft_position", "adaptive_band"]


class DeadbandGate:
    """Hysteresis gate around a threshold — the core anti-whipsaw primitive.

    Feed it a *centered* signal (e.g. fast_sma - slow_sma, normalised, so
    that 0 means "on the fence"). The gate flips to 1 only when the signal
    rises above +band, and back to 0 only when it falls below -band. Inside
    the ±band "dead zone" it holds its current state, so noise that jitters
    across zero produces no trades.

    Example
    -------
    >>> gate = DeadbandGate(band=0.02)      # 2% dead zone
    >>> gate.update(0.01)                   # inside dead zone -> hold
    0
    >>> gate.update(0.03)                   # clears +band -> go long
    1
    >>> gate.update(-0.01)                  # inside dead zone -> stay long
    1
    >>> gate.update(-0.05)                  # clears -band -> exit
    0
    """

    def __init__(self, band: float, start: int = 0) -> None:
        if band < 0:
            raise ValueError("band must be >= 0")
        self.band = float(band)
        self.state = int(start)
        # execution-quality counters (cheap; always on)
        self._updates = 0
        self._in_zone = 0
        self._flips = 0
        self._run = 0
        self._runs = []

    def update(self, signal: float) -> int:
        """Advance the gate with a new signal value; return current state (0/1)."""
        self._updates += 1
        if -self.band <= signal <= self.band:
            self._in_zone += 1
        prev = self.state
        if self.state == 0 and signal > self.band:
            self.state = 1
        elif self.state == 1 and signal < -self.band:
            self.state = 0
        if self.state != prev:
            self._flips += 1
            self._runs.append(self._run)
            self._run = 1
        else:
            self._run += 1
        return self.state

    def reset(self, start: int = 0) -> None:
        """Reset the state only; accumulated stats are kept."""
        self.state = int(start)

    @property
    def stats(self) -> dict:
        """Execution-quality metrics accumulated over update() calls.

        flips            — number of state changes (the whipsaw count)
        updates          — total signals processed
        in_zone_fraction — share of signals that landed inside the dead zone
        avg_hold         — mean length (in updates) of a held run (approx.)
        """
        avg_hold = (sum(self._runs) / len(self._runs)) if self._runs else 0.0
        return {
            "updates": self._updates,
            "flips": self._flips,
            "in_zone_fraction": round(self._in_zone / self._updates, 4)
                                if self._updates else 0.0,
            "avg_hold": round(avg_hold, 2),
        }


def soft_position(signal: float, temperature: float) -> float:
    """Smooth position size in [0, 1] via a logistic response.

    Instead of "all or nothing" at a threshold, scale exposure with signal
    strength: near the fence (signal ~ 0) size is ~0.5 and changes little;
    far from it, size saturates toward 0 or 1. `temperature` sets softness —
    smaller = sharper (closer to a hard switch), larger = gentler.

    This is the same Boltzmann/logistic curve used in probabilistic samplers;
    here it is a sizing knob, not a physical law.
    """
    if temperature <= 0:
        raise ValueError("temperature must be > 0")
    return 1.0 / (1.0 + math.exp(-signal / temperature))


def adaptive_band(recent_signals, k: float = 0.6) -> float:
    """Suggest a dead-zone width scaled to the signal's own recent noise.

    band = k * stdev(recent_signals). A wider band trades less but reacts
    slower; k in ~[0.4, 1.0] is a sane range. Pass a rolling window of the
    centered signal.
    """
    xs = [float(x) for x in recent_signals]
    n = len(xs)
    if n < 2:
        return 0.0
    mean = sum(xs) / n
    var = sum((x - mean) ** 2 for x in xs) / (n - 1)
    return k * math.sqrt(var)
