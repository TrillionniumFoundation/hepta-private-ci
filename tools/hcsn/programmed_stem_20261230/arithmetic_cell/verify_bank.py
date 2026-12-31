"""Independent NumPy replay of the writable F32 rows, through the frozen bank."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

here = Path(__file__).resolve().parent
base = here.parent / "stem_capacity"
orig = hashlib.sha256((base / "bank.py").read_bytes()).hexdigest()
assert orig == "251d3e34ad785c6a389f39bd310d7faba5ce95614299e9835cfe771207d998ad"
sys.path.insert(0, str(base))
import bank

# Transport via a pipe, no persisted checkpoint or reference answers.
js = """
import {makeArithmetic,probeArithmetic} from "./arithmetic.js";
const w=makeArithmetic().weights(),scores=new Float32Array(w.length);
let k=0;
for(const op of ["add","sub","mul"]){
  for(let i=0;i<10;i++)for(let j=0;j<128;j++){
    const v=probeArithmetic(w,op,i,j).scores;
    for(let b=0;b<v.length;b++)scores[(k+b)*1280+128*i+j]=v[b];
  }
  k+=op==="mul"?8:5;
}
process.stdout.write(Buffer.from(w.buffer));
process.stdout.write(Buffer.from(scores.buffer));
"""
packet = subprocess.check_output(["node", "--input-type=module", "-e", js], cwd=here)
assert sys.byteorder == "little"
weights, node = np.frombuffer(packet, dtype="<f4").reshape(2, 18, 10, 128)

oracle = np.zeros((18, 10, 128), dtype=np.float64)
for i in range(10):
    for j in range(100):
        c, y = divmod(j, 10)
        for start, size, z in [(0, 5, i+y+c), (5, 5, i-y-c), (10, 8, i*y+c)]:
            if size == 5 and c > 1:
                continue
            hi, lo = divmod(z, 10)
            word = (abs(hi) << 4) | lo
            for bit in range(size):
                oracle[start+bit, i, j] = 1 if word & (1 << bit) else -1

factors = bank.factors(2048, 30, 10, np.float32)
A, J = bank.compiler(2048, 30, 10, "full")
reference = np.stack([bank.assign(A, plane, J) for plane in oracle])
physical = np.stack([bank.physical_score(factors, row) for row in weights])
assigned = np.stack([bank.physical_score(factors, row) for row in reference])
assert np.isfinite(weights).all() and np.isfinite(physical).all()
live = oracle != 0
def maxabs(x):
    return float(np.max(np.abs(x)))
def grade(scores):
    margin = float(np.min(scores[live]*oracle[live]))
    off = maxabs(scores[~live])
    assert margin > .999 and off < .001
    return dict(min_signed_margin=margin, max_inactive=off, max_target_error=maxabs(scores-oracle))
X, Y = bank.events(10)
spot = []
for h in range(18):
    for i, j in [(0, 0), (9, 19), (9, 99), (5, 42), (0, 127)]:
        val = bank.request(2048, 30, 10, weights[h], X[i], Y[j])
        spot.append(abs(val - float(node[h, i, j])))
assert max(spot) < .001
assert maxabs(physical-node) < .001
assert maxabs(weights-reference) < .001
result = dict(
    bank_sha256=orig,
    checkpoint_sha256=hashlib.sha256(weights.tobytes()).hexdigest(),
    shape=list(weights.shape), live_bits=int(live.sum()), inactive_bits=int((~live).sum()),
    changed_float32=int(np.count_nonzero(weights.view("<u4") != reference.view("<u4"))),
    max_coefficient_error=maxabs(weights-reference),
    max_score_difference=maxabs(physical-node),
    native_request_count=len(spot), max_request_difference=max(spot),
    js=grade(node), numpy_on_js_weights=grade(physical), numpy_on_bank_weights=grade(assigned),
    U_diagonal=float(factors[0][0,0]), U_off=float(factors[0][0,1]),
    U_condition=float(np.linalg.cond(factors[0].astype(float))),
    gate_condition=float(np.linalg.cond(factors[1].astype(float))))
print(json.dumps(result, indent=2))
