#!/usr/bin/env python3
"""
drift_rl.py -- ONE FILE: learning-rule extension for decentralized satellite routing
(extends the MA-DRL_Routing_Simulator of Lozano-Cuadra, Soret, Leyva-Mayorga, Popovski)

Question: "Did detecting prediction error locally help satellites learn the new routes, and what did that cost on the old routes?"

Variants (same simulator, state, actions, reward, replay buffer, Adam, target handling, and the SAME paper sharing schedule in all three)
  P1 (V1)  alignment baseline   ordinary local update + the paper's 'combination' sharing every constellation step
  P2 (V2)  fixed anchor         P1, then theta <- (1-beta)*theta + beta*theta0 after every local update (theta0 = loaded checkpoint, copied before training)
  P3 (V3)  adaptive anchor      P2, but when a local Page-Hinkley detector on the windowed mean |TD-error| fires, beta = 0 and Adam's learning
                                rate x lr_boost for t_boost updates, then both restored. The detector never sees the phase, the gateway switch or packet outcomes.
  (the detector also runs passively in P1/P2 so false-alarm rates can be compared; only P3 acts on it)

Experiment: A1 (Malaga <-> Los Angeles) -> B (+ Mauritius traffic) -> A2 (Mauritius removed). Starting condition: the released
two-gateway checkpoint pre_trained_NNs/qNetwork_2GTs.h5. Traffic is generated from a dedicated random stream per gateway pair, so the
packet manifest is identical in every variant of a seed.

Pre-declared measures (do not tune to favour V3)
  adaptation  % of ALL blocks generated for Mauritius during B that arrive within D = 500 ms of becoming full (late and undelivered = misses);
              reported separately for Malaga->Mauritius and Los Angeles->Mauritius
  retention   on-time delivery on the original pair, A2 minus A1, compared with V1; criterion: V3 no more than 2 pp worse than V1
  mechanism   alarms before/after each transition, fraction of trained agents detector-ready before B, optimizer steps, sharing bytes
  secondary   delivered-packet P95, routing loops (blocks that revisited a satellite)
  Run length = A1 + B + A2 + drain (drain = D), so blocks generated at the end of A2 still get their full deadline.

Commands (run from anywhere; --sim is the simulator folder holding SimulationRL.py and pre_trained_NNs/)
  python drift_rl.py selftest [--patched SimulationRL_ext.py]   unit checks, no simulator needed
  python drift_rl.py equiv   --sim <SIM>                        real-simulator checks: V2(beta=0)==V1, V3(no alarms)==V2, same manifest
  python drift_rl.py run     --sim <SIM> --pilot                development seed 1 (V1, V2, V3) -> <SIM>/Results_pilot, analysis_Results_pilot
  python drift_rl.py run     --sim <SIM> --seeds 2 3 4 5 6      held-out paired seeds -> <SIM>/Results, analysis_Results
  python drift_rl.py analyze <SIM>/Results --out analysis       re-analyse (e.g. --deadline 0.3)
Per run it writes run_config.json, traffic_manifest.csv, packet_outcomes.csv, learning_events.csv, sharing_events.csv, ext_flags.csv, ext_train_calls.csv.
Environment: Python 3.9-3.11, tensorflow 2.13, keras 2.13.1, numpy, pandas, matplotlib, simpy 4.0.1 (the simulator's requirements). CPU only.
All parameters are environment variables, see class Config.
"""
import os
import sys
import csv
import json
import glob
import random
import shutil
import argparse
import subprocess
import time
import zlib
import hashlib
from collections import deque

import numpy as np

VARIANTS = ("P1", "P2", "P3")


def _f(name, default):
    return float(os.environ.get(name, default))


def _i(name, default):
    return int(float(os.environ.get(name, default)))


class Config:
    def __init__(self):
        self.variant = os.environ.get("EXT_VARIANT", "P1").upper()
        if self.variant not in VARIANTS:
            raise ValueError("EXT_VARIANT must be one of %s" % (VARIANTS,))
        self.seed = _i("EXT_SEED", 1)                      # learning randomness
        self.traffic_seed = _i("EXT_TRAFFIC_SEED", self.seed)   # traffic randomness (separate stream per gateway pair)
        self.log_every = _i("EXT_LOG_EVERY", 20)            # learning_events.csv: every n-th update per agent, plus every alarm
        self.ckpt = os.environ.get("EXT_CKPT", "./pre_trained_NNs/qNetwork_2GTs.h5")
        # scenario
        self.n_gateways = _i("EXT_NGT", 3)
        self.t_a1 = _f("EXT_T_A1", 1.5)
        self.t_b = _f("EXT_T_B", 1.5)
        self.t_a2 = _f("EXT_T_A2", 1.5)
        self.deadline = _f("EXT_DEADLINE", 0.500)          # on-time deadline D (s) measured from the moment the block is full; declared test threshold
        self.drain = _f("EXT_DRAIN", self.deadline)        # extra simulated time so late blocks can still arrive
        self.b_gateway = os.environ.get("EXT_B_GATEWAY", "mauritius").lower()
        self.movement_time = _f("EXT_MOVE", 0.2)           # constellation step = model-sharing period (all variants)
        # anchor (P2, P3)
        self.beta = _f("EXT_BETA", 0.01)
        # drift detector and reaction (P3)
        self.td_win = _i("EXT_TD_WIN", 50)
        self.ph_warm = _i("EXT_PH_WARM", 200)
        self.ph_delta = _f("EXT_PH_DELTA", 0.1)
        self.ph_lambda = _f("EXT_PH_LAMBDA", 3.0)
        self.t_boost = _i("EXT_T_BOOST", 200)
        self.cooldown = _i("EXT_COOLDOWN", 200)
        self.lr_boost = _f("EXT_LR_BOOST", 3.0)
        # simulator-side
        self.fast = os.environ.get("EXT_FAST", "on") == "on"         # skip the simulator's heavy end-of-run plots
        self.model_bytes = _i("EXT_MODEL_BYTES", 2116 * 4)           # 8,464 B (float32)
        self.out = os.environ.get("EXT_OUT", "")

    @property
    def use_anchor(self):
        return self.variant in ("P2", "P3")

    @property
    def use_drift(self):
        return self.variant == "P3"

    @property
    def total_time(self):
        return self.t_a1 + self.t_b + self.t_a2 + self.drain

    @property
    def tag(self):
        return "%s_s%d" % (self.variant, self.seed)

    def as_dict(self):
        return dict(self.__dict__)


CFG = Config()


def reload_config():
    global CFG
    CFG = Config()
    return CFG


def seed_all(seed=None):
    seed = CFG.seed if seed is None else seed
    random.seed(seed)
    np.random.seed(seed)
    try:
        import tensorflow as tf
        tf.random.set_seed(seed)
    except Exception:
        pass
    return seed


# ---------------------------------------------------------------------------------------- regimes
def regime_at(t, cfg=None):
    cfg = cfg or CFG
    if t < cfg.t_a1:
        return "A1"
    if t < cfg.t_a1 + cfg.t_b:
        return "B"
    return "A2"


def gateway_pair_active(src_name, dst_name, t, cfg=None):
    """Mauritius (the B gateway) only sends and receives in regime B."""
    cfg = cfg or CFG
    on = regime_at(t, cfg) == "B"
    for n in (src_name, dst_name):
        if cfg.b_gateway in str(n).lower() and not on:
            return False
    return True


# ---------------------------------------------------------------------------------------- detector
class PageHinkley:
    """Increase detector on a signal already divided by its baseline."""

    def __init__(self, delta=0.1, lam=3.0):
        self.delta, self.lam = delta, lam
        self.reset()

    def reset(self):
        self.m = 0.0
        self.m_min = 0.0

    def update(self, x_rel):
        self.m += (x_rel - 1.0 - self.delta)
        self.m_min = min(self.m_min, self.m)
        if self.m - self.m_min > self.lam:
            self.reset()
            return True
        return False


class DriftController:
    """Per agent, time unit = train calls: warm-up baseline -> watch -> boost -> cooldown -> re-baseline."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.win = deque(maxlen=cfg.td_win)
        self.base_vals = []
        self.baseline = None
        self.ph = PageHinkley(cfg.ph_delta, cfg.ph_lambda)
        self.boost_left = 0
        self.cool_left = 0
        self.n_flags = 0
        self.ready_time = None

    def observe(self, td):
        cfg = self.cfg
        self.win.append(td)
        x = float(np.mean(self.win))
        if self.boost_left > 0:
            self.boost_left -= 1
            if self.boost_left == 0:
                self.cool_left = cfg.cooldown
                self.base_vals, self.baseline = [], None
                self.ph.reset()
            return None
        if self.cool_left > 0:
            self.cool_left -= 1
            return None
        if self.baseline is None:
            self.base_vals.append(x)
            if len(self.base_vals) >= cfg.ph_warm:
                self.baseline = max(float(np.mean(self.base_vals)), 1e-8)
                self.ph.reset()
            return None
        if self.ph.update(x / self.baseline):
            self.boost_left = cfg.t_boost
            self.n_flags += 1
            return "flag"
        return None

    @property
    def released(self):
        return self.boost_left > 0


# ---------------------------------------------------------------------------------------- agent hooks
FLAGS = []        # [sat_id, sim_time]
FL_LOG = []       # [sim_time, mode, transfers, bytes]
CUR_T = [0.0]


def _get_lr(model):
    try:
        return float(model.optimizer.learning_rate.numpy())
    except Exception:
        try:
            return float(model.optimizer.learning_rate)
        except Exception:
            return 1e-3


def _set_lr(model, value):
    try:
        model.optimizer.learning_rate.assign(value)
    except Exception:
        try:
            model.optimizer.learning_rate = value
        except Exception:
            pass


def _opt_steps(model, fallback=0):
    try:
        return int(model.optimizer.iterations.numpy())
    except Exception:
        return fallback


def _wsha(weights):
    h = hashlib.sha1()
    for w in weights:
        h.update(np.ascontiguousarray(w, dtype=np.float32).tobytes())
    return h.hexdigest()


INIT_HASHES = set()
GEN = []          # every block that became full (offered traffic), registered by the fillBlock hook
LEARN = []        # learning_events rows
_SEQ = {}
_TRNG = {}


def traffic_exp(src_name, dst_name, scale):
    """Exponential fill time from a dedicated random stream per (source, destination) pair: the offered traffic
    is identical in every variant of a seed, whatever the learning code does with the global generators."""
    key = (str(src_name), str(dst_name))
    if key not in _TRNG:
        s = (CFG.traffic_seed * 1000003 + zlib.crc32(("%s>%s" % key).encode())) % (2 ** 32 - 1)
        _TRNG[key] = np.random.RandomState(s)
    return float(_TRNG[key].exponential(scale))


def register_block(block, src_name, dst_name, now):
    key = (str(src_name), str(dst_name))
    seq = _SEQ.get(key, 0)
    _SEQ[key] = seq + 1
    block._ext_key = "%s>%s#%d" % (key[0], key[1], seq)
    block._ext_t = float(now)
    block._ext_phase = regime_at(now)
    GEN.append(block)


def ensure_agent(agent, cfg=None):
    """Attach the anchor (= pretrained weights, copied before any training) and the drift controller on first use."""
    cfg = cfg or CFG
    if getattr(agent, "_ext_ready", False):
        return
    agent._ext_ready = True
    agent._ext_anchor = [np.array(w, copy=True) for w in agent.qNetwork.get_weights()]
    INIT_HASHES.add(_wsha(agent._ext_anchor))
    agent._ext_ctl = DriftController(cfg)
    agent._ext_lr0 = _get_lr(agent.qNetwork)
    agent._ext_lr_state = "base"
    agent._ext_calls = 0
    agent._ext_last = (0.0, False)


class _Hist:
    def __init__(self, loss):
        self.history = {"loss": [float(loss)]}


def fit_step(model, x, y, batch_size):
    """One Adam step on exactly one batch: same update as model.fit(x, y, batch_size=len(x), epochs=1), ~5x faster."""
    if len(x) == batch_size:
        out = model.train_on_batch(x, y)
        return _Hist(out[0] if isinstance(out, (list, tuple)) else out)
    return model.fit(x, y, batch_size=batch_size, epochs=1, verbose=0)


def before_fit(agent, states, actions, expected, sat_id, now, cfg=None):
    """Batch-mean |TD-error| -> detector (all variants, so false alarms can be compared; only P3 acts on it)."""
    cfg = cfg or CFG
    ensure_agent(agent, cfg)
    q = agent.qNetwork(states)
    q = q.numpy() if hasattr(q, "numpy") else np.asarray(q)
    td = float(np.mean(np.abs(np.asarray(expected) - q[np.arange(len(actions)), np.asarray(actions, dtype=int)])))
    ctl = agent._ext_ctl
    flag = ctl.observe(td) == "flag"
    if flag:
        FLAGS.append([sat_id, float(now)])
    if ctl.baseline is not None and ctl.ready_time is None:
        ctl.ready_time = float(now)
    if cfg.use_drift:
        want = "boost" if ctl.released else "base"
        if want != agent._ext_lr_state or agent.qNetwork.optimizer is not getattr(agent, "_ext_optimizer", None):
            _set_lr(agent.qNetwork, agent._ext_lr0 * (cfg.lr_boost if want == "boost" else 1.0))
            agent._ext_lr_state = want
            agent._ext_optimizer = agent.qNetwork.optimizer
        target_lr = agent._ext_lr0 * (cfg.lr_boost if want == "boost" else 1.0)
        if not np.isclose(_get_lr(agent.qNetwork), target_lr, rtol=1e-5, atol=0):
            raise RuntimeError("Optimizer learning-rate change did not take effect")
    agent._ext_last = (td, flag)
    return td


def beta_now(agent, cfg=None):
    cfg = cfg or CFG
    if not cfg.use_anchor:
        return 0.0
    if cfg.use_drift and agent._ext_ctl.released:
        return 0.0
    return cfg.beta


def pull_back(weights, anchor, beta):
    if beta <= 0.0:
        return weights
    return [w - beta * (w - a) for w, a in zip(weights, anchor)]


def after_fit(agent, sat_id=None, now=0.0, cfg=None):
    cfg = cfg or CFG
    agent._ext_calls += 1
    b = beta_now(agent, cfg)
    if b > 0.0:
        agent.qNetwork.set_weights(pull_back(agent.qNetwork.get_weights(), agent._ext_anchor, b))
    td, flag = agent._ext_last
    if flag or agent._ext_calls % cfg.log_every == 0:
        ctl = agent._ext_ctl
        LEARN.append([sat_id, round(float(now), 6), agent._ext_calls, _opt_steps(agent.qNetwork, agent._ext_calls), round(td, 6),
                      int(ctl.baseline is not None), int(flag), int(ctl.released), b, _get_lr(agent.qNetwork)])


def counted(mode):
    """Count model transfers of the paper's sharing rounds (anticipation / plane / global)."""
    def deco(fn):
        def wrapper(*args, **kw):
            n = len(args[0])
            names = args[1] if len(args) > 1 else None
            if mode == "anticipation":
                planes = len({str(x).split("_")[0] for x in names}) if names is not None else 1
                transfers = n - planes
            else:
                transfers = 2 * n
            FL_LOG.append([float(CUR_T[0]), mode, int(n), int(transfers), int(transfers * CFG.model_bytes)])
            return fn(*args, **kw)
        wrapper.__name__ = getattr(fn, "__name__", "wrapped")
        return wrapper
    return deco


# ---------------------------------------------------------------------------------------- run output
def _sat_key(x):
    x = x[0] if isinstance(x, (list, tuple)) and len(x) else x
    return str(x)


def _file_sha(path):
    try:
        return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]
    except Exception:
        return None


def dump_run(output_path, received, earth=None, wall_time=None, created=None):
    os.makedirs(output_path, exist_ok=True)
    rec = {id(b) for b in received}
    man, out = [], []
    for b in GEN:
        delivered = id(b) in rec
        arr, lat = "", ""
        if delivered:
            try:
                arr = float(b.checkPoints[-1]); lat = arr - b._ext_t
            except Exception:
                delivered = False
        q = list(getattr(b, "QPath", []) or [])
        sats = [_sat_key(x) for x in q[1:-1]] if len(q) >= 3 else []
        src, dst = getattr(b.source, "name", ""), getattr(b.destination, "name", "")
        man.append([b._ext_key, src, dst, b._ext_t, b._ext_phase, b.size])
        out.append([b._ext_key, src, dst, b._ext_t, b._ext_phase, int(delivered), arr, lat, len(sats), len(sats) - len(set(sats))])
    def wr(name, header, rows):
        with open(os.path.join(output_path, name), "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(header); w.writerows(rows)
    wr("traffic_manifest.csv", ["id", "src", "dst", "t_gen", "phase", "bits"], man)
    wr("packet_outcomes.csv", ["id", "src", "dst", "t_gen", "phase", "delivered", "arrival", "latency", "hops", "revisits"], out)
    wr("learning_events.csv", ["sat", "time", "calls", "opt_step", "td", "ready", "alarm", "released", "beta", "lr"], LEARN)
    wr("sharing_events.csv", ["time", "mode", "participants", "transfers", "bytes"], FL_LOG)
    wr("ext_flags.csv", ["sat", "time"], FLAGS)
    agents, wsh = [], hashlib.sha1()
    if earth is not None:
        for plane in earth.LEO:
            for sat in plane.sats:
                ag = getattr(sat, "DDQNA", None)
                ctl = getattr(ag, "_ext_ctl", None)
                agents.append([sat.ID, getattr(ag, "_ext_calls", 0), _opt_steps(getattr(ag, "qNetwork", None), 0) if ag is not None and hasattr(ag, "qNetwork") else 0,
                               "" if ctl is None or ctl.ready_time is None else ctl.ready_time, getattr(ctl, "n_flags", 0)])
                if ag is not None and hasattr(ag, "qNetwork"):
                    wsh.update(_wsha(ag.qNetwork.get_weights()).encode())
    wr("ext_train_calls.csv", ["sat", "train_calls", "opt_steps", "ready_time", "flags"], agents)
    modes = {}
    for r in FL_LOG:
        modes[r[1]] = modes.get(r[1], 0) + 1
    info = CFG.as_dict()
    info.update(wall_time_s=wall_time, n_generated=len(GEN), n_delivered=sum(r[5] for r in out),
                alignment_rounds_executed=modes, initial_weight_hashes=sorted(INIT_HASHES),
                final_weights_sha1=wsh.hexdigest(), checkpoint_sha256=_file_sha(CFG.ckpt),
                simulator_sha256=_file_sha("SimulationRL.py"), drift_rl_sha256=_file_sha(os.path.abspath(__file__)),
                manifest_sha1=hashlib.sha1(repr(sorted(tuple(m) for m in man)).encode()).hexdigest())
    with open(os.path.join(output_path, "run_config.json"), "w") as fh:
        json.dump(info, fh, indent=2)


# =========================================================================================== PATCHER
def patch_simulator(src_path, out_path=None):
    """Insert the hooks into the authors' SimulationRL.py. Every anchor must occur exactly once."""
    out_path = out_path or os.path.join(os.path.dirname(os.path.abspath(src_path)), "SimulationRL_ext.py")
    text = open(src_path, encoding="utf-8").read()
    E = []

    def edit(name, old, new):
        E.append((name, old, new))

    edit("import", "import glob\nimport builtins\n", "import glob\nimport builtins\nimport drift_rl as EXT   # [EXT]\n")
    edit("seed", "seed                = np.random.seed(1)", "seed                = EXT.seed_all()   # [EXT]")
    edit("FL_Test", "FL_Test     = False     # If True, it plots the model divergence the model divergence between agents",
         "FL_Test     = True     # [EXT] the paper's model sharing is on for P1, P2 and P3")
    edit("movementTime", "movementTime= 10        # Every movementTime seconds, the satellites positions are updated and the graph is built again",
         "movementTime= EXT.CFG.movement_time   # [EXT] constellation step = model-sharing period")
    edit("saveISLs", "saveISLs    = True     # save ISLs map", "saveISLs    = False    # [EXT]")
    edit("GTs", "GTs = [2]               # number of gateways to be tested", "GTs = [EXT.CFG.n_gateways]   # [EXT] Malaga, Los Angeles, Mauritius")
    edit("outputPath", "ArriveReward, w1, w2, GTs)\n",
         "ArriveReward, w1, w2, GTs)\n    outputPath      = (EXT.CFG.out.rstrip('/') + '/') if EXT.CFG.out else (outputPath.rstrip('/') + '_' + EXT.CFG.tag + '/')   # [EXT]\n")
    edit("fillBlock", "                yield self.env.timeout(timeToFull)  # wait until block is full\n",
         "                yield self.env.timeout(timeToFull)  # wait until block is full\n"
         "                if not EXT.gateway_pair_active(self.name, destination.name, self.env.now):   # [EXT] A1 -> B -> A2\n"
         "                    continue\n"
         "                EXT.register_block(block, self.name, destination.name, self.env.now)   # [EXT] traffic manifest\n")
    edit("traffic_rng", "        time = np.random.exponential(scale=avgTime) # the actual time to fill the buffer after adjustment by exp dist.",
         "        time = EXT.traffic_exp(self.name, block.destination.name, avgTime)   # [EXT] dedicated traffic random stream")
    edit("wrappers", "def update_sats_models(earth, models, model_names):",
         "# [EXT] count model transfers of the paper's sharing rounds\n"
         "model_anticipation_federate = EXT.counted('anticipation')(model_anticipation_federate)\n"
         "federate_by_plane = EXT.counted('plane')(federate_by_plane)\n"
         "full_federated_learning = EXT.counted('global')(full_federated_learning)\n\n"
         "def update_sats_models(earth, models, model_names):")
    edit("cka_before", "    CKA_Values_before = compute_full_cka_matrix(models, data)\n", "    CKA_Values_before = None   # [EXT] CKA off (slow)\n")
    edit("cka_after", "    CKA_Values_after = compute_full_cka_matrix(models, data)\n", "    CKA_Values_after = None   # [EXT]\n")
    edit("cka_plot", "                if FL_Test and const_moved:\n                    print('Plotting CKA values...')",
         "                if False and FL_Test and const_moved:   # [EXT]\n                    print('Plotting CKA values...')")
    edit("fl_time", "    print(f'Federated Learning. Performing: {FL_tech}')\n",
         "    print(f'Federated Learning. Performing: {FL_tech}')\n    EXT.CUR_T[0] = earth.LEO[0].sats[0].env.now   # [EXT]\n")
    edit("ensure_agent", "        self.step   += 1\n\n        # In the online phase, sat observes the next state",
         "        self.step   += 1\n\n        # In the online phase, sat observes the next state")
    edit("fit", "        loss = self.qNetwork.fit(states, acts * expectedRewards[:, None], batch_size=self.batchS, epochs=1, verbose=0) # NOTE qNetwork fit\n",
         "        EXT.before_fit(self, states, actions, expectedRewards, sat.ID, sat.env.now)   # [EXT] |TD| -> drift detector\n"
         "        loss = EXT.fit_step(self.qNetwork, states, acts * expectedRewards[:, None], self.batchS)   # [EXT] same single Adam step as fit()\n"
         "        EXT.after_fit(self, sat.ID, sat.env.now)   # [EXT] anchor pull-back (P2, P3) + learning log\n")
    edit("testLength", "    testLength  = inputParams['Test length'][0]\n",
         "    testLength  = EXT.CFG.total_time   # [EXT] A1 + B + A2 + drain\n")
    edit("dump", "        timeToSim = time.time() - startTime\n",
         "        timeToSim = time.time() - startTime\n"
         "        EXT.dump_run(outputPath, receivedDataBlocks, earth1, timeToSim, createdBlocks)   # [EXT]\n"
         "        if EXT.CFG.fast:\n"
         "            print('[EXT] results written, skipping plots')\n"
         "            break\n")
    edit("capture_initial_anchor", '\n    def getNextHop(self, newState, linkedSats, sat, block):', '\n        EXT.ensure_agent(self)  # capture initial weights before sharing\n\n    def getNextHop(self, newState, linkedSats, sat, block):')
    for name, old, new in E:
        n = text.count(old)
        if n != 1:
            raise SystemExit("PATCH FAILED at '%s': anchor found %d times (expected 1). Different simulator version?" % (name, n))
        text = text.replace(old, new)
    open(out_path, "w", encoding="utf-8").write(text)
    print("patched %d places -> %s" % (len(E), out_path))
    return out_path


# =========================================================================================== ANALYSIS
def _pd():
    import pandas as pd
    return pd


def ontime_metrics(cr, t1, t2, t3, sim_end, D):
    """On-time delivery from the table of ALL created blocks. Only blocks whose full deadline fits in the run are scored."""
    cr = cr.copy()
    cr["latency"] = _pd().to_numeric(cr["latency"], errors="coerce")      # undelivered blocks have no latency
    cr = cr[cr.t_full + D <= sim_end + 1e-9]
    cr["s"] = cr.src.astype(str).str.lower()
    cr["d"] = cr.dst.astype(str).str.lower()
    cr["ok"] = (cr.delivered == 1) & (cr.latency <= D)   # NaN latency -> False

    def frac(mask):
        n = int(mask.sum())
        return (float(cr.loc[mask, "ok"].mean()) if n else float("nan")), n

    inB = (cr.t_full >= t1) & (cr.t_full < t2)
    maur = cr.d.str.contains("mauritius")
    out = {}
    out["ontime_B_maur"], out["n_B_maur"] = frac(inB & maur)
    out["undelivered_B_maur"] = int((inB & maur & (cr.delivered != 1)).sum())
    out["late_B_maur"] = int((inB & maur & (cr.delivered == 1) & (cr.latency > D)).sum())
    for key, name in (("malaga", "malaga"), ("la", "los angeles")):
        out["ontime_B_maur_from_" + key], out["n_B_maur_from_" + key] = frac(inB & maur & cr.s.str.contains(name))
    pair = cr.s.str.contains("malaga|los angeles") & cr.d.str.contains("malaga|los angeles")
    for nm, (lo, hi) in (("A1", (0, t1)), ("B", (t1, t2)), ("A2", (t2, t3))):
        w = pair & (cr.t_full >= lo) & (cr.t_full < hi)
        out["ontime_pair_" + nm], out["n_pair_" + nm] = frac(w)
        out["undelivered_pair_" + nm] = int((w & (cr.delivered != 1)).sum())
    out["retention_drop_pp"] = 100.0 * (out["ontime_pair_A1"] - out["ontime_pair_A2"])
    return out


def _pct(x, q):
    return float(np.percentile(x, q)) if len(x) else float("nan")


def load_run(d, D):
    pd = _pd()
    cfg = json.load(open(os.path.join(d, "run_config.json")))
    cr = pd.read_csv(os.path.join(d, "packet_outcomes.csv"))
    cr["t_full"] = cr["t_gen"]
    flags = pd.read_csv(os.path.join(d, "ext_flags.csv"))
    fl = pd.read_csv(os.path.join(d, "sharing_events.csv"))
    tc = pd.read_csv(os.path.join(d, "ext_train_calls.csv"))
    t1 = cfg["t_a1"]; t2 = t1 + cfg["t_b"]; t3 = t2 + cfg["t_a2"]; end = t3 + cfg["drain"]
    row = dict(variant=cfg["variant"], seed=cfg["seed"], dir=d, deadline_s=D, manifest=cfg["manifest_sha1"], init_hashes=len(cfg["initial_weight_hashes"]),
               final_weights=cfg["final_weights_sha1"][:10])
    row.update(ontime_metrics(cr, t1, t2, t3, end, D))
    dl = cr[cr.delivered == 1]
    for nm, (lo, hi) in (("A1", (0, t1)), ("B", (t1, t2)), ("A2", (t2, t3))):
        w = dl[(dl.t_full >= lo) & (dl.t_full < hi)]
        row["p95_ms_" + nm] = _pct(w.latency.values * 1000, 95)
    row["loops_B"] = int(((cr.t_full >= t1) & (cr.t_full < t2) & (cr.revisits > 0)).sum())
    row["loops_all"] = int((cr.revisits > 0).sum())
    row["opt_steps"] = int(tc.opt_steps.sum())
    row["train_calls"] = int(tc.train_calls.sum())
    row["trained_agents"] = int((tc.train_calls > 0).sum())
    rt = pd.to_numeric(tc.ready_time, errors="coerce")
    tr = tc.train_calls > 0
    row["ready_before_B_frac"] = float((rt[tr] < t1).mean()) if tr.any() else float("nan")     # of agents that trained at all
    row["ready_ever_frac"] = float(rt[tr].notna().mean()) if tr.any() else float("nan")
    row["bytes"] = int(fl.bytes.sum())
    row["transfers"] = int(fl.transfers.sum())
    row["alarms_A1"] = int((flags.time < t1).sum())
    row["alarms_B"] = int(((flags.time >= t1) & (flags.time < t2)).sum())
    row["alarms_A2"] = int((flags.time >= t2).sum())
    row["alarm_agents"] = int(flags.sat.nunique()) if len(flags) else 0
    row["first_alarm_after_B_s"] = float(flags[flags.time >= t1].time.min() - t1) if (flags.time >= t1).any() else float("nan")
    row["modes"] = json.dumps(cfg["alignment_rounds_executed"])
    row["wall_time_s"] = cfg.get("wall_time_s")
    return row, cr, (t1, t2, t3, end), flags


def analyze_main(argv=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pd = _pd()
    ap = argparse.ArgumentParser(prog="drift_rl.py analyze")
    ap.add_argument("root")
    ap.add_argument("--deadline", type=float, default=None, help="seconds; default = the deadline stored in each run")
    ap.add_argument("--bin", type=float, default=0.3)
    ap.add_argument("--tolerance-pp", type=float, default=2.0, help="allowed retention loss of V3 relative to V1")
    ap.add_argument("--out", default="analysis")
    a = ap.parse_args(argv)
    dirs = sorted({os.path.dirname(p) for p in glob.glob(os.path.join(a.root, "**", "packet_outcomes.csv"), recursive=True)})
    if not dirs:
        raise SystemExit("no packet_outcomes.csv under %s" % a.root)
    os.makedirs(a.out, exist_ok=True)
    rows, crs, flg, marks = [], {}, {}, None
    for d in dirs:
        D = a.deadline if a.deadline is not None else json.load(open(os.path.join(d, "run_config.json")))["deadline"]
        row, cr, marks, fl = load_run(d, D)
        rows.append(row); crs[(row["variant"], row["seed"])] = cr; flg[(row["variant"], row["seed"])] = fl
    runs = pd.DataFrame(rows).sort_values(["variant", "seed"])
    for seed, g in runs.groupby("seed"):
        if sorted(g.variant) != ["P1", "P2", "P3"] or g.manifest.nunique() != 1:
            raise SystemExit(f"UNPAIRED seed {seed}: missing/duplicate arm or different traffic manifest")
    runs.to_csv(os.path.join(a.out, "per_run.csv"), index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50)
    print("\nINTEGRITY")
    for sd, g in runs.groupby("seed"):
        print(" seed %s: manifests identical across variants: %s | starting-weight hashes per run: %s | alignment executed: %s" %
              (sd, g.manifest.nunique() == 1, sorted(set(g.init_hashes)), "; ".join("%s %s" % (v, m) for v, m in zip(g.variant, g.modes))))
    for _, r in runs.iterrows():
        if r["n_B_maur"] == 0 or (r["ontime_B_maur"] == 0):
            print(" WARNING: %s seed %s has zero on-time Mauritius deliveries (n=%d) - investigate, do not drop" % (r["variant"], r["seed"], r["n_B_maur"]))
    print("\nPER RUN (on-time = within the deadline of the moment the block is full; undelivered and late both count as misses)")
    print(runs[["variant", "seed", "ontime_B_maur", "ontime_B_maur_from_malaga", "ontime_B_maur_from_la", "n_B_maur", "undelivered_B_maur", "ontime_pair_A1", "ontime_pair_A2",
                "retention_drop_pp", "p95_ms_B", "loops_B"]].round(3).to_string(index=False))
    print("\nMECHANISM")
    print(runs[["variant", "seed", "trained_agents", "ready_before_B_frac", "ready_ever_frac", "alarms_A1", "alarms_B", "alarms_A2", "alarm_agents", "opt_steps", "bytes"]].round(3).to_string(index=False))
    # paired differences
    piv = runs.pivot(index="seed", columns="variant", values="ontime_B_maur")
    rpiv = runs.pivot(index="seed", columns="variant", values="retention_drop_pp")
    print("\nPAIRED DIFFERENCES per seed (seed = replicate)")
    verdict = []
    for x, y in (("P3", "P1"), ("P3", "P2"), ("P2", "P1")):
        if x in piv and y in piv:
            d1 = (piv[x] - piv[y]).dropna() * 100
            d2 = (rpiv[x] - rpiv[y]).dropna()
            print(" %s - %s: Mauritius on-time in B %+.2f pp (per seed %s; higher in %d of %d) | retention loss %+.2f pp (per seed %s)" %
                  (x, y, d1.mean(), ", ".join("%+.2f" % v for v in d1), int((d1 > 0).sum()), len(d1), d2.mean(), ", ".join("%+.2f" % v for v in d2)))
            if (x, y) == ("P3", "P1"):
                verdict = (d1.mean(), d2.mean())
    if verdict:
        print("\nPRE-DECLARED CRITERIA, V3 vs V1: adaptation gain %+.2f pp; retention loss relative to V1 %+.2f pp (tolerance %.1f pp) -> retention criterion %s" %
              (verdict[0], verdict[1], a.tolerance_pp, "MET" if verdict[1] <= a.tolerance_pp else "NOT MET"))
    # presentation table
    keys = ["ontime_B_maur", "ontime_B_maur_from_malaga", "ontime_B_maur_from_la", "retention_drop_pp", "p95_ms_B", "opt_steps", "bytes", "alarms_A1", "alarms_B", "alarms_A2"]
    tab = runs.groupby("variant")[keys].mean()
    tab["n_seeds"] = runs.groupby("variant").size()
    tab.to_csv(os.path.join(a.out, "results_table.csv"))
    with open(os.path.join(a.out, "results_table.md"), "w") as fh:
        fh.write("| Variant | Mauritius on-time (B) | from Malaga | from LA | Retention loss A1->A2 (pp) | Delivered P95 in B (ms) | Optimizer steps | Sharing bytes | Alarms A1/B/A2 |\n|---|---|---|---|---|---|---|---|---|\n")
        for v, r in tab.iterrows():
            fh.write("| %s | %.1f%% | %.1f%% | %.1f%% | %+.2f | %.1f | %d | %.1f MB | %.0f/%.0f/%.0f |\n" % (v, 100 * r.ontime_B_maur, 100 * r.ontime_B_maur_from_malaga, 100 * r.ontime_B_maur_from_la,
                     r.retention_drop_pp, r.p95_ms_B, r.opt_steps, r.bytes / 1e6, r.alarms_A1, r.alarms_B, r.alarms_A2))
    # figure: on-time through A1->B->A2, original routes and Mauritius routes separately, V3 detector activity below
    cols = {"P1": "#444444", "P2": "#2ca02c", "P3": "#d62728"}
    vs = [v for v in VARIANTS if v in set(runs.variant)]
    t1, t2, t3, end = marks
    edges = np.arange(0, t3 + 1e-9, a.bin)
    mid = (edges[:-1] + edges[1:]) / 2
    fig, ax = plt.subplots(3, 1, figsize=(8.5, 8), sharex=True, gridspec_kw=dict(height_ratios=[3, 3, 1.6]))
    for k, (title, sel) in enumerate((("Original routes (Malaga <-> Los Angeles)", "pair"), ("Routes to Mauritius", "maur"))):
        for v in vs:
            ser = []
            for (vv, sd), cr in crs.items():
                if vv != v:
                    continue
                D = runs[(runs.variant == v) & (runs.seed == sd)].deadline_s.iloc[0]
                s, dd = cr.src.astype(str).str.lower(), cr.dst.astype(str).str.lower()
                m = (s.str.contains("malaga|los angeles") & dd.str.contains("malaga|los angeles")) if sel == "pair" else dd.str.contains("mauritius")
                ok = ((cr.delivered == 1) & (pd.to_numeric(cr.latency, errors="coerce") <= D)).astype(float)
                row_ = []
                for lo, hi in zip(edges[:-1], edges[1:]):
                    w = m & (cr.t_full >= lo) & (cr.t_full < hi) & (cr.t_full + D <= end)
                    row_.append(float(ok[w].mean()) if w.any() else np.nan)
                ser.append(row_)
            arr = np.vstack(ser)
            ax[k].plot(mid, np.nanmean(arr, axis=0), marker="o", ms=3, color=cols[v], label="%s (mean of %d seeds)" % (v, arr.shape[0]))
        ax[k].set_ylabel("fraction on time"); ax[k].set_title(title, fontsize=10); ax[k].set_ylim(-0.05, 1.05)
        for tt in (t1, t2):
            ax[k].axvline(tt, color="k", ls="--", lw=0.8)
    ax[0].legend(fontsize=8, loc="lower left")
    for (vv, sd), fl in flg.items():
        if vv == "P3":
            ax[2].scatter(fl.time, [sd] * len(fl), s=6, color=cols["P3"], alpha=0.6)
    for tt in (t1, t2):
        ax[2].axvline(tt, color="k", ls="--", lw=0.8)
    ax[2].set_ylabel("V3 alarms\n(seed)"); ax[2].set_xlabel("time the block was generated (s)   |  A1 | B | A2")
    plt.tight_layout(); plt.savefig(os.path.join(a.out, "fig_ontime_timeline.png"), dpi=170); plt.close()
    print("\nwrote per_run.csv, results_table.csv/.md, fig_ontime_timeline.png to %s/" % a.out)


# =========================================================================================== RUNNER
def run_experiments(sim, variants, seeds, out_root, extra_env=None, windows=None, analyse=True):
    sim = os.path.abspath(sim)
    me = os.path.abspath(__file__)
    if os.path.abspath(os.path.dirname(me)) != sim:
        shutil.copy(me, os.path.join(sim, "drift_rl.py"))
    patch_simulator(os.path.join(sim, "SimulationRL.py"), os.path.join(sim, "SimulationRL_ext.py"))
    for s in seeds:
        for v in variants:
            out = os.path.join(sim, out_root, "%s_s%d" % (v, s))
            env = dict(os.environ, EXT_VARIANT=v, EXT_SEED=str(s), EXT_OUT=out, TF_CPP_MIN_LOG_LEVEL="3", MPLBACKEND="Agg")
            if windows:
                env.update(EXT_T_A1=str(windows[0]), EXT_T_B=str(windows[1]), EXT_T_A2=str(windows[2]))
            env.update(extra_env or {})
            print("=== %s seed=%d -> %s" % (v, s, out), flush=True)
            t0 = time.time()
            os.makedirs(out, exist_ok=False)
            with open(os.path.join(out, "simulator.log"), "w") as log:
                subprocess.run([sys.executable, "SimulationRL_ext.py"], cwd=sim, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
            print("    done in %.0f s" % (time.time() - t0), flush=True)
    if analyse:
        analyze_main([os.path.join(sim, out_root), "--out", os.path.join(sim, "analysis_" + out_root)])



def equivalence_test(sim):
    """End-to-end on the real simulator, through real alignment rounds: V2 with beta=0 == V1, and V3 with alarms disabled == V2."""
    sim = os.path.abspath(sim)
    if os.path.abspath(os.path.dirname(os.path.abspath(__file__))) != sim:
        shutil.copy(os.path.abspath(__file__), os.path.join(sim, "drift_rl.py"))
    patch_simulator(os.path.join(sim, "SimulationRL.py"), os.path.join(sim, "SimulationRL_ext.py"))
    short = dict(EXT_T_A1="0.3", EXT_T_B="0.3", EXT_T_A2="0.3", EXT_MOVE="0.1", EXT_DEADLINE="0.3")
    arms = {"P1": ("P1", {}), "P2_beta0": ("P2", {"EXT_BETA": "0"}), "P2": ("P2", {"EXT_BETA": "0.01"}), "P3_noalarm": ("P3", {"EXT_BETA": "0.01", "EXT_PH_LAMBDA": "1e12"})}
    res = {}
    for name, (v, extra) in arms.items():
        out = os.path.join(sim, "Results_equiv", name)
        env = dict(os.environ, EXT_VARIANT=v, EXT_SEED="1", EXT_OUT=out, TF_CPP_MIN_LOG_LEVEL="3", MPLBACKEND="Agg", **short, **extra)
        subprocess.run([sys.executable, "SimulationRL_ext.py"], cwd=sim, env=env, stdout=subprocess.DEVNULL, check=True)
        cfg = json.load(open(os.path.join(out, "run_config.json")))
        res[name] = (cfg, open(os.path.join(out, "packet_outcomes.csv")).read())
        print("%-11s weights %s | manifest %s | generated %d delivered %d | alignment rounds %s" % (name, cfg["final_weights_sha1"][:10], cfg["manifest_sha1"][:8], cfg["n_generated"], cfg["n_delivered"], cfg["alignment_rounds_executed"]), flush=True)
    ok = True
    for a_, b_, label in (("P1", "P2_beta0", "V2 with beta=0 reproduces V1"), ("P2", "P3_noalarm", "V3 with alarms disabled reproduces V2")):
        same = res[a_][0]["final_weights_sha1"] == res[b_][0]["final_weights_sha1"] and res[a_][1] == res[b_][1]
        print(" %s: %s" % (label, "PASS" if same else "FAIL")); ok &= same
    diff = res["P1"][0]["final_weights_sha1"] != res["P2"][0]["final_weights_sha1"]
    print(" anchor with beta=0.01 changes the weights (test is sensitive): %s" % ("PASS" if diff else "FAIL")); ok &= diff
    same_man = len({r[0]["manifest_sha1"] for r in res.values()}) == 1
    print(" manifests identical in all arms: %s" % ("PASS" if same_man else "FAIL")); ok &= same_man
    n_modes = res["P1"][0]["alignment_rounds_executed"]
    print(" alignment executed (V1): %s" % n_modes)
    return ok


# =========================================================================================== SELF-TEST
def selftest(patched_file=""):
    import ast, textwrap, tempfile
    ok = [0]
    E = sys.modules[__name__]

    def check(c, msg):
        if not c:
            raise AssertionError(msg)
        ok[0] += 1
        print("  ok:", msg)

    for k in ("EXT_VARIANT", "EXT_BETA", "EXT_DRAIN", "EXT_DEADLINE"):
        os.environ.pop(k, None)
    os.environ["EXT_VARIANT"] = "P3"
    cfg = reload_config()
    rng = np.random.default_rng(0)
    print("1. detector, anchor, regimes")
    ph = PageHinkley(0.1, 3.0)
    check(not any(ph.update(1.0 + 0.05 * rng.standard_normal()) for _ in range(3000)), "Page-Hinkley: no alarm on a stationary signal (3000 steps)")
    ph = PageHinkley(0.1, 3.0); first = None
    for i in range(400):
        if ph.update(1.0 if i < 100 else 2.0) and first is None:
            first = i
    check(first is not None and 100 <= first <= 110, "Page-Hinkley: alarm within 10 steps of a x2 shift (step %s)" % first)
    w = [np.full((3, 3), 2.0), np.full(3, 4.0)]; a = [np.zeros((3, 3)), np.zeros(3)]
    check(pull_back(w, a, 0.0) is w, "pull_back with beta = 0 leaves weights unchanged")
    w2 = pull_back(w, a, 0.25)
    check(np.allclose(w2[0], 1.5) and np.allclose(w2[1], 3.0), "pull_back moves a fraction beta toward the anchor")
    check(regime_at(0.1) == "A1" and regime_at(2.0) == "B" and regime_at(3.4) == "A2", "regimes A1, B, A2")
    check(not gateway_pair_active("Malaga, Spain", "Mauritius", 0.5) and gateway_pair_active("Malaga, Spain", "Mauritius", 2.0) and not gateway_pair_active("Mauritius", "Los Angeles", 3.5), "Mauritius pairs only active in B")
    check(gateway_pair_active("Malaga, Spain", "Los Angeles, US", 0.5) and gateway_pair_active("Los Angeles, US", "Malaga, Spain", 3.5), "original pair active in A1, B and A2")
    c = DriftController(cfg)
    ev = [c.observe(1.0 + 0.02 * rng.standard_normal()) for _ in range(300)]
    check(not any(ev) and c.baseline is not None, "controller: baseline after warm-up, no false alarm")
    n = 0
    while c.observe(3.0) != "flag":
        n += 1
        assert n < 500
    check(n < 40 and c.released, "controller: alarm soon after a x3 TD-error shift and anchor released (%d calls)" % n)
    for _ in range(cfg.t_boost):
        c.observe(3.0)
    check((not c.released) and c.cool_left == cfg.cooldown, "boost ends after t_boost calls, cooldown starts")
    check(cfg.total_time == cfg.t_a1 + cfg.t_b + cfg.t_a2 + cfg.deadline, "run length = A1 + B + A2 + drain (drain defaults to the deadline)")

    print("2. on-time metrics (all created blocks, undelivered = miss)")
    import pandas as pd
    rows = []
    def add(i, t, s, d, dl, lat):
        rows.append([i, t, s, d, dl, lat])
    k = 0
    for t in np.arange(0.05, 4.4, 0.05):                       # original pair, both directions, always delivered in 60 ms
        for s, d in (("Malaga, Spain", "Los Angeles, US"), ("Los Angeles, US", "Malaga, Spain")):
            add(k, t, s, d, 1, 0.06); k += 1
    for t in np.arange(1.5, 3.0, 0.05):                        # Mauritius-bound: 3 of every 4 on time, 1 late, and one undelivered per 10
        for j, s in enumerate(("Malaga, Spain", "Los Angeles, US")):
            if int(round(t * 100)) % 10 == 0:
                add(k, t, s, "Mauritius", 0, ""); k += 1
            elif j == 0:
                add(k, t, s, "Mauritius", 1, 0.40); k += 1       # late
            else:
                add(k, t, s, "Mauritius", 1, 0.08); k += 1
    cr = pd.DataFrame(rows, columns=["id", "t_full", "src", "dst", "delivered", "latency"])
    cr["latency"] = pd.to_numeric(cr["latency"], errors="coerce")
    m = ontime_metrics(cr, 1.5, 3.0, 4.5, 4.65, 0.15)
    check(abs(m["ontime_pair_A1"] - 1.0) < 1e-9 and abs(m["ontime_pair_A2"] - 1.0) < 1e-9 and abs(m["retention_drop_pp"]) < 1e-9, "original pair: 100% on time in A1 and A2, retention drop 0")
    check(m["undelivered_B_maur"] > 0 and m["late_B_maur"] > 0 and 0.0 < m["ontime_B_maur"] < 1.0, "Mauritius-bound: undelivered and late blocks both counted as misses (on-time %.2f)" % m["ontime_B_maur"])
    ndel = m["undelivered_B_maur"]; nn = m["n_B_maur"]
    check(abs(m["ontime_B_maur"] - (cr[(cr.t_full >= 1.5) & (cr.t_full < 3.0) & (cr.dst == "Mauritius")].eval("delivered == 1 and latency <= 0.15").mean())) < 1e-9, "on-time fraction equals delivered-within-deadline / all generated")
    late_end = pd.concat([cr, pd.DataFrame([[9999, 4.6, "Malaga, Spain", "Los Angeles, US", 0, ""]], columns=cr.columns)])
    m2 = ontime_metrics(late_end, 1.5, 3.0, 4.5, 4.65, 0.15)
    check(m2["n_pair_A2"] == m["n_pair_A2"], "block generated too close to the end (deadline does not fit) is not scored")

    print("3. wiring of the patched train() against a fake network")
    if not patched_file or not os.path.exists(patched_file):
        print("  (skipped: pass --patched SimulationRL_ext.py)")
    else:
        src_txt = open(patched_file, encoding="utf-8").read()
        tree = ast.parse(src_txt); lines = src_txt.splitlines(keepends=True); want = {}
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == "ExperienceReplay":
                want["ER"] = "".join(lines[node.lineno - 1: node.end_lineno])
            if isinstance(node, ast.ClassDef) and node.name == "DDQNAgent":
                for f in node.body:
                    if isinstance(f, ast.FunctionDef) and f.name == "train":
                        want["train"] = "".join(lines[f.lineno - 1: f.end_lineno])
        check("EXT.fit_step" in want["train"] and "EXT.before_fit" in want["train"] and "EXT.after_fit" in want["train"], "train() contains the three hooks")

        class LR:
            def __init__(s, v): s.v = v
            def numpy(s): return s.v
            def assign(s, x): s.v = x
        class Opt:
            def __init__(s): s.learning_rate = LR(0.001)
        class Net:
            def __init__(s, seed=0):
                s.W = [np.random.default_rng(seed).standard_normal((28, 4)) * 0.1, np.zeros(4)]; s.optimizer = Opt(); s.fits = 0
            def get_weights(s): return [x.copy() for x in s.W]
            def set_weights(s, w): s.W = [x.copy() for x in w]
            def __call__(s, x):
                class O(np.ndarray): pass
                o = (np.asarray(x) @ s.W[0] + s.W[1]).view(O); o.numpy = lambda: np.asarray(o); return o
            def train_on_batch(s, x, y):
                s.fits += 1
                err = np.asarray(x) @ s.W[0] + s.W[1] - y; lr = s.optimizer.learning_rate.v
                s.W[0] -= lr * (np.asarray(x).T @ err) / len(x); s.W[1] -= lr * err.mean(axis=0)
                return float((err ** 2).mean())
        class Sat:
            ID = "0_0"
            class env: now = 0.0
            class orbPlane:
                class earth:
                    loss = []; trains = []
        ns = dict(np=np, random=random, deque=deque, EXT=E, ddqn=True, stopLoss=False, nLosses=50, lThreshold=0.5)
        exec(want["ER"], ns); exec(textwrap.dedent(want["train"]), ns)

        def run_agent(variant, beta=0.05, steps=1500, shift_at=700):
            os.environ.update(EXT_VARIANT=variant, EXT_BETA=str(beta)); reload_config(); FLAGS.clear(); random.seed(11)
            ag = type("A", (), {})(); ag.batchS, ag.stateSize, ag.actionSize, ag.gamma = 16, 28, 4, 0.99
            ag.qNetwork, ag.qTarget = Net(1), Net(1); ag.experienceReplay = ns["ExperienceReplay"](50)
            ensure_agent(ag); a0 = [x.copy() for x in ag.qNetwork.get_weights()]; r = np.random.default_rng(3); sat = Sat()
            for t in range(steps):
                sat.env.now = t * 0.001
                ag.experienceReplay.store(r.standard_normal((1, 28)), int(r.integers(4)), float(1 + (0 if t < shift_at else 6) + 0.1 * r.standard_normal()), r.standard_normal((1, 28)), False)
                ns["train"](ag, sat, Sat.orbPlane.earth)
            return ag, sum(float(np.linalg.norm(x - y)) for x, y in zip(ag.qNetwork.get_weights(), a0))
        g1, d1 = run_agent("P1"); g2, d2 = run_agent("P2", beta=0.05); g2z, _ = run_agent("P2", beta=0.0)
        check(d2 < d1, "P2: weights stay closer to the pretrained anchor than P1 (%.2f < %.2f)" % (d2, d1))
        check(all(np.allclose(x, y) for x, y in zip(g2z.qNetwork.get_weights(), g1.qNetwork.get_weights())), "P2 with beta = 0 reproduces P1 exactly")
        g3, d3 = run_agent("P3", beta=0.05); ts = [f[1] for f in FLAGS]
        check(len(ts) >= 1 and min(ts) >= 0.700, "P3: first alarm at or after the shift (%.3f s; shift at 0.700 s)" % min(ts))
        run_agent("P3", steps=1000, shift_at=10 ** 9)
        check(len(FLAGS) == 0, "P3: no alarms in a stationary run")
    for k in ("EXT_VARIANT", "EXT_BETA"):
        os.environ.pop(k, None)
    reload_config()
    return ok[0]


# =========================================================================================== CLI
def _main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("patch"); p.add_argument("simulation_py"); p.add_argument("out", nargs="?")
    r = sub.add_parser("run"); r.add_argument("--sim", required=True)
    r.add_argument("--variants", nargs="+", default=list(VARIANTS))
    r.add_argument("--seeds", nargs="+", type=int, default=[2, 3, 4, 5, 6])
    r.add_argument("--pilot", action="store_true", help="seed 1 only, results in Results_pilot")
    r.add_argument("--out-root", default="Results")
    r.add_argument("--windows", nargs=3, type=float, default=None, metavar=("A1", "B", "A2"))
    r.add_argument("--beta", type=float, default=None); r.add_argument("--no-analyse", action="store_true")
    a = sub.add_parser("analyze"); a.add_argument("rest", nargs=argparse.REMAINDER)
    e = sub.add_parser("equiv"); e.add_argument("--sim", required=True)
    s = sub.add_parser("selftest"); s.add_argument("--patched", default="")
    args = ap.parse_args()
    if args.cmd == "patch":
        patch_simulator(args.simulation_py, args.out)
    elif args.cmd == "run":
        extra = {"EXT_BETA": str(args.beta)} if args.beta is not None else {}
        if args.pilot:
            run_experiments(args.sim, args.variants, [1], "Results_pilot", extra, args.windows)
        else:
            run_experiments(args.sim, args.variants, args.seeds, args.out_root, extra, args.windows, not args.no_analyse)
    elif args.cmd == "analyze":
        analyze_main(args.rest)
    elif args.cmd == "equiv":
        print("\nALL EQUIVALENCE CHECKS PASSED" if equivalence_test(args.sim) else "\nEQUIVALENCE FAILED"); 
    elif args.cmd == "selftest":
        n = selftest(args.patched)
        print("\nALL %d CHECKS PASSED" % n)


if __name__ == "__main__":
    _main()
