"""Monte-Carlo: plain Z-score vs SENTINEL residual CUSUM.

Case A: healthy sensors, the room warms 1.5 degC  -> any alarm is a FALSE alarm.
Case B: NTC drifts +0.20 degC/min                 -> alarm should fire; report drift size at alarm.
"""
import csv, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from sentinel_sim.models import simulate, z_detector, residual_cusum_detector, DRIFT_START, DRIFT_RATE

RUNS = 40
OUT = os.path.join(os.path.dirname(__file__), "..", "results")


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for seed in range(RUNS):
        for case, drift_on in (("room_change", False), ("drift", True)):
            t, s = simulate(seed, drift_on)
            zt = z_detector(t, s)
            ct = residual_cusum_detector(t, s)
            rows.append(dict(seed=seed, case=case,
                             z_alarm_min=None if zt is None else round(zt, 2),
                             cusum_alarm_min=None if ct is None else round(ct, 2),
                             z_drift_at_alarm=None if (zt is None or not drift_on) else round(max(0, zt - DRIFT_START) * DRIFT_RATE, 3),
                             cusum_drift_at_alarm=None if (ct is None or not drift_on) else round(max(0, ct - DRIFT_START) * DRIFT_RATE, 3)))
    with open(os.path.join(OUT, "drift_montecarlo.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    rc = [r for r in rows if r["case"] == "room_change"]
    dr = [r for r in rows if r["case"] == "drift"]
    z_fa = sum(r["z_alarm_min"] is not None for r in rc)
    c_fa = sum(r["cusum_alarm_min"] is not None for r in rc)
    z_det = sum(r["z_alarm_min"] is not None for r in dr)
    c_det = [r["cusum_drift_at_alarm"] for r in dr if r["cusum_drift_at_alarm"] is not None]
    print(f"Room-change runs, false alarms : Z-score {z_fa}/{RUNS}   SENTINEL {c_fa}/{RUNS}")
    print(f"Drift runs, detected            : Z-score {z_det}/{RUNS}   SENTINEL {len(c_det)}/{RUNS}")
    if c_det:
        print(f"SENTINEL drift at detection     : median {np.median(c_det):.2f} degC, 90th pct {np.percentile(c_det, 90):.2f} degC")
    return dict(z_fa=z_fa, c_fa=c_fa, z_det=z_det, c_det=len(c_det), med=float(np.median(c_det)) if c_det else None,
                p90=float(np.percentile(c_det, 90)) if c_det else None)


if __name__ == "__main__":
    main()
