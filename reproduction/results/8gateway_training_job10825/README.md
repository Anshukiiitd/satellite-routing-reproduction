# 8-gateway training run (OMNI Slurm job 10825)

Base-paper eight-gateway offline experiment on the Kepler constellation, trained from scratch with the authors' simulator: seed 1, traffic load 0.5, 4.0 simulated seconds, no movement, no federated sharing. Gateways: Malaga, Los Angeles, Mauritius, Vardo, Nuuk, Nemea, Azores, Bangalore. It produced the data behind Fig. 6 and 7a. The run finished (`run/status.txt`: COMPLETED, wall time about 21 h 43 min).

Note: `run/configuration_manifest.json` still says `PREPARED_NOT_RUN`. It was written before launch and never updated; `run.log` and `status.txt` show the run completed.

| Folder | Contents |
|---|---|
| `models/` | Final `qNetwork_8GTs.h5` and `qTarget_8GTs.h5`: the 8-gateway checkpoint loaded by `paper_cka8` and Fig. 7b |
| `snapshots/t_0.50 ... t_3.50` | Model snapshots every 0.5 simulated s (they do not preserve replay-buffer or SimPy state) |
| `run/` | `experiment_script.py` (the simulator copy that was run), `inputRL.csv`, `Gateways.csv`, manifest, execution metadata, `run.log`, `status.txt` |
| `csv/` | `pathLatencies_8_gateways.csv`, `Queues_8_Gateways.csv` |

Figures from this run are in [`../../figures/8gateway_training_run/`](../../figures/8gateway_training_run/). The Fig. 6 and Fig. 7a plots from the same run were already in `figures/` and are not duplicated.

## Not included (size)

`allLatencies_8_gateways.csv` (33 MB), `epsilons_8_gateways.csv` (55 MB), `loss_8_gateways.csv` (30 MB), `rewards_8_gateways.csv` (136 MB) and `Congestion_Test/blocks_8.npy` (131 MB) stay on OMNI / local disk.

Source: the local folder `RL_PROJECT/fig4,5`, which has the layout of the OMNI run `paper_8gateways/runs/offline_seed1_20261125_015808_693324` that the scripts reference. The two are assumed to be the same run; their checkpoint hashes were not compared.