"""Freeze dyadic editing of a positive spectral measure without a training set."""
import json
from itertools import accumulate,pairwise
from pathlib import Path
from fractions import Fraction as R
import importlib.util
import sys

import numpy as np

from ..temporal_hia_20261229.native import need,sha

Q=1<<42
N=151
OP=Path(__file__).with_name("edit.hepta")
PUB=Path(__file__).resolve().parents[3]/"research/hcsn_analytic_q42_20261229"
REV="47bb63e2d91d9511447086115368cbf6d1381b4c"
PIN="ba09dd085a3da3c56c46f263f457e4c8f1d604e96618ce1f39ca1f213ea5d1b9"
BANK="f8e90262a2460675dff4d9310c072baa9af0772aa1abfcd855082ca7ecc20d10"


def compile_source(root):
    p=root/"tools/hcsn/analytic_target_20261229"
    src=p/"compiler.py"
    raw=(p/"FROZEN_BANK.json").read_bytes()
    need(sha(src.read_bytes())==PIN and sha(raw)==BANK,"pinned source and bank")
    spec=importlib.util.spec_from_file_location("spectral_r2",src)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    rates,base,data=m.frozen_bank_from_bytes(raw)
    q=m.compile_target(rates,base)
    need(np.all(np.diff(rates)>0) and rates.shape==(N,) and q.metadata["fitting_calls"]==0,"geometry")
    return rates,base,q.weights,data["old_recorded_anchor_values"]


def nearest(v):
    a=list(accumulate(R(float(x))*Q for x in v))
    z=[round(t) for t in a[:-1]]+[Q]
    w=[b-c for c,b in pairwise([0]+z)]
    need(len(w)==N and min(w)>0 and sum(w)==Q,"positive simplex")
    radius=max(abs(t-j) for t,j in zip(a,z))
    need(radius==max([abs(t-round(t)) for t in a[:-1]]+[abs(Q-a[-1])]),"integer lower bound")
    need(radius<=R(1,2),"prefix")
    return w,str(radius)


def generate(root):
    rates,b,u,anchors=compile_source(root)
    w0,r0=nearest(b)
    w1,r1=nearest(u)
    shift=[y-x for x,y in zip(w0,w1)]
    lock=dict(revision=REV,compiler=PIN,bank=BANK,fraction_bits=42,source=sha(OP.read_bytes()),
              anchors=anchors,base=w0,coefficients=w1,delta=shift,radii=[r0,r1],
              edited=sum(x!=0 for x in shift),minimum=min(w1),seed=2026122942,
              dates="8192 random.Random draws 10**uniform(-16,16) in generation order",
              family=["0/8","1/8","2/8","3/8","4/8","5/8","6/8","7/8","8/8"])
    cases=[]
    for a,d,z in zip(w0,shift,w1):
        cases.append(dict(function="edit_mass",arguments=[a,Q+d],expected=dict(status="returned",values=[z])))
    for a,d in [(0,Q),(1,Q-1),(Q,Q+1),(2*Q,0),(0,0),(0,Q-1),(1,Q-2)]:
        outcome=dict(status="returned",values=[a+d-Q]) if a+d>=Q else dict(status="trapped")
        cases.append(dict(function="edit_mass",arguments=[a,d],expected=outcome))
    obj=dict(schema="hepta.hia.agent.objective.v1",metric="artifact_bytes",
             required_claims=["core_admission","behavior_equivalence","lowering_refinement","encoding_check"],
             allow_unchanged=True,min_improvement_ratio=0,require_net_benefit=False)
    cost=dict(schema="hepta.hia.agent.cost-policy.v1",expected_invocations="151",
              external_costs=dict(model_tokens=None,model_wall_ns=None,discovery_wall_ns=None),external_costs_complete=False)
    workload=dict(schema="hepta.hia.agent.workload.v1",cases=cases,warmup_iterations=0,repetitions=1)
    from hepta.hia_agent_assembly import assemble_program
    core=assemble_program(OP.read_bytes())
    lock["edit_core"]=core.sha256
    data={"LOCK":lock,"OBJECTIVE":obj,"COST":cost,"WORKLOAD":workload}
    return {**{k:(json.dumps(v,indent=2,allow_nan=False)+"\n").encode() for k,v in data.items()},
            "CORE":core.canonical_bytes}


if __name__=="__main__":
    dest=Path(sys.argv[2])
    dest.mkdir(parents=True,exist_ok=False)
    for key,data in generate(Path(sys.argv[1])).items():
        (dest/(key+".json")).write_bytes(data)
        print(key,len(data),sha(data))
