"""Holt level+trend precursor on a slow board-heating ramp (30 seeds).

Model: board temperature rises 3.0 degC with a 600 s time constant after the heater turns on.
Baseline sigma 0.35 degC, so Z = dT / 0.35. Holt alpha 0.05, beta 0.01 at 2 Hz.
PRECURSOR: level > 1.5, trend > 0.002 Z/s for 30 s, predicted time-to-RED < 900 s.
"""
import csv, os
import numpy as np

FS, SIGMA, ON = 2, 0.35, 60.0
A, B = 0.05, 0.01
OUT = os.path.join(os.path.dirname(__file__), "..", "results")


def run(seed, return_trace=False):
    rng = np.random.default_rng(seed)
    t = np.arange(20 * 60 * FS) / FS
    dT = np.where(t > ON, 3.0 * (1 - np.exp(-(t - ON) / 600.0)), 0.0) + rng.normal(0, 0.08, t.size)
    z = dT / SIGMA
    level, trend, persist = z[0], 0.0, 0
    pre = tts = None
    for i in range(1, t.size):
        prev = level
        level = A * z[i] + (1 - A) * (level + trend)
        trend = B * (level - prev) + (1 - B) * trend
        tr_s = trend * FS
        persist = persist + 1 if (level > 1.5 and tr_s > 0.002) else 0
        if pre is None and persist >= 30 * FS and level < 4.0:
            est = (4.0 - level) / tr_s
            if est < 900:
                pre, tts = t[i], est
    red = next((t[i] for i in range(2, t.size) if z[i] > 4 and z[i - 1] > 4 and z[i - 2] > 4), None)
    res = dict(seed=seed, precursor_s=round(float(pre - ON), 1), red_s=round(float(red - ON), 1), lead_s=round(float(red - pre), 1), predicted_tts_s=round(float(tts), 1))
    return (res, t, z) if return_trace else res


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = [run(s) for s in range(1, 31)]
    with open(os.path.join(OUT, "precursor_holt.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    lead = [r["lead_s"] for r in rows]
    print(f"Precursor lead over 30 seeds: median {np.median(lead):.0f} s, range {min(lead):.0f}-{max(lead):.0f} s")
    print(f"Example (seed 7): {run(7)}")


if __name__ == "__main__":
    main()
