"""Independent exact elimination on the 12 actual frozen-head 6x3 Jacobians."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time

BASE=Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCE=BASE/"native_same_cut_conditional_jacobian_v1/results/RESULT.json"
OUT=BASE/"native_same_cut_conditional_direction_certificates_root_v1"
PIN="cfae7476e026b4b5614e93d9088a901657791116ca73500b5173c7f55bccc844"
AXES=["conditional_post_cut_self","conditional_post_cut_cross","conditional_post_cut_log_rate"]
ROWS=["J","risk_0_0","risk_0_1","risk_1_0","risk_1_1","mesh"]
def save(name,body):
    path=OUT/name
    with path.open("xb") as f:
        if f.write(body)!=len(body): raise OSError("short write")
        f.flush();os.fsync(f.fileno())
    if path.read_bytes()!=body: raise OSError("changed output")
    return hashlib.sha256(body).hexdigest()
def encode(value):
    return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))
def word(s):
    if len(s)!=16:return None
    return F.from_float(struct.unpack("<d",bytes.fromhex(s))[0])
def independent_verify(rows,strict,cert):
    if cert["kind"]=="DIRECTION":
        d=list(map(F,cert["d"]));values=[dot(row,d) for row in rows]
        assert max(map(abs,d))==1 and all(v<0 if j in strict else v<=0 for j,v in enumerate(values))
        assert list(map(str,values))==cert["directional_derivatives"]
    else:
        assert cert["kind"]=="OBSTRUCTION"
        w={int(j):F(v) for j,v in cert["weights"].items()}
        assert w and all(v>0 and 0<=j<len(rows) for j,v in w.items()) and sum(v for j,v in w.items() if j in strict)==1
        assert all(sum(v*rows[j][k] for j,v in w.items())==0 for k in range(3))
def eliminate(rows,strict):
    # Each inequality stores its full actual nonnegative ancestry in original rows.
    n=len(rows); level=[(r,F(-1 if i in strict else 0),[F(int(i==j)) for j in range(n)]) for i,r in enumerate(rows)]
    levels=[];formed=0
    for dimension in (3,2,1):
        levels.append(level);pos=[t for t in level if t[0][-1]>0];neg=[t for t in level if t[0][-1]<0]
        nxt=[(a[:-1],b,w) for a,b,w in level if not a[-1]]
        for a,b,w in pos:
            for c,e,z in neg:
                s,t=-c[-1],a[-1]
                nxt.append(([s*x+t*y for x,y in zip(a[:-1],c[:-1],strict=True)],s*b+t*e,
                    [s*x+t*y for x,y in zip(w,z,strict=True)]))
                formed+=1
        # Equal left sides: the smaller right side implies the other inequality.
        keep={}
        for a,b,w in nxt:
            norm=next((abs(x) for x in a if x),F(1))
            key=tuple(x/norm for x in a);rhs=b/norm; w=[v/norm for v in w]
            if key not in keep or rhs<keep[key][0]:keep[key]=(rhs,w)
        level=[(list(a),b,w) for a,(b,w) in keep.items()]
    bad=next(((b,w) for a,b,w in level if b<0),None)
    if bad is not None:
        b,w=bad;mass=sum(w[i] for i in strict);assert mass==-b and mass>0
        cert={"kind":"OBSTRUCTION","weights":{str(i):str(v/mass) for i,v in enumerate(w) if v}}
    else:
        x=[]
        for layer in reversed(levels):
            lo,hi=None,None
            for a,b,_ in layer:
                rhs=b-dot(a[:-1],x);p=a[-1]
                if p>0:hi=rhs/p if hi is None else min(hi,rhs/p)
                elif p<0:lo=rhs/p if lo is None else max(lo,rhs/p)
                else: assert rhs>=0
            assert lo is None or hi is None or lo<=hi
            now=F(0)
            if lo is not None:now=max(now,lo)
            if hi is not None:now=min(now,hi)
            x.append(now)
        d=[v/max(map(abs,x)) for v in x]
        cert={"kind":"DIRECTION","d":list(map(str,d)),"directional_derivatives":[str(dot(row,d)) for row in rows]}
    independent_verify(rows,strict,cert)
    return cert,formed
def main():
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    source=SOURCE.read_bytes();assert len(source)==98011 and hashlib.sha256(source).hexdigest()==PIN
    value=json.loads(source);assert value["status"]=="FULL64_SAME_CUT_CONDITIONAL_JACOBIAN_RETURNED" and len(value["rows"])==12
    assert value["full64_old_center_bits_match"] and value["actual_same_cut_frame_head_join_passed"] and not value["full64_recurrent_column_fd_performed"]
    assert not value["adoption"] and value["diagnostic_forward_trajectories"]==24
    OUT.mkdir(mode=0o700)
    intent={"source":str(SOURCE),"source_sha256":PIN,"question":["J_strict_other_five_weak","all_six_strict"],
        "source_scope":"actual RESULT words, separate NPY join recorded independently",
        "method":"independent Fourier-Motzkin with exact rational ancestry and backsubstitution",
        "previous_method":"unit-cube face vertices and conic Caratheodory; methods need not select same witness",
        "new_forward":0,"new_fit":0,"adoption":False}
    save("INTENT.json",encode(intent))
    reports=[]; matrices=[]; total=0
    for item in value["rows"]:
        c=item["contraction"];assert c["axis_order"]==AXES and c["row_order"]==ROWS
        words=c["jacobian_fp64_le"];assert len(words)==6 and all(len(row)==3 for row in words)
        assert [[struct.pack("<d",v).hex() for v in row] for row in c["jacobian"]]==words
        matrix=[[word(x) for x in r] for r in words];matrices+=matrix
        result={}
        for label,strict in (("J_strict_other_five_weak",{0}),("all_six_strict",set(range(6)))):
            cert,formed=eliminate(matrix,strict);total+=formed
            permitted=[d for d in (-1,1) if all(d*r[2]<0 if i in strict else d*r[2]<=0 for i,r in enumerate(matrix))]
            result[label]={"certificate":cert,"pairs_formed":formed,"theta_only_signs":permitted}
        reports.append({"point":item["point"],"jacobian_fp64_le":words,"results":result})
    shared={}
    for label,strict in (("J_strict_other_five_weak",set(range(0,72,6))),("all_six_strict",set(range(72)))):
        # One actual local obstruction already implies the full 72-row obstruction.
        matches=[i for i,r in enumerate(reports) if r["results"][label]["certificate"]["kind"]=="OBSTRUCTION"]
        if matches:
            i=matches[0];w=reports[i]["results"][label]["certificate"]["weights"]
            cert={"kind":"OBSTRUCTION","weights":{str(6*i+int(k)):v for k,v in w.items()}}
            independent_verify(matrices,strict,cert)
            shared[label]={"certificate":cert,"lifted_from":reports[i]["point"],"all_72_original_rows_covered":True}
        else:
            shared[label]={"kind":"UNRESOLVED_NO_LOCAL_OBSTRUCTION","shared_certificate_asserted":False}
    result={**intent,"axes":AXES,"row_order":ROWS,"per_point":reports,"shared":shared,
        "pairs_formed":total,"system_outcomes":0,"finite_step_permitted":False,
        "wall_before_output_ns":time.perf_counter_ns()-start,"cpu_before_output_ns":time.process_time_ns()-cpu}
    body=encode(result);digest=save("CERTIFICATES.json",body)
    print(json.dumps({"path":str(OUT/"CERTIFICATES.json"),"bytes":len(body),"sha256":digest,
        "counts":{k:sum(r["results"][k]["certificate"]["kind"]=="DIRECTION" for r in reports) for k in shared},
        "all_12_single_axis_blocked":all(not r["results"]["J_strict_other_five_weak"]["theta_only_signs"] for r in reports),
        "shared":{k:v.get("certificate",{}).get("kind") for k,v in shared.items()},"pairs_formed":total,
        "wall_ns":time.perf_counter_ns()-start,"cpu_ns":time.process_time_ns()-cpu,"scientific_n":0,"adoption":False}))
if __name__=="__main__":main()
