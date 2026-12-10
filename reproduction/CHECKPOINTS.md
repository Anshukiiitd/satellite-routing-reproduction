# Checkpoint provenance

Which neural-network checkpoint each experiment loads, and whether it can be fetched. Derived from the `nnpath` / `nnpathTarget` lines in each run's `simulation.py` or `evaluation_script.py`.

## A. Released by the authors (included in this repo)

Copied unmodified into [`pre_trained_NNs/`](../pre_trained_NNs/). Upstream source: [`pre_trained_NNs/` @ ``](https://github.com/SatCom-TELMA/MA-DRL_Routing_Simulator/tree/c0976e9005e3acd0455831c4a493d7a3b8b5db3e/pre_trained_NNs). That commit is the latest one touching the folder, so the files are identical on `main` today.

| Checkpoint | Used by |
|---|---|
| `qNetwork_2GTs.h5`, `qTarget_2GTs.h5` | Extension P1/P2/P3 (`extension/`); Fig. 12 runs `fig12_author2` and `fig12_trace2` |

## B. Trained by us on OMNI (not released, not in this repo)

| Checkpoint (OMNI path, relative to `~/Satellite_Routing_Project`) | Used by |
|---|---|
| `saved_experiments/kepler_offline_reference_load_cpu_seed1_20261109_151124_304338/NNs/qNetwork_2GTs.h5` and `qTarget_2GTs.h5` (two gateways, CPU, seed 1, created 2026-11-09 15:11) | Fig. 12 `fig12_baseline31` (OMNI job 11497, array task 0); Fig. 9 runs (`fig9_independent_*`, `fig9_q_control_11361`, `fig9_q_explore_seed1`); `oneweb18_check`; all five `paper_mauritius3` variants |
| `paper_8gateways/runs/offline_seed1_20261125_015808_693324/NNs/qNetwork_8GTs.h5` and `qTarget_8GTs.h5` (eight gateways, offline, seed 1, created 2026-11-25 01:58) | `paper_cka8`; Fig. 7b (`fig7b_f01`) |

The 8-gateway model is included in [`results/8gateway_training_job10825/models/`](results/8gateway_training_job10825/models/) (job 10825, with run files and snapshots). It was produced by `paper_8gateways.slurm` (it calls `run_paper_8gateways.py`). The driver that produced the 2-gateway `kepler_offline_reference` model is not included in this repo, and neither driver script is included here. The exact `.h5` files are not in this repo, so the experiments in table B cannot be re-run bit-for-bit from this repo alone. Re-training with the authors' simulator and the settings above gives a model with the same recipe, not the same weights.

## C. Other released models referenced but not used for reported results

`qNetwork_3GTs.h5`, `qNetwork_8GTs_6secs_nocon.h5`, the `lastHop` variants and `qTablesExport_*` appear only as alternative or commented-out paths.