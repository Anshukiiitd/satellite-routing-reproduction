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

Built on top of the code of [Lozano-Cuadra et al., IEEE Trans. Commun. 2025](https://doi.org/10.1109/TCOMM.2025.3562522): [SatCom-TELMA/MA-DRL_Routing_Simulator](https://github.com/SatCom-TELMA/MA-DRL_Routing_Simulator). See the root README for the full citation.
