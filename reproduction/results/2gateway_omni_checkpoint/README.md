# 2-gateway OMNI checkpoint

`qNetwork_2GTs.h5` and `qTarget_2GTs.h5` trained by us with the authors' simulator (script outputPath `/content/...`, i.e. not under OMNI's home; the result was stored on OMNI) (Kepler, two gateways, offline, CPU, seed 1, created 2026-11-09). OMNI folder name: `saved_experiments/kepler_offline_reference_load_cpu_seed1_20261109_151124_304338/NNs/`.

Loaded by: Fig. 12 `fig12_baseline31`, the Fig. 9 runs, `oneweb18_check` and all five `paper_mauritius3` variants. The `nnpath` in their `simulation.py` points to the OMNI path above; copy these two files there (or edit the path) to re-run.

These differ from the authors' released `pre_trained_NNs/qNetwork_2GTs.h5` / `qTarget_2GTs.h5` (which the extension and `fig12_author2` use). The training script and notes are in [`../../checkpoint_training_sources/`](../../checkpoint_training_sources/).

MD5: `qNetwork_2GTs.h5` ABD9E14A..., `qTarget_2GTs.h5` E4B2A635...