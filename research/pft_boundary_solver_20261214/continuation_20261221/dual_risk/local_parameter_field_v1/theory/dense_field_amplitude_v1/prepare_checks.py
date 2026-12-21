"""Two fixed prospective-runtime groups; no real inputs."""
import ast
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from dense_field import DenseLocalParameterField

t0,c0=time.perf_counter(),time.process_time()
p=Path(__file__).parent
for name in ("dense_field.py","check_bound.py","prepare_checks.py"):
    ast.parse((p/name).read_text())
c=np.zeros((2,128),np.float32);c[0,0]=1;c[1,0]=3
r=np.array([.01,.01],np.float64)
v=np.array([[1.,-2.,1.,0.],[-.5,0.,1.,-.5]],np.float64)
field=DenseLocalParameterField(c,r,v)
hidden=np.zeros((3,128),np.float32)
hidden[0]=c[0];hidden[1]=c[1];hidden[2,0]=-10
parent=np.array([[0.,2.,-1.,-0.],[1.,-1.,0.,2.],[-0.,0.,-2.,3.]],np.float32)
before=parent.view(np.uint32).copy()
out,info=field.apply(hidden,parent)
expected=parent.copy()
expected[0]=(parent[0].astype(np.float64)+v[0]).astype(np.float32)
expected[1]=(parent[1].astype(np.float64)+v[1]).astype(np.float32)
all_zero,zero_info=field.apply(hidden[2:],parent[2:])
checks1={"full_vector_center_result":np.array_equal(out.view(np.uint32),expected.view(np.uint32)),
         "inactive_negative_zero_bit_preserved":np.array_equal(out[2].view(np.uint32),before[2]),
         "parent_input_unchanged":np.array_equal(parent.view(np.uint32),before),
         "all_inactive_aliases_parent":np.shares_memory(all_zero,parent),
         "two_active_one_inactive":info["active"].sum(axis=1).tolist()==[1,1,0]}
checks2={}
try:
    field.apply(hidden.astype(np.float64),parent)
    checks2["unsupported_f64_hidden_rejected"]=False
except ValueError:
    checks2["unsupported_f64_hidden_rejected"]=True
bad=v.copy();bad[0,0]=np.nan
try:
    DenseLocalParameterField(c,r,bad)
    checks2["nonfinite_coefficients_rejected"]=False
except ValueError:
    checks2["nonfinite_coefficients_rejected"]=True
ok=all(checks1.values()) and all(checks2.values())
result={"schema":"pft.fixed-dense-field.preparation.v1","groups":[checks1,checks2],
        "all_checks_passed":ok,"real_frozen_inputs_read":0,"model_calls":0,"coefficient_fits":0,
        "new_corpus_reads":0,"iid_arrays_read":0,"wall_seconds":time.perf_counter()-t0,
        "cpu_seconds":time.process_time()-c0}
outpath=p/"PREPARATION_CHECKS.json"
with outpath.open("x",encoding="utf8") as f:
    json.dump(result,f,ensure_ascii=False,indent=2);f.write("\n")
print(json.dumps({"passed":ok,"groups":2,"sha256":hashlib.sha256(outpath.read_bytes()).hexdigest()}))
raise SystemExit(0 if ok else 1)
