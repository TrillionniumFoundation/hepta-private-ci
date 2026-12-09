"""Certify the real continual-software arithmetic expressions for every integer input."""
import argparse
import ast
from dataclasses import dataclass
import json
import math
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_software_credit import canonical,cost,difference,put,sha

@dataclass(frozen=True)
class LinearResidues:
    # For x = period*k + r, this expression equals slope[r]*k + bias[r].
    slope: tuple
    bias: tuple
    @property
    def period(self):return len(self.slope)
    def lift(self,period):
        if period%self.period or period>100000:raise ValueError("bounded common period required")
        m=period//self.period
        return LinearResidues(tuple(self.slope[i%self.period]*m for i in range(period)),
               tuple(self.slope[i%self.period]*(i//self.period)+self.bias[i%self.period] for i in range(period)))
    def constant(self):
        return self.bias[0] if not any(self.slope) and all(x==self.bias[0] for x in self.bias) else None
    def scale(self,m):
        return LinearResidues(tuple(s*m for s in self.slope),tuple(b*m for b in self.bias))
    def plus(self,other,sign=1):
        p=math.lcm(self.period,other.period)
        a,b=self.lift(p),other.lift(p)
        return LinearResidues(tuple(x+sign*y for x,y in zip(a.slope,b.slope)),tuple(x+sign*y for x,y in zip(a.bias,b.bias)))
    def quotient(self,divisor,remainder):
        if divisor is None or divisor<=0:raise ValueError("strictly positive constant divisor")
        m=divisor//math.gcd(divisor,*self.slope)
        a=self.lift(self.period*m)
        assert all(s%divisor==0 for s in a.slope)
        return LinearResidues(tuple(0 if remainder else s//divisor for s in a.slope),
                              tuple(b%divisor if remainder else b//divisor for b in a.bias))
    def value(self,x):
        k,r=divmod(x,self.period)
        return self.slope[r]*k+self.bias[r]

def analyze(expr):
    if isinstance(expr,ast.Name):return LinearResidues((1,),(0,))
    if isinstance(expr,ast.Constant) and type(expr.value) is int:return LinearResidues((0,),(expr.value,))
    if isinstance(expr,ast.UnaryOp) and isinstance(expr.op,(ast.UAdd,ast.USub)):
        return analyze(expr.operand).scale(-1 if isinstance(expr.op,ast.USub) else 1)
    if not isinstance(expr,ast.BinOp):raise ValueError("outside proved arithmetic grammar")
    a,b=analyze(expr.left),analyze(expr.right)
    if isinstance(expr.op,ast.Add):return a.plus(b)
    if isinstance(expr.op,ast.Sub):return a.plus(b,-1)
    if isinstance(expr.op,ast.Mult):
        if a.constant() is not None:return b.scale(a.constant())
        if b.constant() is not None:return a.scale(b.constant())
    if isinstance(expr.op,(ast.FloorDiv,ast.Mod)):return a.quotient(b.constant(),isinstance(expr.op,ast.Mod))
    raise ValueError("nonlinear or unproved operation")

def judge(view,policy):
    contract=policy.public_contract(view);_,expr=policy.expression(view)
    a=analyze(expr);m=contract["divisor"]
    if contract["family"]=="ceil_div":
        standard=LinearResidues((1,)*m,tuple((r+m-1)//m for r in range(m)))
    else:
        standard=LinearResidues((0,)*m,tuple((r+contract["offset"])%m for r in range(m)))
    delta=a.plus(standard,-1)
    witness=None
    for r,(s,b) in enumerate(zip(delta.slope,delta.bias,strict=True)):
        if b or s:
            witness=r if b else delta.period+r
            break
    if witness is not None:assert a.value(witness)!=standard.value(witness)
    return a,standard,{"public_contract":contract,"period":delta.period,"difference_slopes":delta.slope,
              "difference_intercepts":delta.bias,"equal_for_every_integer":witness is None,"counterexample":witness}

def main(repo,work):
    sys.path.insert(0,str(repo))
    from experiments.verification_cell_verify1 import continual_software_policy as policy,model_protocol as mp,software_tasks as tasks
    root=repo/"qualification/cell-continuation-20261208/continual-software-dev-v1/execution-v1"
    plan_raw=(root/"PLAN.json").read_bytes();plan=json.loads(plan_raw)
    assert plan["protocol_sha256"]=="aa234ced15bfc79d3378bb1cb13133708c7a8d7aa685d392a8a418fac0b98969"
    start=cost();rows=[];cases=[];exact_time=0;count=0
    for task in plan["protocol"]["tasks"]:
        stage=[]
        for idx,item in enumerate(task["public"]["candidates"]):
            before=time.perf_counter_ns();a,std,cert=judge(item["view"],policy);exact_time+=time.perf_counter_ns()-before
            xvals=[-10**45-5,-1000000007,-2,-1,0,1,2,10**40+3]
            if cert["counterexample"] is not None:xvals.append(cert["counterexample"])
            count+=len(xvals)
            cases.append({"task":task["task_id"],"index":idx,"source":item["view"]["source"],"args":xvals,
                       "computed":[a.value(x) for x in xvals],"public_reference":[std.value(x) for x in xvals]})
            stage.append(cert)
        rows.append({"task":task["task_id"],"candidates":stage,"certified_correct_indices":[i for i,r in enumerate(stage) if r["equal_for_every_integer"]]})
    seal=put(work/"ALL-INTEGER-PROOFS.json",{"plan_sha256":sha(plan_raw),"rows":rows,"cross_check_cases":cases,"source_sha256":sha(Path(__file__).read_bytes()),"new_processes_so_far":0})
    observations=[]
    for c in cases:
        data={"source":c["source"],"inputs":[[x] for x in c["args"]]}
        cp=subprocess.run([sys.executable,"-I","-S","-c",tasks.CHILD],input=mp.canonical(data),text=True,capture_output=True,timeout=3)
        assert cp.returncode==0
        actual=json.loads(cp.stdout);assert actual==[{"value":v} for v in c["computed"]]
        observations.append({"task":c["task"],"index":c["index"],"stdout":cp.stdout,"stderr":cp.stderr,"returncode":cp.returncode})
    raw=put(work/"ALL-INTEGER-CHILD-OBSERVATIONS.json",{"proof_prior":seal,"runs":observations})
    result={"tasks":len(rows),"correct_candidates":sum(len(r["certified_correct_indices"]) for r in rows),
            "wrong_candidates":sum(v["counterexample"] is not None for r in rows for v in r["candidates"]),
            "unique_correct_for_every_integer":sum(len(r["certified_correct_indices"])==1 for r in rows),
            "independent_executable_checks":count,"new_processes":len(cases),"observations_sha256":raw,"proof_sha256":seal,
            "maximum_common_period":max(v["period"] for r in rows for v in r["candidates"]),
            "measured_certification_wall_ns":exact_time,"whole_cost":difference(start),"new_independent_tasks":0,
            "scope":"Two original public contracts on the actual fixed program cohort, mathematical integers, Euclidean // and %, only grammatically supported expressions."}
    print(json.dumps({"sha256":put(work/"ALL-INTEGER-RESULT.json",result),**result}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--repo",type=Path,required=True);p.add_argument("--work",type=Path,required=True)
    a=p.parse_args();main(a.repo.resolve(),a.work)
