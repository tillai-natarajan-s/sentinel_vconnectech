"""Sensor and detector models used for the SENTINEL simulation study.

All numbers here are model assumptions, not hardware measurements.
"""
import numpy as np

FS = 2.0            # sample rate, Hz
CAL_MIN = 10        # calibration length, minutes
RUN_MIN = 24        # evaluation window after calibration, minutes
DRIFT_START = 2.0   # minutes after calibration
DRIFT_RATE = 0.20   # degC per minute
ROOM_STEP_AT = 14.0 # minutes after calibration
ROOM_STEP = 1.5     # degC

# Sensor model: first-order thermal lag (s), white noise (degC), self-heating offset (degC), CPU-load coupling
SENSORS = {
    "ntc":   dict(tau=30.0,  noise=0.08, offset=0.0, load=0.0),
    "mpu":   dict(tau=90.0,  noise=0.06, offset=3.1, load=0.6),
    "stm32": dict(tau=120.0, noise=0.35, offset=5.4, load=1.0),
}

# Detector settings (same values as the firmware design)
Z_RED, Z_CONFIRM = 4.0, 3
SIGMA_FLOOR_T = 0.10
CUSUM_K, CUSUM_H = 0.5, 8.0
DECIM_S = 10.0
LAG_MATCH_S = 75.0
SLOPE_GATE = 0.10   # degC/min over 60 s


def lag(x, tau, fs=FS):
    y = np.empty_like(x)
    y[0] = x[0]
    a = 1.0 / (tau * fs)
    for i in range(1, len(x)):
        y[i] = y[i - 1] + a * (x[i] - y[i - 1])
    return y


def simulate(seed, drift_on):
    """Return time (min, 0 = calibration start) and the three sensor traces."""
    rng = np.random.default_rng(seed)
    n = int((CAL_MIN + RUN_MIN) * 60 * FS)
    t = np.arange(n) / FS / 60.0
    amb = np.cumsum(rng.normal(0, 0.008, n))
    amb = np.convolve(amb, np.ones(600) / 600, mode="same")
    amb -= amb[: int(CAL_MIN * 60 * FS)].mean()
    room = np.where(t > CAL_MIN + ROOM_STEP_AT, ROOM_STEP * (1 - np.exp(-(t - CAL_MIN - ROOM_STEP_AT) / 2.5)), 0.0)
    true_t = 27.0 + amb + room
    load = np.convolve(rng.normal(0, 0.15, n), np.ones(60) / 60, mode="same")
    drift = np.clip((t - CAL_MIN - DRIFT_START) * DRIFT_RATE, 0, None) if drift_on else 0.0
    out = {}
    for name, p in SENSORS.items():
        x = lag(true_t, p["tau"]) + p["offset"] + p["load"] * load + rng.normal(0, p["noise"], n)
        out[name] = x
    out["ntc"] = out["ntc"] + drift
    return t, out


def z_detector(t, s):
    """Plain Z-score on the NTC alone. Returns alarm time (min after calibration) or None."""
    nc = int(CAL_MIN * 60 * FS)
    ntc = s["ntc"]
    mu = ntc[:nc].mean()
    sd = max(ntc[:nc].std(), SIGMA_FLOOR_T)
    z = np.abs(ntc - mu) / sd
    for i in range(nc + Z_CONFIRM - 1, len(z)):
        if all(z[i - j] > Z_RED for j in range(Z_CONFIRM)):
            return t[i] - CAL_MIN
    return None


def residual_cusum_detector(t, s, return_trace=False):
    """SENTINEL N2: lag-matched NTC minus fused reference, 10 s means, gated two-sided CUSUM."""
    wm = 1 / SENSORS["mpu"]["noise"] ** 2
    wi = 1 / SENSORS["stm32"]["noise"] ** 2
    ref = (wm * (s["mpu"] - SENSORS["mpu"]["offset"]) + wi * (s["stm32"] - SENSORS["stm32"]["offset"])) / (wm + wi)
    r = lag(s["ntc"], LAG_MATCH_S) - ref
    D = int(DECIM_S * FS)
    m = len(r) // D
    rd = r[: m * D].reshape(m, D).mean(1)
    refd = ref[: m * D].reshape(m, D).mean(1)
    td = (np.arange(m) + 1) * DECIM_S / 60.0
    k6 = int(60 / DECIM_S)
    slope = np.zeros(m)
    slope[k6:] = np.abs(refd[k6:] - refd[:-k6])          # degC per minute
    mc = int(CAL_MIN * 60 / DECIM_S)
    mu = rd[:mc].mean()
    sd = max(rd[:mc].std(), SIGMA_FLOOR_T)
    sp = sn = 0.0
    trace = np.zeros(m)
    alarm = None
    for i in range(mc, m):
        if slope[i] <= SLOPE_GATE:
            x = (rd[i] - mu) / sd
            sp = max(0.0, sp + x - CUSUM_K)
            sn = max(0.0, sn - x - CUSUM_K)
        trace[i] = max(sp, sn)
        if alarm is None and trace[i] > CUSUM_H:
            alarm = td[i] - CAL_MIN
            if not return_trace:
                break
    return (alarm, td, trace) if return_trace else alarm
