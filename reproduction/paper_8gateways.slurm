#!/bin/bash
#SBATCH --job-name=rl-paper-8gt
#SBATCH --account=vivekb
#SBATCH --partition=short
#SBATCH --qos=short
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --gres=gpu:3g.71gb:1
#SBATCH --time=06:00:00
#SBATCH --output=paper_8gateways_%j.out

set -e
cd "$HOME/Satellite_Routing_Project"
exec .venv/bin/python -u run_paper_8gateways.py
