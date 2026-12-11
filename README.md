<p align="center">
  <img src="docs/hero.svg" alt="P3: self-triggered adaptive anchoring - each satellite detects drift locally and boosts learning only when needed" width="100%">
</p>

# Satellite Routing: Reproduction + Self-Triggered Drift Adaptation

![license](https://img.shields.io/badge/license-MIT-blue) ![python](https://img.shields.io/badge/python-3.9--3.11-informational) ![tensorflow](https://img.shields.io/badge/tensorflow-2.13-orange) ![cluster](https://img.shields.io/badge/run%20on-Slurm%20(OMNI)-lightgrey)

This repo has two parts:

1. **Reproduction** of the decentralized multi-agent deep-RL (MA-DRL) routing approach for LEO satellite constellations from [*Continual Deep Reinforcement Learning for Decentralized Satellite Routing*](https://doi.org/10.1109/TCOMM.2025.3562522) (Lozano-Cuadra, Soret, Leyva-Mayorga, Popovski; IEEE Trans. Commun., 2025), using the authors' open-source simulator, [SatCom-TELMA/MA-DRL_Routing_Simulator](https://github.com/SatCom-TELMA/MA-DRL_Routing_Simulator).
2. **Extension (the new part): P3, a self-triggered adaptive anchor.** When traffic changes, each satellite notices on its own that its Q-network predictions have drifted, relaxes its anchor to the old policy, and boosts its learning rate for a short burst. Nothing tells it a change happened.

## The main idea

In decentralized routing, a new gateway shows up and satellites must learn the new routes quickly without forgetting the old ones. P1-P3 differ only in the learning rule; the simulator, state, actions, reward, replay buffer, optimizer and sharing schedule are identical.

| Variant | Learning rule |
|---|---|
| **P1** | Ordinary local update plus the paper's `combination` sharing (baseline) |
| **P2** | P1 plus a fixed anchor: `theta <- (1-beta)*theta + beta*theta0` after every update, where `theta0` is the loaded checkpoint |
| **P3** | P2, but a **local Page-Hinkley detector** on the windowed mean \|TD-error\| sets `beta = 0` and multiplies Adam's learning rate for `t_boost` updates when it fires, then restores both |

The detector never sees the phase, the gateway switch or packet outcomes. In the experiment it still reacts to the change: alarms go from about 6 (A1) to about 22 (B) and back to about 8 (A2). How the detector works, step by step, is in [extension/README.md](extension/README.md#how-drift-is-detected-in-p3-page-hinkley).

![How P3 detects drift with Page-Hinkley](docs/page_hinkley_detector.png)

### Scenario

**A1** Malaga <-> Los Angeles, then **B** adds Mauritius traffic, then **A2** removes Mauritius. The start point is the released two-gateway checkpoint. Gateways (red x) on the 7x20 constellation:

![Constellation with gateways](docs/constellation.png)

## Results (seeds 2-6, paired traffic)

| Variant | Mauritius on-time (B) | from Malaga | from LA | Retention loss A1->A2 (pp) | Delivered P95 in B (ms) | Optimizer steps | Sharing bytes | Alarms A1/B/A2 |
|---|---|---|---|---|---|---|---|---|
| P1 | 97.5% | 100.0% | 94.7% | +0.00 | 105.7 | 3731599 | 46.9 MB | 6/22/8 |
| P2 | 97.5% | 100.0% | 94.6% | +0.00 | 105.9 | 3731653 | 46.9 MB | 6/23/9 |
| P3 | 97.5% | 100.0% | 94.7% | +0.00 | 105.9 | 3731584 | 46.9 MB | 6/22/9 |

**Outcome:** P3 meets the pre-declared retention criterion (no more than 2 pp worse than P1 on the original pair) and ties P1 on on-time delivery to Mauritius. In these runs the benefit of P3 is a label-free drift signal that costs nothing in retention; it does not beat P1 on on-time delivery. Measures were declared before running and not tuned in favour of P3.

![On-time timeline (held-out seeds 2-6)](extension/analysis/fig_ontime_timeline.png)

## Repository structure

```text
.
|-- README.md, LICENSE, .gitignore
|-- docs/                    hero figure and constellation map used in this README
|-- pre_trained_NNs/         authors' released checkpoints (unmodified)
|-- data/                    authors' input CSVs (Gateways, input, inputRL) and links to their result CSVs
|-- reproduction/            scripts, Slurm jobs and configs used to reproduce the paper's experiments
|   |-- figures/             Figures 4-12 (Fig. 12 partial)
|   |-- experiments/<run>/   per-run scripts, run.slurm, inputRL.csv configs
|   |-- paper_8gateways.slurm, paper_8gt_eval.slurm
|   `-- Satellite_Routing_Reproduction.ipynb
`-- extension/
    |-- sim/drift_rl.py      the whole extension in one file (P1/P2/P3, detector, analysis)
    |-- launcher.py, run.slurm
    `-- analysis/            results tables and plots
```

## Code and pre-trained models used

| What | Where |
|---|---|
| Reproduction and extension code (this repo) | https://github.com/Anshukiiitd/satellite-routing-reproduction |
| Simulator and released pre-trained models (authors) | https://github.com/SatCom-TELMA/MA-DRL_Routing_Simulator |
| Pre-trained networks folder (pinned to commit `c0976e9`) | [`pre_trained_NNs/`](https://github.com/SatCom-TELMA/MA-DRL_Routing_Simulator/tree/c0976e9005e3acd0455831c4a493d7a3b8b5db3e/pre_trained_NNs) |

The authors' released models are included unmodified in [`pre_trained_NNs/`](pre_trained_NNs/) (copied from upstream commit `c0976e9`, the last commit that touched that folder): `qNetwork_2GTs.h5` / `qTarget_2GTs.h5`, the 3-gateway, 8-gateway (`8GTs_6secs_nocon`) and `lastHop` models, and the `qTablesExport_*` folders. They are the authors' work; the upstream repo has no license file, so check their terms before reuse.

| Used by | Checkpoint | Retrievable |
|---|---|---|
| Extension P1/P2/P3; Fig. 12 `fig12_author2` | released `qNetwork_2GTs.h5` / `qTarget_2GTs.h5` | Yes, from the authors' repo |
| Fig. 12 `fig12_baseline31`, Fig. 9, `oneweb18_check`, `paper_mauritius3` | 2-gateway model trained on OMNI | Yes, in [reproduction/results/2gateway_omni_checkpoint](reproduction/results/2gateway_omni_checkpoint) |
| Fig. 7b, `paper_cka8` | 8-gateway model we trained on OMNI (`paper_8gateways.slurm`) | Yes, in [reproduction/results/8gateway_training_job10825/models](reproduction/results/8gateway_training_job10825/models) |

Both OMNI-trained checkpoints are archived in this repo; their training sources are in [reproduction/checkpoint_training_sources](reproduction/checkpoint_training_sources) (see [reproduction/CHECKPOINTS.md](reproduction/CHECKPOINTS.md)). [reproduction/CHECKPOINTS.md](reproduction/CHECKPOINTS.md) lists their OMNI paths, seeds and creation times.
Copy `pre_trained_NNs/` from this repo into the simulator folder (next to `SimulationRL.py`) and pass that folder with `--sim <SIM>`.

## Training step in the code

How the Q-network weights and biases are learned: each satellite stores (state, action, reward, next state) in a replay buffer, samples a mini-batch, forms the target `r + gamma * max Q_target(next state)`, and takes one Adam step on the MSE between that target and the Q-value of the action actually taken (a one-hot mask zeroes the other three outputs). The target network is a hard copy of the Q-network, refreshed every `updateF = 1000` routing decisions.

![How the weights and biases are learned](docs/training_step.png)

The reward `r` in the target is built from three terms (queue penalty, progress toward the destination, and arrival/loop/unavailable-link events), with the constants taken from the released code:

![How the reward is framed](docs/reward_function.png)

These steps are in the authors' simulator. Every run folder under `reproduction/experiments/` holds a copy of it as `simulation.py`; the line numbers below are for [paper_mauritius3/nothing/simulation.py](reproduction/experiments/paper_mauritius3/nothing/simulation.py) and differ by about 10 from the authors' upstream file.

| Step | Where |
|---|---|
| Network 28-32-32-4, ReLU hidden layers, `random_uniform` init, MSE loss, Adam | lines 4335-4340 (`createModel`) |
| Store (state, action, reward, next state) in the replay buffer | line 4270 (call), line 4397 (`store`) |
| Target `r + gamma * max Q_target(next state)` | lines 4355-4358 |
| Masked MSE, backpropagation and Adam update, one epoch per call | line 4380 (`qNetwork.fit(states, acts * expectedRewards[:, None], ...)`) |
| Target network copied every `updateF = 1000` decisions | lines 210-211 (settings), 4283 and 4305 (`alignQTarget`) |
| Congestion score used in the state | line 5414 (`getDeepSatScore`) |

The extension hooks into the same `fit` call: [extension/sim/drift_rl.py](extension/sim/drift_rl.py) replaces it with an equivalent single Adam step that also feeds the drift detector.

## Running the code

The authors' MA-DRL simulator ([SatCom-TELMA/MA-DRL_Routing_Simulator](https://github.com/SatCom-TELMA/MA-DRL_Routing_Simulator)) is not included; clone it separately. Install its requirements (Python 3.9-3.11, tensorflow 2.13, keras 2.13.1, numpy, pandas, matplotlib, simpy 4.0.1; CPU is enough), then:

```powershell
python extension/sim/drift_rl.py selftest
python extension/sim/drift_rl.py run --sim <SIM> --seeds 2 3 4 5 6
python extension/sim/drift_rl.py analyze <SIM>/Results --out analysis
```

Reproduction runs were launched with Slurm; see `reproduction/experiments/<run>/run.slurm`. Update the account, partition and paths for your cluster.

## Credits and citation

The simulator, state/action/reward design, pre-trained checkpoints and the paper's results are the work of the original authors. This repository only reproduces their experiments (`reproduction/`) and adds the P1/P2/P3 learning-rule extension on top of their code (`extension/`). Please cite the paper and the original repository if you use this work:

- Paper: F. Lozano-Cuadra, B. Soret, I. Leyva-Mayorga and P. Popovski, "Continual Deep Reinforcement Learning for Decentralized Satellite Routing," *IEEE Transactions on Communications*, vol. 73, no. 10, 2025, doi: [10.1109/TCOMM.2025.3562522](https://doi.org/10.1109/TCOMM.2025.3562522).
- Code: [github.com/SatCom-TELMA/MA-DRL_Routing_Simulator](https://github.com/SatCom-TELMA/MA-DRL_Routing_Simulator)

```bibtex
@article{lozanocuadra2025continual,
  author  = {Lozano-Cuadra, Federico and Soret, Beatriz and Leyva-Mayorga, Israel and Popovski, Petar},
  title   = {Continual Deep Reinforcement Learning for Decentralized Satellite Routing},
  journal = {IEEE Transactions on Communications},
  volume  = {73},
  number  = {10},
  year    = {2025},
  doi     = {10.1109/TCOMM.2025.3562522}
}
```

## License

MIT, see [LICENSE](LICENSE).
