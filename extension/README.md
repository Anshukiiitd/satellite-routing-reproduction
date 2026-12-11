# Extension: P1 / P2 / P3 comparison

Three variants (P1, P2, P3) of the drift-handling mechanism in `sim/drift_rl.py` are compared on Mauritius on-time delivery, retention loss between phases A1 and A2, delivered P95 latency, optimizer steps, sharing bytes and alarm counts.

## Outcome (held-out seeds 2-6)
P3 met the retention criterion and tied P1 on on-time delivery.

## Results table (analysis/results_table.md)
| Variant | Mauritius on-time (B) | from Malaga | from LA | Retention loss A1->A2 (pp) | Delivered P95 in B (ms) | Optimizer steps | Sharing bytes | Alarms A1/B/A2 |
|---|---|---|---|---|---|---|---|---|
| P1 | 97.5% | 100.0% | 94.7% | +0.00 | 105.7 | 3731599 | 46.9 MB | 6/22/8 |
| P2 | 97.5% | 100.0% | 94.6% | +0.00 | 105.9 | 3731653 | 46.9 MB | 6/23/9 |
| P3 | 97.5% | 100.0% | 94.7% | +0.00 | 105.9 | 3731584 | 46.9 MB | 6/22/9 |

Files: `sim/drift_rl.py` (kept in `sim/` to preserve the original layout), `launcher.py`, `run.slurm`, `analysis/`.
Requires the MA-DRL routing simulator (not included).


Plots: `analysis/fig_ontime_timeline.png` (held-out seeds 2-6, use this for results) and `analysis/pilot_seed_1.png` (pilot seed 1, diagnostic only).

## How drift is detected in P3 (Page-Hinkley)

Each satellite agent runs its own Page-Hinkley (PH) detector on its learning error. A rising TD error means the old policy no longer fits the traffic. The detector never sees the phase, the gateway switch or packet outcomes. Code: `PageHinkley` and `DriftController` in [sim/drift_rl.py](sim/drift_rl.py), hooked in before every `fit` call (`before_fit`).

![How P3 detects drift with Page-Hinkley](../docs/page_hinkley_detector.png)

1. **Signal.** At each training call, the batch-mean |TD error| (|target - predicted Q|) is computed and smoothed over the last `td_win` = 50 calls.
2. **Warm-up.** The first `ph_warm` = 200 smoothed values are averaged into a baseline, the normal error level. Nothing is checked yet.
3. **Normalise.** Each new value is divided by the baseline: `x_rel = x / baseline`. Normal behaviour gives `x_rel` close to 1.
4. **PH update.** `m = m + (x_rel - 1 - delta)`, `m_min = min(m_min, m)`. An alarm fires when `m - m_min > lambda`. With `delta` = 0.1 each normal step adds about -0.1, so no alarm; if the error doubles, each step adds about +0.9 and the alarm fires after about 4 calls.
5. **Reaction (P3 only).** For the next `t_boost` = 200 updates the anchor pull is switched off (beta = 0) and Adam's learning rate is multiplied by `lr_boost` = 3.
6. **Cooldown and reset.** The detector is ignored for `cooldown` = 200 calls, then PH is reset and a new baseline is learned.

P1 and P2 run the same detector but never act on it, so the alarm counts (A1/B/A2) in the table can be compared across variants. The detector is one-sided (it only detects an increase in error) and uses a fixed baseline from warm-up instead of the running mean of the textbook version.

| Setting | Default | Meaning |
|---|---|---|
| `EXT_TD_WIN` | 50 | smoothing window (training calls) |
| `EXT_PH_WARM` | 200 | calls used to learn the baseline |
| `EXT_PH_DELTA` | 0.1 | tolerance, relative to baseline |
| `EXT_PH_LAMBDA` | 3.0 | alarm threshold |
| `EXT_T_BOOST` | 200 | boosted updates after an alarm |
| `EXT_LR_BOOST` | 3.0 | learning-rate multiplier while boosted |
| `EXT_COOLDOWN` | 200 | calls ignored after the boost |

Built on top of the code of [Lozano-Cuadra et al., IEEE Trans. Commun. 2025](https://doi.org/10.1109/TCOMM.2025.3562522): [SatCom-TELMA/MA-DRL_Routing_Simulator](https://github.com/SatCom-TELMA/MA-DRL_Routing_Simulator). See the root README for the full citation.
