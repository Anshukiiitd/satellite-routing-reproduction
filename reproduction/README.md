# Reproduction

Scripts, Slurm jobs and configs used to reproduce the paper's experiments on the OMNI cluster, the figures they produced, and the analysis notebook (`Satellite_Routing_Reproduction.ipynb`).

The simulator itself (MA-DRL Routing Simulator) and bulk simulation outputs are not included.

## Figures

| Figure | File | Status |
|---|---|---|
| 4 | [Independent_Figure4.pdf](figures/Figure_04/Independent_Figure4.pdf) | Independent comparison; the OneWeb layout/schedule caveat applies |
| 5 | [combined_path_latency_throughput.png](figures/Figure_05/combined_path_latency_throughput.png), [Throughput_CDF_All_Paths.png](figures/Figure_05/Throughput_CDF_All_Paths.png) | Kepler throughput outputs |
| 6, 7a | [figures/Figure_06_training](figures/Figure_06_training), [figures/Figure_07a_latency](figures/Figure_07a_latency) | Training-export plots grouped by metric; not certified as exact paper-panel matches |
| 7b | [Figure7b.png](figures/Figure_07b/Figure7b.png) | Follow-up control plot |
| 8 | [fig8_pair_10923.pdf](figures/Figure_08/fig8_pair_10923.pdf) | Exported comparison PDF |
| 9 | [Figure09_latency_CDF_from_OMNI.png](figures/Figure_09/Figure09_latency_CDF_from_OMNI.png) | New empirical CDF from the three delivered-packet CSVs of OMNI job 11361; a supporting comparison, not an exact copy of the published panel |
| 10, 11 | [Figures10_11.pdf](figures/Figures_10_and_11/Figures10_11.pdf) | Both figures in one PDF |
| 12 | [figures/Figure_12_partial](figures/Figure_12_partial) | Partial reproduction: latency plots from runs `fig12_author2` and `fig12_baseline31`; no finalized standalone comparison. The `fig12_trace2` run produced output identical to `fig12_author2` |

![Figure 9 latency CDF](figures/Figure_09/Figure09_latency_CDF_from_OMNI.png)

![Figure 7b control](figures/Figure_07b/Figure7b.png)

Raw outputs of the five 3-gateway sharing-variant runs (nothing, modelAnticipation, plane, full, combination) are in [results/Figure_12_sharing_variants](results/Figure_12_sharing_variants).

The 8-gateway training run (job 10825) behind Fig. 6/7a, with its final model, snapshots, run files and extra figures, is in [results/8gateway_training_job10825](results/8gateway_training_job10825) and [figures/8gateway_training_run](figures/8gateway_training_run).

## Code layout

Each run lives in `experiments/<run>/` with its scripts, `run.slurm` and per-variant `inputRL.csv` configs.

| Run | Purpose |
|---|---|
| `figure4_day`, `figure4_code18`, `oneweb18_check` | Fig. 4 and the OneWeb 18-plane check |
| `fig7b_f01` | Fig. 7b: frozen DRL vs Dijkstra |
| `fig9_*` | Fig. 9: Dijkstra / Q-routing / MA-DRL |
| `fig12_*` | Fig. 12 baseline and trace runs |
| `paper_cka8`, `paper_mauritius3` | CKA and Mauritius studies |

Top-level `paper_8gateways.slurm` and `paper_8gt_eval.slurm` launch the 8-gateway runs. Update the account, partition and paths for your cluster before `sbatch`.

Reproduces experiments of [Lozano-Cuadra et al., IEEE Trans. Commun. 2025](https://doi.org/10.1109/TCOMM.2025.3562522), run with the authors' simulator [SatCom-TELMA/MA-DRL_Routing_Simulator](https://github.com/SatCom-TELMA/MA-DRL_Routing_Simulator).

## Q-network weights and training logs

`training_exports/checkpoint_weights.csv` exports every weight and bias from the final
online and target network checkpoints for the two-gateway and
eight-gateway models trained on OMNI.

`training_exports/training_log_index.csv` maps the exported training logs to their
original run folders. The logs contain available measurements such as
loss, rewards, exploration, and training activity. The extension's
learning-event logs also show when its learning-rate boost activated.

The weight CSV contains final checkpoint values. It does not record
how each weight changed after every optimizer step. The original
`.h5` files are the checkpoints used to load the models.

The full raw logs (`qnetwork_csv_export.zip`, about 95 MB) are too large for this
repository and are kept as a separate download; ask the authors of this repo for a copy.
