# Satellite Routing: Reproduction and Extension

![license](https://img.shields.io/badge/license-MIT-blue) ![python](https://img.shields.io/badge/python-3-informational) ![cluster](https://img.shields.io/badge/run%20on-Slurm%20(OMNI)-lightgrey)

Reproduction of a multi-agent deep-reinforcement-learning (MA-DRL) routing approach for LEO satellite constellations, plus an extension that compares three drift-handling variants (P1/P2/P3).

## Contents

- [Repository structure](#repository-structure)
- [Reproduction](#reproduction)
- [Extension](#extension)
- [Running the code](#running-the-code)

## Repository structure

```text
.
|-- README.md
|-- LICENSE
|-- reproduction/            scripts, Slurm jobs and configs used to reproduce the paper's experiments
|   |-- *.py, *.slurm        top-level drivers (Fig. 4, 7b, 12; OneWeb checks; 8-gateway runs)
|   |-- experiments/<run>/   per-run scripts, run.slurm, inputRL.csv configs
|   `-- Satellite_Routing_Reproduction.ipynb   analysis notebook
`-- extension/               P1/P2/P3 comparison
    |-- sim/drift_rl.py
    |-- launcher.py, run.slurm
    `-- analysis/            results tables and plots
```

## Reproduction

Experiments covered: Fig. 4 (daily traffic / OneWeb constellation), Fig. 7b (frozen DRL vs Dijkstra), Fig. 9 (Dijkstra / Q-routing / MA-DRL), Fig. 12 (baseline and trace runs), and the 8-gateway, CKA and Mauritius studies. See [reproduction/README.md](reproduction/README.md) and the notebook for the comparison with the paper.

## Extension

The extension compares P1, P2 and P3 on held-out seeds 2-6. P3 met the retention criterion and tied P1 on on-time delivery. Details in [extension/README.md](extension/README.md).

![On-time timeline](extension/analysis/fig_ontime_timeline.png)

| Variant | Mauritius on-time (B) | from Malaga | from LA | Retention loss A1->A2 (pp) | Delivered P95 in B (ms) | Optimizer steps | Sharing bytes | Alarms A1/B/A2 |
|---|---|---|---|---|---|---|---|---|
| P1 | 97.5% | 100.0% | 94.7% | +0.00 | 105.7 | 3731599 | 46.9 MB | 6/22/8 |
| P2 | 97.5% | 100.0% | 94.6% | +0.00 | 105.9 | 3731653 | 46.9 MB | 6/23/9 |
| P3 | 97.5% | 100.0% | 94.7% | +0.00 | 105.9 | 3731584 | 46.9 MB | 6/22/9 |


## Running the code

The scripts need the MA-DRL Routing Simulator (not included in this repo) and were run on a Slurm cluster. Each `experiments/<run>/run.slurm` shows the exact launch command; adjust the Python path and simulator path at the top of the scripts, then `sbatch run.slurm`.

## License

MIT, see [LICENSE](LICENSE).
