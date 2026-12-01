#!/usr/bin/env python3
"""Posthoc exact range test of archived pre-LayerNorm words; no model import/forward."""
import io,json,hashlib,os,time
from pathlib import Path
from fractions import Fraction as F
import numpy as np
ROOT=Path(__file__).resolve().parent
P=ROOT/"qualify/PROBE_CRITICAL_ACTIVATIONS.npz"
PIN="c04a4c855195ec4d4b02f8f31c5c5edf8ac2978115710179d52a8831cf14f004"
t0=time.perf_counter(); c0=time.process_time()
b=P.read_bytes()
assert hashlib.sha256(b).hexdigest()==PIN
with np.load(io.BytesIO(b),allow_pickle=False) as z:
    original=z["published_t32__pre_ln"].copy()
    gauge=z["gauge_t32__pre_ln"].copy()
assert original.dtype==np.float32 and original.shape==(101,256)
assert gauge.dtype==np.float32 and gauge.shape==original.shape
assert np.isfinite(original).all() and np.isfinite(gauge).all()
assert np.array_equal(original.view(np.uint32),gauge.view(np.uint32))
def rat(x):
    q=F(float(x))
    return {"n":str(q.numerator),"d":str(q.denominator)}
rows=[]
for i,row in enumerate(original):
    lo=min(F(float(x)) for x in row)
    hi=max(F(float(x)) for x in row)
    w=hi-lo
    rows.append({"row":i,"minimum":rat(float(lo)),"maximum":rat(float(hi)),
                 "width":{"n":str(w.numerator),"d":str(w.denominator)},
                 "width_float":float(w),"minimum_index":int(np.argmin(row)),
                 "maximum_index":int(np.argmax(row)),
                 "outside_F16_finite_interval_under_every_common_shift":w>131008,
                 "outside_even_RN_finite_rounding_cell_under_every_common_shift":w>=131040})
bad=[r for r in rows if r["outside_F16_finite_interval_under_every_common_shift"]]
strong=[r for r in rows if r["outside_even_RN_finite_rounding_cell_under_every_common_shift"]]
result={"schema":"hepta.babyai.archived_preLN_common_shift_necessary_condition.v1",
 "status":"ARCHIVED_VECTOR_COMMON_SHIFT_EXCLUDED" if bad else "NECESSARY_CONDITION_ONLY",
 "posthoc":True,"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
 "artifact_sha256":PIN,"shape":list(original.shape),"original_and_gauge_F32_words_equal":True,
 "F16_max_finite":65504,"finite_interval_maximum_width":131008,
 "RN_overflow_midpoint":65520,"RN_finite_cell_width_strict_upper_limit":131040,
 "bad_row_indices":[r["row"] for r in bad],
 "stronger_RN_bad_row_indices":[r["row"] for r in strong],
 "maximum_width_row":max(rows,key=lambda r:F(int(r["width"]["n"]),int(r["width"]["d"]))),
 "all_rows":rows,
 "scope":"exact dyadic range of archived F32 preLN vectors; excludes ideal common translation of those vectors; not a proof for all rounded implementations of a reparameterized network",
 "new_model_forwards":0,"new_training_steps":0,"new_seed_draws":0,
 "new_variants_applied":0,"final1024_accessed":False,
 "CPU_seconds":time.process_time()-c0,"wall_seconds":time.perf_counter()-t0}
out=ROOT/"COMMON_SHIFT_NECESSARY_RESULT.json"
data=(json.dumps(result,indent=2,sort_keys=True)+"\n").encode()
with out.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
print(json.dumps({k:v for k,v in result.items() if k!="all_rows"},sort_keys=True))
