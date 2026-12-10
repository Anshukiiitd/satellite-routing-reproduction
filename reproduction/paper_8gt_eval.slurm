#!/bin/bash
#SBATCH --job-name=rl-8gt-eval
#SBATCH --account=vivekb
#SBATCH --partition=short
#SBATCH --qos=short
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --gres=gpu:3g.71gb:1
#SBATCH --time=06:00:00
#SBATCH --output=paper_8gt_eval_%j.out

set -e
cd "$HOME/Satellite_Routing_Project"
export TF_USE_LEGACY_KERAS=1 TF_FORCE_GPU_ALLOW_GROWTH=true
export MPLBACKEND=Agg PYTHONHASHSEED=1 OMP_NUM_THREADS=4
export TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=1
exec .venv/bin/python -u run_paper_8gt_eval.py
