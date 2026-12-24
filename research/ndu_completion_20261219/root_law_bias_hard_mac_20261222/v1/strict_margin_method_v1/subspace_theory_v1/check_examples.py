"""Frozen finite rational examples only; never imports the model or real seed data."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import sys
import time
import traceback
from fractions import Fraction as F

BASE=Path("/home/qian-qi/.cache/ndu-strict-margin-subspace-theory-282018167c22-v1/source_v1")
START=time.monotonic()
BITS,CHECK_CAP=256,100000

def need(ok,code):
    if not ok:raise ValueError(code)

def deadline():
    need(time.monotonic()-START<20,"finite_algebra_wall_cap")

def identity(path):
    deadline();path=Path(path)
    need(path.resolve(strict=True)==path and path.is_file() and not path.is_symlink()
         and path.stat().st_nlink==1,"ordinary_pinned_file")
    digest=hashlib.sha256();count=0
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""):
            deadline();digest.update(block);count+=len(block)
    return dict(bytes=count,sha256=digest.hexdigest())

def read_json(path,expected):
    observed=identity(path)
    need(observed==expected and observed["bytes"]<=65536,"bounded_pinned_JSON")
    raw=Path(path).read_bytes()
    need(len(raw)==observed["bytes"] and hashlib.sha256(raw).hexdigest()==observed["sha256"]
         and identity(path)==observed,"complete_JSON_readback")
    return json.loads(raw)

class Exact:
    def __init__(self):self.attempted=self.returned=self.bits=0
    def checked(self,value):
        need(self.attempted<CHECK_CAP,"finite_fraction_check_cap");self.attempted+=1
        deadline();need(type(value) is F,"exact_Fraction")
        self.bits=max(self.bits,abs(value.numerator).bit_length(),value.denominator.bit_length())
        need(self.bits<=BITS,"finite_fraction_bit_cap");self.returned+=1
        return value
    def number(self,text):
        need(type(text) is str and len(text)<=32,"small_declared_rational")
        return self.checked(F(text))
    def add(self,a,b):return self.checked(a+b)
    def mul(self,a,b):return self.checked(a*b)
    def div(self,a,b):return self.checked(a/b)
    def total(self,values):
        out=self.checked(F(0))
        for value in values:out=self.add(out,value)
        return out
    def dot(self,a,b):return self.total(self.mul(x,y) for x,y in zip(a,b,strict=True))
    def report(self):
        return dict(checked_attempted=self.attempted,checked_returned=self.returned,
            maximum_fraction_bits=self.bits,fraction_bit_cap=BITS,checked_value_cap=CHECK_CAP,
            scope="Explicit add/mul/div/parsed Fraction returns; sign/abs/copies/literal constants bounded structurally, not counted; not all CPU.")

def vertices(A,q,counts):
    E=[[F(1)]*4]+[list(column) for column in zip(*A,strict=True)]
    target=[F(1)]+[F(0)]*(len(E)-1);found=set()
    for size in range(1,5):
        for support in itertools.combinations(range(4),size):
            deadline();counts["supports_attempted"]+=1
            augmented=[[row[j] for j in support]+[rhs] for row,rhs in zip(E,target,strict=True)]
            independent=True
            for column in range(size):
                pivot=next((r for r in range(column,len(E)) if augmented[r][column]),None)
                if pivot is None:independent=False;break
                augmented[column],augmented[pivot]=augmented[pivot],augmented[column]
                divisor=augmented[column][column]
                augmented[column]=[q.div(x,divisor) for x in augmented[column]]
                for r in range(len(E)):
                    if r==column:continue
                    scale=augmented[r][column]
                    augmented[r]=[q.add(x,-q.mul(scale,y))
                                  for x,y in zip(augmented[r],augmented[column],strict=True)]
            if not independent:continue
            if any(all(x==0 for x in row[:-1]) and row[-1]!=0 for row in augmented):continue
            solution=[F(0)]*4
            for column,index in enumerate(support):solution[index]=augmented[column][-1]
            if not all(x>=0 for x in solution):continue
            need(q.total(solution)==1 and all(q.dot(row,solution)==rhs
                 for row,rhs in zip(E,target,strict=True)),"independent_full_dual_equations")
            found.add(tuple(solution));counts["feasible_supports"]+=1
    return sorted(found)

def matrix_case(case,q,counts):
    A=tuple(tuple(q.number(x) for x in row) for row in case["A"])
    need(len(A)==4 and len(A[0]) in (1,2) and all(len(row)==len(A[0]) for row in A),"fixed_small_matrix")
    width=len(A[0]);u=tuple(q.number(x) for x in case["u"])
    lam=tuple(q.number(x) for x in case["lambda"]);value=q.number(case["value"])
    lower=tuple(q.number(x) for x in case.get("lower",["-1"]*width))
    upper=tuple(q.number(x) for x in case.get("upper",["1"]*width))
    need(len(u)==len(lower)==len(upper)==width and len(lam)==4
         and all(lo<=x<=hi for lo,x,hi in zip(lower,u,upper,strict=True))
         and all(x>=0 for x in lam) and q.total(lam)==1,"declared_primal_and_dual_feasible")
    gains=tuple(q.dot(row,u) for row in A)
    combined=tuple(q.dot(lam,column) for column in zip(*A,strict=True))
    bound=q.total(max(q.mul(lo,x),q.mul(hi,x)) for lo,hi,x in zip(lower,upper,combined,strict=True))
    need(min(gains)==value==bound,"exact_fixed_primal_dual_optimum")
    zeros=vertices(A,q,counts);symmetric=all(lo==-1 and hi==1 for lo,hi in zip(lower,upper,strict=True))
    if symmetric:need(bool(zeros)==(value==0),"common_zero_dual_iff_zero_symmetric_margin")
    else:need(case["name"]=="one_sided_new" and value==0 and not zeros,"one_sided_support_counterexample")
    root=None
    if "root_status" in case:
        root=max(row[0] for row in zeros) if zeros else F(0)
        if case["root_status"]=="zero":need(root>0,"positive_root_weight_blocks_root_direction")
        else:
            direction=tuple(q.number(x) for x in case["root_direction"])
            need(root==0 and all(abs(x)<=1 for x in direction)
                 and q.dot(A[0],direction)>0 and all(q.dot(row,direction)>=0 for row in A[1:]),
                 "root_primary_positive_despite_zero_strict_margin")
    return dict(name=case["name"],value=str(value),primal_gains=list(map(str,gains)),
        dual_combined=list(map(str,combined)),dual_upper=str(bound),
        common_zero_vertices=[list(map(str,row)) for row in zeros],
        maximum_root_weight=None if root is None else str(root)),A,zeros

def extra_examples(A,zero_vertices,q):
    old=A["old_bias"];v=tuple(map(F,("1","1","-2","-2")))
    responses=sorted(q.dot(row,v) for row in zero_vertices["old_bias"])
    need(responses==[F(-2),F(-1,2),F(-1,2),F(1)] and all(x!=0 for x in responses),"all_old_vertex_responses_nonzero")
    mixture=tuple(map(F,("1/3","1/3","1/6","1/6")))
    need(q.total(mixture)==1 and q.dot(mixture,v)==0
         and all(q.dot(mixture,column)==0 for column in zip(*old,strict=True)),"convex_mixture_survives")
    row=(F(2),F(1));u=(F(1),F(1));scale=q.div(q.dot(row,u),q.dot(row,row))
    projected=tuple(q.mul(scale,x) for x in row)
    need(projected==(F(6,5),F(3,5)) and q.dot(row,u)==q.dot(row,projected)
         and max(map(abs,projected))>1,"row_projection_does_not_preserve_box")
    jacobian=(F(1),F(-1));pulled=tuple((q.dot(row,jacobian),) for row in A["independent_latents"])
    need(pulled==old,"shared_encoder_pullback_is_old_zero_margin")
    direction=(F(1,32),F(1,16));actual=(F(0),F(1,16))
    g,g2=(F(2),F(0)),(F(0),F(1))
    need(q.dot(g,direction)==q.dot(g2,direction)==F(1,16)
         and q.dot(g,actual)==0 and q.dot(g2,actual)==F(1,16),"directional_response_does_not_determine_actual_projection")
    return [dict(name="nonzero_vertex_responses_with_zero_convex_mixture",responses=list(map(str,responses))),
        dict(name="row_space_projection_can_leave_infinity_box",projection=list(map(str,projected))),
        dict(name="shared_encoder_pullback_not_independent_latent_controls",physical_rows=[[str(x) for x in row] for row in pulled]),
        dict(name="off_subspace_reference_derivative_ambiguity",host_RN_even_executed=False,
             scope="Exact rational derivative ambiguity for the hand-derived RN-even displacement in THEORY section 9.")]

def main():
    cpu=time.process_time_ns();q=Exact();counts=dict(supports_attempted=0,feasible_supports=0)
    completed=[];extra=[];before=runtime=None;failure=None
    try:
        need(__debug__ and sys.flags.optimize==0 and sys.flags.isolated==sys.flags.no_site==1
             and sys.flags.dont_write_bytecode==1,"fixed_isolated_interpreter")
        need(len(sys.argv)==2 and len(sys.argv[1])==64 and all(x in "0123456789abcdef" for x in sys.argv[1]),
             "one_actual_source_manifest_sha")
        need(Path(__file__).resolve()==BASE/"check_examples.py"
             and not any(os.environ.get(k) for k in ("LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH")),
             "same_script_and_no_unregistered_loader_environment")
        manifest_pin=identity(BASE/"SOURCE_MANIFEST.json")
        need(manifest_pin["sha256"]==sys.argv[1],"actual_frozen_source_manifest")
        manifest=read_json(BASE/"SOURCE_MANIFEST.json",manifest_pin)
        before={name:identity(BASE/name) for name in manifest["files"]}
        need(before==manifest["files"] and {str(p.relative_to(BASE)) for p in BASE.rglob("*") if p.is_file()}
             ==set(before)|{"SOURCE_MANIFEST.json"},"closed_source_inventory")
        bindings=read_json(BASE/"RUNTIME_BINDINGS.json",before["RUNTIME_BINDINGS.json"])
        runtime={path:identity(path) for path in bindings["files"]}
        need(runtime==bindings["files"] and str(Path(sys.executable).resolve())==bindings["interpreter"],
             "same_fixed_stdlib_runtime")
        plan=read_json(BASE/"CASES.json",before["CASES.json"])
        need(plan["schema"]=="hepta.subspace-extension.fixed-algebra-plan.v1"
             and plan["not_real_seed_inputs"] is True and len(plan["matrix_profiles"])==12,"fixed_finite_plan")
        matrices={};zeros={}
        for case in plan["matrix_profiles"]:
            record,A,dual=matrix_case(case,q,counts);completed.append(record)
            matrices[case["name"]]=A;zeros[case["name"]]=dual
        extra=extra_examples(matrices,zeros,q)
        need([x["name"] for x in extra]==plan["extra_checks"] and counts["supports_attempted"]==180,
             "complete_predeclared_profiles_and_identity_checks")
        need({name:identity(BASE/name) for name in before}==before
             and identity(BASE/"SOURCE_MANIFEST.json")==manifest_pin
             and {path:identity(path) for path in runtime}==runtime
             and {str(p.relative_to(BASE)) for p in BASE.rglob("*") if p.is_file()}
                 ==set(before)|{"SOURCE_MANIFEST.json"},"source_and_runtime_unchanged")
        deadline()
    except BaseException as error:
        failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    report=dict(schema="hepta.subspace-extension.fixed-algebra-result.v1",passed=failure is None,
        failure=failure,completed_profiles=completed,extra_checks=extra,enumeration=counts,fractions=q.report(),
        source=before,runtime_files=None if runtime is None else len(runtime),
        wall_through_checks_seconds=time.monotonic()-START,cpu_through_checks_ns=time.process_time_ns()-cpu,
        new_real_seed_LPs=0,new_gradients=0,new_Hessians=0,new_models=0,new_endpoints=0,
        scope="Only predeclared small rational matrices and identities; no actual expanded parameter experiment.")
    raw=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    need(len(raw.encode())<=1048576,"bounded_algebra_result")
    if failure is None:deadline()
    print(raw,flush=True)
    if failure is None:deadline()
    return 0 if failure is None else 1

if __name__=="__main__":raise SystemExit(main())
