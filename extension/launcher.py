#!/usr/bin/env python3
"""Stage and submit the OMNI P1/P2/P3 experiment. Run once on the login node."""
PAYLOAD = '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'
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zlib

SLURM = """#!/bin/bash
#SBATCH --account=vivekb
#SBATCH --partition=short
#SBATCH --qos=short
#SBATCH --job-name=drift-rl
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --gres=gpu:3g.71gb:1
#SBATCH --time=06:00:00
#SBATCH --output=job_%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
exec "$1" -u launcher.py worker "$2"
"""

def status(d, msg):
    print(msg, flush=True)
    temp = d / "STATUS.tmp"
    temp.write_text(msg + "\n")
    temp.replace(d / "STATUS.txt")

def submit(d, seed, py):
    job = subprocess.check_output(
        ["sbatch", "--parsable", "run.slurm", py, str(seed)], cwd=d, text=True).strip()
    with (d / "jobs.txt").open("a") as f:
        f.write(f"{seed} {job}\n")
    print(f"Submitted seed {seed}: {job} | {d}", flush=True)

def worker(d, seed):
    import numpy as np
    import pandas as pd
    exp = json.loads((d / "experiment.json").read_text())
    sim = d / "sim"
    runs = sim / ("Results_pilot" if seed == 1 else "Results_heldout")
    env = dict(os.environ, EXT_LOG_EVERY="1", TF_USE_LEGACY_KERAS="1",
               TF_FORCE_GPU_ALLOW_GROWTH="true", OMP_NUM_THREADS="4",
               TF_NUM_INTRAOP_THREADS="4", TF_NUM_INTEROP_THREADS="1",
               PYTHONHASHSEED=str(seed), MPLBACKEND="Agg")
    # Discard inherited knobs so pilot and evaluation use the same settings.
    env = {k:v for k,v in env.items() if not k.startswith("EXT_") or k == "EXT_LOG_EVERY"}
    def cli(*args):
        subprocess.run([sys.executable, "-u", "drift_rl.py", *args], cwd=sim, env=env, check=True)
    status(d, f"Running seed {seed}")
    if seed == 1:
        cli("patch", "SimulationRL.py")
        cli("selftest", "--patched", "SimulationRL_ext.py")
        cli("run", "--sim", ".", "--pilot")
    else:
        cli("run", "--sim", ".", "--out-root", "Results_heldout", "--no-analyse", "--seeds", str(seed))
    cfgs = [json.loads((runs / f"{v}_s{seed}/run_config.json").read_text()) for v in ("P1","P2","P3")]
    for k in ("manifest_sha1", "initial_weight_hashes", "checkpoint_sha256"):
        if not cfgs[0][k] or any(c[k] != cfgs[0][k] for c in cfgs):
            raise RuntimeError(f"Seed {seed}: invalid or mismatched {k}")
    c = cfgs[-1]
    run = runs / f"P3_s{seed}"
    lr = pd.read_csv(run / "learning_events.csv")
    tc = pd.read_csv(run / "ext_train_calls.csv")
    ready = int((pd.to_numeric(tc.ready_time, errors="coerce") < c["t_a1"]).sum())
    in_b = lr.time.ge(c["t_a1"]) & lr.time.lt(c["t_a1"]+c["t_b"])
    # The controller asserts the intended rate against the optimizer at each fit.
    boosted = int((in_b & lr.released.eq(1) & lr.beta.eq(0) & np.isfinite(lr.lr) & lr.lr.gt(0)).sum())
    print(f"P3 seed {seed}: {ready} ready before B; {boosted} boosted updates during B")
    if seed == 1 and (ready == 0 or boosted == 0):
        status(d, f"PILOT STOP: {ready} agents ready before B; {boosted} boosted updates during B")
        return
    if seed == 1:
        for v in ("P1","P2","P3"):
            rows = pd.read_csv(runs / f"{v}_s1" / "packet_outcomes.csv")
            cohort = rows.phase.eq("B") & rows.dst.str.contains("Mauritius", case=False, na=False)
            if not cohort.any():
                status(d, f"PILOT STOP: {v} has no offered Mauritius-bound traffic in B")
                return
    if seed < 6:
        if seed == 1 and exp["pilot_only"]:
            status(d, "PILOT COMPLETE: pilot-only mode")
            return
        submit(d, seed+1, exp["python"])
        return
    cli("analyze", str(runs), "--out", str(d / "analysis"))
    import zipfile
    with zipfile.ZipFile(d/"extension_results.part", "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(d.rglob("*")):
            rel = p.relative_to(d)
            if p.is_file() and (rel.parts[0] in ("analysis",) or
               (len(rel.parts)>1 and rel.parts[1] in ("Results_heldout","Results_pilot","analysis_Results_pilot")) or
               p.name in ("launcher.py","experiment.json","jobs.txt","run.slurm","drift_rl.py","SimulationRL_ext.py") or
               p.match("job_*.out")):
                z.write(p, rel)
    (d/"extension_results.part").replace(d/"extension_results.zip")
    status(d, "COMPLETE: see extension_results.zip and analysis/")

def main():
    if len(sys.argv) == 3 and sys.argv[1] == "worker":
        d = Path(__file__).resolve().parent
        try:
            worker(d, int(sys.argv[2]))
        except Exception as e:
            status(d, f"FAILED seed {sys.argv[2]}: {e}")
            raise
        return
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, default=Path.home()/"Satellite_Routing_Project")
    ap.add_argument("--sim", type=Path)
    ap.add_argument("--pilot-only", action="store_true")
    a = ap.parse_args()
    project = a.project.resolve()
    src = (a.sim or project/"source/MA-DRL_Routing_Simulator-main").resolve()
    py = project/".venv/bin/python"
    for p in (py, *(src/f for f in ("SimulationRL.py","inputRL.csv","Gateways.csv","Population Map",
                     "pre_trained_NNs/qNetwork_2GTs.h5","pre_trained_NNs/qTarget_2GTs.h5"))):
        if not p.exists():
            ap.error(f"Missing required file or directory: {p}")
    d = project/"experiments/drift_rl_onego"
    if d.exists():
        ap.error(f"Already staged; inspect {d}/STATUS.txt and jobs.txt before any retry")
    sim = d/"sim"
    sim.mkdir(parents=True)
    (sim/"pre_trained_NNs").mkdir()
    for f in ("inputRL.csv","Gateways.csv","pre_trained_NNs/qNetwork_2GTs.h5","pre_trained_NNs/qTarget_2GTs.h5"):
        shutil.copy2(src/f,sim/f)
    (sim/"Population Map").symlink_to(src/"Population Map",target_is_directory=True)
    source = (src/"SimulationRL.py").read_text()
    source = source.replace("from tensorflow import keras", "import tf_keras as keras").replace("from keras", "from tf_keras")
    (sim/"SimulationRL.py").write_text(source)
    (sim/"drift_rl.py").write_bytes(zlib.decompress(base64.b64decode(PAYLOAD)))
    (d/"run.slurm").write_text(SLURM)
    (d/"experiment.json").write_text(json.dumps(dict(python=str(py), simulator=str(src), pilot_only=a.pilot_only),indent=2))
    shutil.copy2(__file__,d/"launcher.py")
    status(d,"Staged; submitting pilot seed 1")
    try:
        submit(d,1,str(py))
    except Exception as e:
        status(d,f"Pilot submission failed: {e}")
        raise

if __name__ == "__main__":
    main()
