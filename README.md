# SENTINEL: Self-Diagnosing Embedded Edge Node

**Cross-sensor consistency checking and fleet fault disambiguation on an STM32F103 (Cortex-M3, 20 KB RAM)**

Team ICONIC · Chennai Institute of Technology · VConnecTech Engineering Marathon 2026 (Team ID M2026-051) · Track: Embedded Systems & Firmware

---

## The problem
Low-cost industrial edge nodes sit unattended for months or years. They rarely die loudly. They **degrade silently**: a sensor drifts, an I²C bus starts dropping transactions, the board runs hot. The node keeps sending plausible but wrong numbers, and nobody knows to distrust them.

## The idea: two questions before any alarm
1. **Is my sensor lying?** The node carries three temperature sensors based on different physics (NTC thermistor, STM32 silicon die sensor, MPU6050 MEMS die sensor) and two independent supply-rail measurements (INA219, Vrefint). If one disagrees with the others, it is drifting. A lag-matched residual with a gated CUSUM test catches it, and a 2-of-3 vote names it, with **no external reference**.
2. **Is it only me?** The node asks peers in its zone over LoRa. Only me: **device fault**. Everyone, on a physical signal: **environmental** (no false alarm). Everyone, on an internal signal: **fleet common-mode** (bad firmware, shared EMI), which is escalated, never suppressed. No replies: **fail-safe**, treat it as my own fault.

Around these: learned per-node baselines (N1), Holt trend early warning (N5), bounded ageing adaptation (N4), per-value quality flags and self-healing (N6), and on-device measurement of the diagnostic layer's own cost (N7).

## Project status (honest)
| Item | Status |
|---|---|
| System architecture, decision logic, data structures | Done |
| Simulation study (this repo, `simulation/`) | Done, reproducible |
| Firmware core logic in C (`firmware/`): baseline, CUSUM, 2-of-3 isolation, Holt, fleet verdict, wire formats, CRCs | Done: **25/25 host unit tests pass**, compiles to **620 bytes** of code for Cortex-M3 (`-Os`, excluding the soft-float library) |
| STM32 HAL drivers + FreeRTOS integration | Planned |
| 3-node hardware build + blind fault-injection rig | Planned |
| Measured hardware validation (360 injected + 100 consensus trials) | Planned |

Every result below is labelled **SIMULATED** or **CALCULATED**. None is a hardware measurement yet.

## Results

### 1. Drift detection vs a plain Z-score (SIMULATED, 40 runs per case)
| Case | Plain Z-score on the NTC | SENTINEL cross-sensor CUSUM |
|---|---|---|
| Healthy sensor, room warms 1.5 °C (false alarms) | **40 / 40** | **0 / 40** |
| NTC drifting +0.20 °C/min (detected) | 40 / 40 | 40 / 40 |
| Drift size when flagged | cannot be told apart from a room change | median **0.47 °C**, 90th percentile 0.50 °C |

![drift](results/fig_drift.png)

Model: first-order thermal lags NTC 30 s, MPU6050 90 s, STM32 120 s; noise 0.08 / 0.06 / 0.35 °C; CPU-load self-heating; slow ambient wander; real +1.5 °C room step at 14 min. Detector: 10 s means, lag-match 75 s, CUSUM k = 0.5, h = 8, σ floor 0.1 °C, paused while the common-mode slope exceeds 0.1 °C/min.

### 2. Early warning (SIMULATED, 30 seeds)
Holt level + trend (α 0.05, β 0.01, 2 Hz, 8 bytes per signal) on a slow board-heating ramp: PRECURSOR fires a **median 226 s** (range 198–236 s) before the reactive threshold confirms the fault, and its time-to-threshold estimate errs early.

![precursor](results/fig_precursor.png)

### 3. LoRa fleet channel (CALCULATED)
24-byte health digest at SF7 / 125 kHz / CR 4/5 = **61.7 ms** on air (Semtech AN1200.13). Pure-ALOHA delivery e^(−2G):

| Nodes on one channel | 16 | 32 | 64 | 100 | 1000 |
|---|---|---|---|---|---|
| Fixed 30 s broadcast | 93.6 % | 87.7 % | 76.9 % | 66.3 % | 1.6 % |
| Adaptive 120 s (SENTINEL) | 98.4 % | **96.8 %** | 93.6 % | 90.2 % | 35.8 % |

Hence zones of at most 32 nodes per channel with an adaptive 120 s digest interval.

![lora](results/fig_lora.png)

### 4. Resource budget (CALCULATED from the data structures)
| Resource | Budget |
|---|---|
| RAM, whole health layer incl. 1 KB task stack | ≈ 2,040 B (target < 2.5 KB of 20 KB) |
| Flash code | ≈ 12.8 KB estimated (core logic measured: 620 B) |
| CPU | target < 2 % (≈ 0.5 % estimated), measured live with the DWT cycle counter |
| Extra current | target < 1.5 mA, measured with INA219 (idle task in WFI) |

## Reproduce everything
```bash
# simulations (Python 3.9+)
cd simulation
pip install -r requirements.txt
python run_all.py          # prints all numbers above, writes results/*.csv and results/*.png

# firmware core unit tests (any C compiler)
cd ../firmware
make test                  # 25 tests
make arm                   # optional: size for Cortex-M3 (needs arm-none-eabi-gcc)
```

## Repository layout
```
simulation/   sentinel_sim/models.py   sensor + detector models
              drift_montecarlo.py      Z-score vs cross-sensor CUSUM, 40 + 40 runs
              precursor_holt.py        Holt early warning, 30 seeds
              lora_channel.py          airtime and ALOHA delivery
              make_figures.py, run_all.py
results/      CSV of every run + figures
firmware/     include/sentinel.h       structs (sizes checked by _Static_assert), API
              src/sentinel_core.c      Welford, Z, CUSUM, 2-of-3 isolation, Holt, verdict, CRCs
              test/test_core.c         25 host unit tests
hardware/     BOM.md                   node, injection rig, wiring
docs/         SENTINEL_Technical_Proposal.pdf
```

## References
1. E. S. Page, "Continuous inspection schemes," *Biometrika*, 1954.
2. C. C. Holt, "Forecasting seasonals and trends by exponentially weighted moving averages," 1957 (reprinted *Int. J. Forecasting*, 2004).
3. E. Y. Chow and A. S. Willsky, "Analytical redundancy and the design of robust failure detection systems," *IEEE Trans. Autom. Control*, 1984.
4. B. Krishnamachari and S. Iyengar, "Distributed Bayesian algorithms for fault-tolerant event region detection in wireless sensor networks," *IEEE Trans. Computers*, 2004.
5. B. P. Welford, "Note on a method for calculating corrected sums of squares and products," *Technometrics*, 1962.
6. Semtech, AN1200.13 *LoRa Modem Designer's Guide*.

## Team
Tillai Natarajan S (lead, architecture & firmware) · Sarumathi S (diagnostics algorithms) · Nuha M (fleet & response) · Srikanth R S (hardware & power)

*Icons build. Icons impact.*
