"""Frozen finite old/new equality check; no HCSN PDE or full-panel execution."""
import hashlib
import json
import resource
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path
import exact_cell_bounds as C
import reference_panel_support_v3 as O
import continuous_panel_support as N
P=Path(__file__).resolve().parent
PROTOCOL=json.loads((P/"REUSE_PROTOCOL.json").read_text())
checks=[]; cell_records=[]
cost={name:0.0 for name in ["old_restriction","new_restriction","old_bernstein",
                           "new_bernstein","old_hull","new_hull"]}
scalar_comparisons=0

def encode(value):
    if isinstance(value,F): return str(value)
    raise TypeError(type(value).__name__)

def save(name,obj):
    (P/name).write_text(json.dumps(obj,indent=2,default=encode)+"\n")

def ident(path):
    raw=path.read_bytes()
    return dict(name=path.name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
        git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+bytes([0])+raw).hexdigest())

def call(label,function,*args,**kwargs):
    begin=time.process_time()
    result=function(*args,**kwargs)
    cost[label]+=time.process_time()-begin
    return result

def check(name,passed):
    checks.append(dict(name=name,passed=bool(passed)))

def compare_matrices(name,a,b):
    global scalar_comparisons
    scalar_comparisons+=sum(len(row) for row in a)
    check(name,a==b)

def expected_active(gradient,parameters):
    low,high=C._range(C._bernstein(gradient))
    U=parameters["bound"]; r=parameters["temperature"]/(4*parameters["diffusion"])
    threshold=2*r*U
    return (["zero"] if not U else
        (["plus_U"] if low<=-threshold else [])+(["minus_U"] if high>=threshold else [])
        +(["interior"] if low<=threshold and high>=-threshold else []))

def cases():
    result=[]
    for k in range(64):
        m,n=k%4,(k//4)%4
        fields=[]
        for label in range(3):
            rows=[[F(((k+3)*(i+5)*(j+7+label)+3*label)%19-9,
                     2**((i+j+k+label)%5+1)) for j in range(n+1)] for i in range(m+1)]
            fields.append(rows)
        dt=[F(1),F(1,2),F(3,7),F(1,1024)][k%4]
        dx=[F(1),F(1,4),F(2,5),F(1,64)][(k//4)%4]
        beta=[F(-2),F(0),F(1,5),F(3)][(k//16)%4]
        diffusion=[F(1,2),F(1,3),F(2),F(3,4)][(k//4)%4]
        lam=[F(4,5),F(1),F(2),F(3,5)][k%4]
        bound=[F(0),F(1,4),F(1),F(2)][(k//16)%4]
        options=[(-bound,bound),(F(0),bound),(-bound,F(0)),(bound,bound),
                 (F(0),F(0)),(-bound,-bound),(-bound/3,bound/2)]
        low,high=options[k%len(options)]
        if k<8:
            dt=dx=bound=F(1); beta=F(0); diffusion=F(1,2); lam=F(4,5)
            low,high=F(0),F(1)
            fields=[[[F(0),F(-1),F(1)]],[[F(1),F(-1)]],[[F(0),F(-2,5)]]]
            if k==0: bound=low=high=F(0)
            if k==1: fields[0]=[[F(0),F(-100)]]
            if k==2: fields[0]=[[F(0),F(100)]]
            if k==3: low,high=F(-1),F(1)
            if k==4: fields[0]=[[F(0)]]
            if k==6: fields[2]=[[F(0),F(100)]]
            if k==7: fields[2]=[[F(0),F(-100)]]
        result.append(dict(index=k,fields=fields,parameters=dict(policy_lower=low,
            policy_upper=high,duration=dt,width=dx,beta=beta,diffusion=diffusion,
            temperature=lam,bound=bound,max_depth=0)))
    return result

def run():
    global scalar_comparisons
    sample=cases(); save("REUSE_CASES.json",sample)
    rectangles=[tuple(map(F,row)) for row in PROTOCOL["rectangles"]]
    active_seen=set(); vertex_seen=set()
    for case in sample:
        k=case["index"]; fields=case["fields"]; parameters=case["parameters"]
        for ri,rect in enumerate(rectangles):
            for fi,field in enumerate(fields):
                old=call("old_restriction",O.restrict_cell,field,*rect)
                new=call("new_restriction",N.restrict_cell,field,*rect)
                compare_matrices("restriction_%s_%s_%s"%(k,ri,fi),old,new)
        value,risk,energy=map(C.polynomial,fields)
        p=C._derivative(value,1,parameters["width"])
        ex=C._derivative(energy,1,parameters["width"])
        polynomials=[value,risk,energy,p,C._multiply(p,p),ex,C._multiply(ex,ex)]
        for pi,poly in enumerate(polynomials):
            old=call("old_bernstein",C._bernstein,poly)
            new=call("new_bernstein",N._bernstein_separable,poly)
            compare_matrices("bernstein_%s_%s"%(k,pi),old,new)
        candidates=[("base",fields,parameters)]
        a,b,c,d=rectangles[2]
        local=[N.restrict_cell(f,a,b,c,d) for f in fields]
        local_parameters={**parameters,"duration":parameters["duration"]*(b-a),
                          "width":parameters["width"]*(d-c)}
        candidates.append(("restricted",local,local_parameters))
        for label,local_fields,local_parameters in candidates:
            old=call("old_hull",O.interval_policy_cell,*local_fields,**local_parameters)
            new=call("new_hull",N.interval_policy_cell,*local_fields,**local_parameters)
            check("hull_%s_%s"%(k,label),old["bounds"]==new["bounds"])
            scalar_comparisons+=8
            cell_records.append(dict(index=k,domain=label,old_bounds=old["bounds"],
                new_bounds=new["bounds"],equal=old["bounds"]==new["bounds"],
                candidate_branches=new["active_branches"],
                candidate_energy_vertex=new["energy_vertex_enclosed"]))
            if label=="base":
                check("active_branches_%s"%k,
                      new["active_branches"]==expected_active(p,parameters))
                active_seen.update(new["active_branches"])
                exlo,exhi=C._range(C._bernstein(ex))
                r=parameters["temperature"]/(4*parameters["diffusion"])
                low,high=parameters["policy_lower"],parameters["policy_upper"]
                vertex=low!=high and exlo<=-2*r*low and exhi>=-2*r*high
                check("energy_vertex_%s"%k,new["energy_vertex_enclosed"]==vertex)
                vertex_seen.add(vertex)
    check("all_four_control_regimes",active_seen=={"zero","plus_U","minus_U","interior"})
    check("both_energy_vertex_regimes",vertex_seen=={False,True})
    return dict(control_regimes=sorted(active_seen),energy_vertex_regimes=sorted(vertex_seen))

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(PROTOCOL["cpu_limit_seconds"],PROTOCOL["cpu_limit_seconds"]))
    started=time.perf_counter(); cpu_started=time.process_time()
    source=dict(files=[ident(P/name) for name in ["qualify_exact_reuse.py","REUSE_PROTOCOL.json",
        "reference_panel_support_v3.py","continuous_panel_support.py","exact_cell_bounds.py"]],
        python=sys.version)
    save("REUSE_SOURCE.json",source)
    errors=[]; regimes={}
    try:
        ids={f["name"]:f["git_blob"] for f in source["files"]}
        if ids["reference_panel_support_v3.py"]!=PROTOCOL["reference_support_blob"]:
            raise ValueError("frozen reference support identity mismatch")
        if ids["exact_cell_bounds.py"]!=PROTOCOL["common_exact_cell_blob"]:
            raise ValueError("frozen common cell identity mismatch")
        regimes=run()
        if len(checks)!=PROTOCOL["expected_checks"]:
            raise ArithmeticError("fixed equivalence-check count mismatch")
    except Exception:
        errors.append(traceback.format_exc())
    result=dict(protocol=PROTOCOL["id"],passed=not errors and all(c["passed"] for c in checks),
        executed_checks=len(checks),successful_checks=sum(c["passed"] for c in checks),
        exact_scalar_comparisons=scalar_comparisons,checks=checks,cell_records=cell_records,
        errors=errors,source=source,operation_cpu_seconds=cost,regimes=regimes,
        elapsed_seconds=time.perf_counter()-started,cpu_seconds=time.process_time()-cpu_started,
        scope="Finite exact old/new equality checks; no new PDE, policy or continuous-risk panel.")
    save("REUSE_RESULT.json",result)
    print(json.dumps({key:result[key] for key in ["passed","executed_checks","successful_checks",
        "exact_scalar_comparisons","operation_cpu_seconds","elapsed_seconds","cpu_seconds","errors"]}))
    return 0 if result["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
