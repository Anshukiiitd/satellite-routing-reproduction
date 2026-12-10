#!/bin/bash
#SBATCH --account=vivekb
#SBATCH --partition=short
#SBATCH --qos=short
#SBATCH --job-name=fig7b-f01
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --gres=gpu:3g.71gb:1
#SBATCH --time=06:00:00
#SBATCH --output=/home/anshuk/Satellite_Routing_Project/experiments/fig7b_f01/job_%j.out
set -eu
export TF_USE_LEGACY_KERAS=1 TF_FORCE_GPU_ALLOW_GROWTH=true MPLBACKEND=Agg PYTHONHASHSEED=1 OMP_NUM_THREADS=4 TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=1
cd "/home/anshuk/Satellite_Routing_Project/experiments/fig7b_f01"
"/home/anshuk/Satellite_Routing_Project/.venv/bin/python" -u fig7b_control.py run
