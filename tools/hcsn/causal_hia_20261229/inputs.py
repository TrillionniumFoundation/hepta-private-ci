"""Frozen semantic event fixture. Labels never enter the forward function."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns
import numpy as np

sys.dont_write_bytecode=True
HERE = Path(__file__).resolve().parent
SOURCE = HERE.with_name("causal_semantic_20261229")
PINS = {"FREEZE.sha256":"c6673bc33fc4ae31f74c666c4163071df95ede060a60d2318fa2b253625243df",
        "data/events.json":"7f8a83dc3f1fed97073328c0851c157c1a22c1d1d91fcb554d8f1cce778f9825",
        "results/decisions.json":"22155cfc20a3092afd9af3ca99d4d4e8490404754e87db688ea474ab7105ac60",
        "results/continuous.json":"4b3a0f6e243c7e881041816bf89ded6c7e70c6d6d808544971f9a723b62e07d0"}


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(b):
    return sha256(b).hexdigest()


for n,digest in PINS.items():
    require(sha((SOURCE/n).read_bytes())==digest,n)
for line in (SOURCE/"FREEZE.sha256").read_text().splitlines():
    digest,n=line.split()
    require(sha((SOURCE/n).read_bytes())==digest,n)
sys.path.insert(0,str(SOURCE))
from model import Native, load_model, inputs, readout, digest, LABELS, SIZES
EVENTS = json.loads((SOURCE/"data/events.json").read_bytes())
SEQS = [r["events"] for r in EVENTS]
require(len(SEQS)==216 and sum(map(len,SEQS))==438,"event count")


def forward(preset, temporary):
    start=perf_counter_ns()
    op=Native(temporary)
    x,lengths=inputs(SEQS)
    m,w=load_model(preset)
    keys,state=m.run(x,native=op)
    info=dict(body_sha256=digest(keys),state_sha256=digest(state),matrix_sha256=digest(w),
              original_recurrence=op.report,elapsed_ns=perf_counter_ns()-start)
    original=readout(keys,w,lengths)
    return keys,w,original,info
