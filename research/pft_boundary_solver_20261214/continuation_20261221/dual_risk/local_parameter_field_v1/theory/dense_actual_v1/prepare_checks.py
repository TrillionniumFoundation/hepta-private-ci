"""One fixed full-vocabulary evidence fixture; no real data, draws, or models."""
import ast
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace

here=Path(__file__).resolve().parent
family=here.parent.parent
sys.path[:0]=[str(here),str(family.parent/"fresh64")]
import numpy as np
from dense_observations import save_dense_observation

t0,c0=time.perf_counter(),time.process_time()
for name in ("run.py","dense_data.py","dense_observations.py","prepare_checks.py"):
    ast.parse((here/name).read_text())
old=np.zeros((2,50304),np.float32);old[1,7]=-0.
new=old.copy();new[0,40000]=2.;new[0,1]=-1.
hidden=np.zeros((2,128),np.float32)
labels=np.array([40000,49999],np.int64)
writable=np.arange(28,dtype=np.int64)
active=np.zeros((2,33),bool);active[0,0]=True
distance=np.full((2,33),10.,np.float64);distance[0,0]=0.
info={"active":active,"gates":active.astype(np.float64),
      "gain":active.astype(np.float64),"distances2":distance}
with tempfile.TemporaryDirectory(prefix="owned_fixture_",dir=here) as tmp:
    out=Path(tmp)
    m=save_dense_observation(out,"fixture",hidden,old,new,labels,writable,
        SimpleNamespace(radii2=np.ones(33)),info,16*1024**2)
    with np.load(out/"fixture.npz",allow_pickle=False) as z:
        retained=(np.array_equal(z["parent_logits"].view(np.uint32),old.view(np.uint32))
                  and np.array_equal(z["candidate_logits"].view(np.uint32),new.view(np.uint32))
                  and np.array_equal(z["labels"],labels))
    new_nll=math.log(50302+math.exp(2)+math.exp(-1))-2
    forward_kl=math.log((50302+math.exp(2)+math.exp(-1))/50304)-1/50304
    checks={
        "true_labels_outside_original_28_preserved":not np.isin(labels,writable).any() and retained,
        "complete_vocab_nll_matches_independent_formula":abs(m["candidate_nll"][0]-new_nll)<1e-12,
        "forward_kl_matches_independent_formula":abs(m["forward_kl"][0]-forward_kl)<1e-12,
        "full_vocab_and_smallest_token_ties":m["parent_top1"]==[0,0] and m["candidate_top1"]==[40000,0],
        "full_vocabulary_risk_includes_outside_columns":m["risk_half_mean_squared_full_logits"]==1.25,
        "old28_risk_recorded_separately":m["risk_half_mean_squared_original_28_columns"]==.25,
        "zero_bypass_preserves_negative_zero":m["zero_gate_bitwise_equal"] is True,
        "dense_oscillation_correct":m["row_effective_oscillation"]==[3.,0.]}
result={"schema":"pft.fixed-dense-field.actual-preparation.v1",
        "all_checks_passed":all(bool(x) for x in checks.values()),
        "checks":{k:bool(v) for k,v in checks.items()},"real_data_reads":0,
        "new_sample_draws":0,"model_calls":0,"candidate_fits":0,
        "wall_seconds_after_imports":time.perf_counter()-t0,
        "cpu_seconds_after_imports":time.process_time()-c0}
q=here/"PREPARATION_CHECKS.json"
with q.open("x",encoding="utf8") as f:
    json.dump(result,f,ensure_ascii=False,indent=2);f.write("\n")
print(json.dumps({"passed":result["all_checks_passed"],
                  "checks":len(checks),"sha256":hashlib.sha256(q.read_bytes()).hexdigest()}))
raise SystemExit(0 if result["all_checks_passed"] else 1)
