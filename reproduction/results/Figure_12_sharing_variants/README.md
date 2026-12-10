# Figure 12 results: sharing variants (3 gateways)

Outputs of the five runs launched by [`../../experiments/paper_mauritius3/run.slurm`](../../experiments/paper_mauritius3/run.slurm) (OMNI Slurm array jobs 11399, 11403 and 11411). The code and configs for these runs are already in `experiments/paper_mauritius3/`; only the outputs are stored here.

| Folder | Variant |
|---|---|
| `nothing/` | no sharing |
| `modelAnticipation/` | model anticipation |
| `plane/` | plane aggregation |
| `full/` | full aggregation |
| `combination/` | combination |

Each folder has `allLatencies_3_gateways.csv` (per-packet latencies), `mean_cka_values.csv` (CKA similarity summary) and `run.log`. `traffic_manifest_shared.csv` is the packet manifest used by `nothing`, `modelAnticipation`, `plane` and `full` (byte-identical across them, so stored once); `combination/traffic_manifest.csv` differs and is kept separately.

Not included: empty Slurm `.out` files, `logfile.log` and the staging files (`stage.py` and `run.slurm` are already under `experiments/paper_mauritius3/`).