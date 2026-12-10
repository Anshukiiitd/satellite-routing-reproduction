#!/bin/bash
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
