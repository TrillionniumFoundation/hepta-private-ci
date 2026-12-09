import hashlib
import json
import sys
from fractions import Fraction as F
from pathlib import Path
from certify import solve, risk, inverse, harmonic_transform
from empirical_kernel import coefficients,RISK_ERROR,INVERSE_ERROR


def plain(obj):
    if isinstance(obj,F): return str(obj)
    if isinstance(obj,dict):return {k:plain(v) for k,v in obj.items()}
    if isinstance(obj,(tuple,list)):return [plain(x) for x in obj]
    return obj


def write(path,obj):
    path.write_text(json.dumps(plain(obj),indent=2,sort_keys=True)+"\n")


root,archive,out=map(Path,sys.argv[1:])
plan=json.loads(Path(__file__).with_name("PLAN.json").read_bytes())
assert hashlib.sha256(archive.read_bytes()).hexdigest()==plan["original_dataset_sha256"]
# Bind the extraction to the exact preregistered set of delivered bytes.
import tarfile
with tarfile.open(archive) as t:
    members=t.getmembers()
    assert {m.name for m in members}=={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    for m in members:assert t.extractfile(m).read()==(root/m.name).read_bytes()
out.mkdir(exist_ok=False)
zero,high=F(1),F(3)
mix=harmonic_transform((zero+high)/2,F(1))
lottery=(harmonic_transform(zero,F(1))+harmonic_transform(high,F(1)))/2
assert mix==F(2,3) and lottery==F(5,8) and mix-lottery==F(1,24)
study={"counterexample":{"actual_inverse":mix,"public_lottery_inverse":lottery,"gap":mix-lottery},"cases":{}}
models={}
for fold in ["fit","test"]:
    m=coefficients(root,fold,out)
    models[fold]=m
    write(out/f"{fold}-coefficients.json",m)
    cases={}
    for label in ["penalty"]+plan["caps"]:
        cap=None if label=="penalty" else F(label)
        cases[label]={}
        for static in (False, True):
            result=solve(m,cap,static=static)
            cases[label]["static" if static else "feedback"]=result
        a,b=cases[label]["feedback"],cases[label]["static"]
        if "upper" in a and "upper" in b:
            assert F(a["lower"])<=F(b["upper"])
            cases[label]["inverse_objective_feedback_advantage_interval"]=[str(F(b["lower"])-F(a["upper"])),str(F(b["upper"])-F(a["lower"]))]
    study["cases"][fold]=cases
    write(out/f"{fold}-results.json",cases)
study["observed_test_values_of_fit_choices"]={}
m=models["test"]
for label,values in study["cases"]["fit"].items():
    for policy in ("feedback","static"):
        row=values[policy]
        if "point" not in row:continue
        point=tuple(map(F,row["point"]))
        riskhi=risk(m,point)+RISK_ERROR
        study["observed_test_values_of_fit_choices"][f"{label}/{policy}"]={"point":row["point"],"risk_upper":float(riskhi),"utility_lower":float(1/(inverse(m,point)+INVERSE_ERROR)),"test_empirical_cap_feasible":None if label=="penalty" else riskhi<=F(label)}
write(out/"RESULT.json",study)
print([(fold,[(name,v["feedback"]["status"],v["static"]["status"]) for name,v in cases.items()]) for fold,cases in study["cases"].items()])
