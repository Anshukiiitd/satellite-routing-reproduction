from pathlib import Path
from datetime import datetime, timezone
import os
import re
import sys
import json
import shutil
import subprocess

assert os.environ.get("SLURM_JOB_ID"), "Slurm allocation required."

root = Path.home() / "Satellite_Routing_Project"
prepared = root / "paper_8gateways"

stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
output = prepared / "runs" / f"offline_seed1_{stamp}"
output.mkdir(parents=True, exist_ok=False)

for name in [
    "inputRL.csv",
    "Gateways.csv",
    "configuration_manifest.json",
]:
    shutil.copy2(prepared / name, output / name)

source = (prepared / "offline_8gateways_template.py").read_text()

source, count = re.subn(
    r"^([ \t]*)outputPath[ \t]*=.*$",
    lambda m: m.group(1) + f"outputPath = {str(output)!r}",
    source, count=1, flags=re.MULTILINE,
)
assert count == 1, "Output setting not found."

# Save model snapshots during the simulation.
pattern = r"^([ \t]*)env\.run\(simulationTimelimit\)[ \t]*$"
matches = list(re.finditer(pattern, source, flags=re.MULTILINE))
assert len(matches) == 1, "Simulation execution point not found."

indent = matches[0].group(1)
checkpoint_code = [
    "def periodic_checkpoint():",
    "    while True:",
    "        yield env.timeout(0.5)",
    "        checkpoint_path = (outputPath + '/checkpoints/'",
    "                           + f't_{env.now:.2f}/')",
    "        saveDeepNetworks(checkpoint_path, earth1)",
    "        print(f'CHECKPOINT_SAVED sim_time={env.now}', flush=True)",
    "env.process(periodic_checkpoint())",
    "env.run(simulationTimelimit)",
]
replacement = "\n".join(indent + line for line in checkpoint_code)

source = re.sub(
    pattern, lambda m: replacement,
    source, count=1, flags=re.MULTILINE,
)

script = output / "experiment_script.py"
compile(source, str(script), "exec")
script.write_text(source)

environment = os.environ.copy()
environment.update({
    "TF_USE_LEGACY_KERAS": "1",
    "TF_FORCE_GPU_ALLOW_GROWTH": "true",
    "MPLBACKEND": "Agg",
    "PYTHONHASHSEED": "1",
    "PYTHONUNBUFFERED": "1",
    "OMP_NUM_THREADS": "4",
    "TF_NUM_INTRAOP_THREADS": "4",
    "TF_NUM_INTEROP_THREADS": "1",
})

(output / "execution_metadata.json").write_text(json.dumps({
    "slurm_job": os.environ["SLURM_JOB_ID"],
    "python": sys.executable,
    "seed": 1,
    "checkpoint_interval_sim_s": 0.5,
    "note": (
        "Model snapshots do not preserve the full SimPy "
        "environment or replay-buffer state."
    ),
}, indent=2))

print("RESULTS:", output, flush=True)
print("Eight gateways; load 0.5; four simulated seconds.", flush=True)
print("Training from scratch; movement and FL OFF.", flush=True)

(output / "status.txt").write_text("RUNNING")
process = None

try:
    with open(output / "run.log", "w") as log:
        process = subprocess.Popen(
            [sys.executable, "-u", str(script)],
            cwd=output,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )

        for line in process.stdout:
            log.write(line)
            log.flush()

            if any(term in line for term in (
                "Simulation progress:",
                "CHECKPOINT_SAVED",
                "data blocks were",
                "Average transmission time",
                "Elapsed time:",
                "Traceback",
            )):
                print(line.rstrip(), flush=True)

        code = process.wait()

    if code:
        raise RuntimeError(f"Simulator exited with code {code}")

    assert (output / "NNs/qNetwork_8GTs.h5").exists()
    assert (output / "NNs/qTarget_8GTs.h5").exists()

    (output / "status.txt").write_text("COMPLETED")
    print("EIGHT-GATEWAY OFFLINE RUN COMPLETED", flush=True)

except BaseException as error:
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    (output / "status.txt").write_text(
        f"FAILED_OR_INTERRUPTED\n{error}"
    )

    log = output / "run.log"
    if log.exists():
        print("\n".join(
            log.read_text(errors="replace").splitlines()[-35:]
        ), flush=True)
    raise
