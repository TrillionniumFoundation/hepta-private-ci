"""Explicit -I bootstrap; no model or native helper is imported by this entry."""
import time
ENTRY_TIME=time.monotonic()
import argparse
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'source'),str(ROOT/'dependencies/saved/source'),
    str(ROOT/'dependencies/saved/dependencies/inert'),str(ROOT/'dependencies/sampler'),
    str(ROOT/'dependencies/codec')]
from route_budget import Budget
budget=Budget(ENTRY_TIME)
p=argparse.ArgumentParser()
p.add_argument('--source-sha',required=True)
p.add_argument('--binding',required=True)
p.add_argument('--binding-sha',required=True)
p.add_argument('--output',required=True)
args=p.parse_args()
from route_run import main
main(args,ROOT,budget)
