#!/bin/bash
#SBATCH --account=vivekb
#SBATCH --partition=short
#SBATCH --qos=short
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=06:00:00
#SBATCH --job-name=oneweb18
#SBATCH --output=/home/anshuk/Satellite_Routing_Project/experiments/oneweb18_check/job_%j.out
set -euC
export TF_USE_LEGACY_KERAS=1 TF_FORCE_GPU_ALLOW_GROWTH=true MPLBACKEND=Agg PYTHONHASHSEED=1 OMP_NUM_THREADS=4 TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=1
cd "/home/anshuk/Satellite_Routing_Project/experiments/oneweb18_check"
"/home/anshuk/Satellite_Routing_Project/.venv/bin/python" -u simulation.py > run.log 2>&1
"/home/anshuk/Satellite_Routing_Project/.venv/bin/python" oneweb_check.py audit
