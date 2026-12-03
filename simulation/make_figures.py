"""Regenerate the figures in results/ from the models."""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
from sentinel_sim.models import simulate, residual_cusum_detector, CAL_MIN, FS, Z_RED, SIGMA_FLOOR_T, CUSUM_H, DRIFT_START, DRIFT_RATE
import precursor_holt, lora_channel

OUT = os.path.join(os.path.dirname(__file__), "..", "results")
BLUE, ORANGE, INK, MUTED = "#2F64B8", "#E8731A", "#1d2330", "#6b7280"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e3e6ec"})


def fig_drift(seed=7):
    fig, ax = plt.subplots(2, 2, figsize=(9, 5.2), sharex=True, gridspec_kw=dict(hspace=0.3, wspace=0.22))
    for col, (drift_on, title) in enumerate(((False, "A: healthy sensor, room warms 1.5 °C at t = 14 min"),
                                              (True, "B: NTC drifts +0.20 °C/min from t = 2 min"))):
        t, s = simulate(seed, drift_on)
        nc = int(CAL_MIN * 60 * FS)
        mu, sd = s["ntc"][:nc].mean(), max(s["ntc"][:nc].std(), SIGMA_FLOOR_T)
        z = np.abs(s["ntc"] - mu) / sd
        alarm, td, tr = residual_cusum_detector(t, s, return_trace=True)
        sel, sd2 = t >= CAL_MIN, td >= CAL_MIN
        ax[0, col].plot(t[sel] - CAL_MIN, z[sel], color=BLUE, lw=1); ax[0, col].axhline(Z_RED, color=INK, ls="--", lw=0.8)
        ax[0, col].set_ylim(0, 25); ax[0, col].set_title(title, fontsize=9, loc="left")
        ax[1, col].plot(td[sd2] - CAL_MIN, np.minimum(tr[sd2], 60), color=ORANGE, lw=1.5); ax[1, col].axhline(CUSUM_H, color=INK, ls="--", lw=0.8)
        ax[1, col].set_ylim(0, 60); ax[1, col].set_xlabel("minutes after calibration")
        if alarm is not None:
            ax[1, col].text(alarm + 0.3, 40, f"SENSOR_DRIFT at {max(0, alarm - DRIFT_START) * DRIFT_RATE:.2f} °C", fontsize=8)
        else:
            ax[1, col].text(0.5, 40, "no alarm: residual ignores the real room change", fontsize=8)
    ax[0, 0].set_ylabel("|Z| of NTC alone"); ax[1, 0].set_ylabel("CUSUM on residual")
    fig.suptitle("SIMULATION: plain Z-score vs SENTINEL cross-sensor check", fontsize=10, x=0.02, ha="left")
    fig.savefig(os.path.join(OUT, "fig_drift.png"), dpi=180, bbox_inches="tight"); plt.close(fig)


def fig_precursor(seed=7):
    res, t, z = precursor_holt.run(seed, return_trace=True)
    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.plot((t - 60) / 60, z, color=BLUE, lw=1)
    ax.axhline(4, color=INK, ls="--", lw=0.8); ax.axvline(res["precursor_s"] / 60, color=ORANGE, lw=1.4); ax.axvline(res["red_s"] / 60, color=INK, ls=":", lw=1)
    ax.text(res["precursor_s"] / 60 - 0.1, 8.5, f"PRECURSOR\n(predicts {res['predicted_tts_s']:.0f} s)", ha="right", fontsize=8)
    ax.text(res["red_s"] / 60 + 0.1, 8.5, f"fault confirmed\nlead {res['lead_s']:.0f} s", fontsize=8)
    ax.set_xlim(-1, 12); ax.set_ylim(-1, 10); ax.set_xlabel("minutes after slow heater ramp starts"); ax.set_ylabel("Z")
    ax.set_title("SIMULATION: Holt trend precursor vs reactive threshold", fontsize=9, loc="left")
    fig.savefig(os.path.join(OUT, "fig_precursor.png"), dpi=180, bbox_inches="tight"); plt.close(fig)


def fig_lora():
    ta = lora_channel.airtime_s(24); n = np.arange(1, 201)
    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.plot(n, 100 * np.exp(-2 * n * ta / 30), color=MUTED, lw=2, label="fixed 30 s broadcast")
    ax.plot(n, 100 * np.exp(-2 * n * ta / 120), color=BLUE, lw=2, label="adaptive 120 s (SENTINEL)")
    ax.axvline(32, color=MUTED, ls=":", lw=0.8); ax.set_ylim(40, 100); ax.legend(frameon=False)
    ax.set_xlabel(f"nodes on one channel (24 B digest, SF7, {ta * 1000:.1f} ms)"); ax.set_ylabel("delivery %")
    ax.set_title("CALCULATED: pure-ALOHA digest delivery", fontsize=9, loc="left")
    fig.savefig(os.path.join(OUT, "fig_lora.png"), dpi=180, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fig_drift(); fig_precursor(); fig_lora(); print("figures written to results/")
