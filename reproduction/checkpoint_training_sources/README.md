# Checkpoint training sources

How the two OMNI-stored checkpoints were produced. See [../CHECKPOINTS.md](../CHECKPOINTS.md) for which experiment uses which checkpoint.

| File | Description |
|---|---|
| `2gateway_experiment_script.py` | Saved script of the two-gateway model trained from scratch (output folder `kepler_offline_reference_load_cpu_seed1_20261109_151124_304338`). Its `outputPath` is `/content/satellite_reproduction/...`, so it was run outside OMNI's `~/Satellite_Routing_Project`; the result was then kept under OMNI `saved_experiments/`. |
| `2gateway_notes.txt` | Run settings: CPU, seed 1, Kepler, 2 active gateways out of 18 listed locations, fraction 1.0, 2 simulated seconds, no movement, FL off, legacy-Keras and plotting fixes, zero-rate candidate-link filter, authors' learning update retained (DDQN discrepancy unmodified). |
| `run_paper_8gateways.py` | Recovered driver for the eight-gateway run (OMNI job 10825). It copies `offline_8gateways_template.py` (not included), patches `outputPath`, adds a model snapshot every 0.5 simulated s, and launches the generated script. That generated script is in [`../results/8gateway_training_job10825/run/experiment_script.py`](../results/8gateway_training_job10825/run/experiment_script.py). |

Caveat: the driver was recovered after the fact. The exact Slurm command and configuration for the saved 8-gateway checkpoint were matched to the run by its metadata (job 10825, seed 1), not from a recorded command line.