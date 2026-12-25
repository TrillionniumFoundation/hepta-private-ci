"""Finite synthetic state fixtures; no Torch/NumPy, old evidence or model is read."""
import ast
import copy
import json
from pathlib import Path
from types import SimpleNamespace as NS
from fractions import Fraction as F
from backtrack_math import need, SEEDS
from baseline_saved import encoded, pin
from e96_work import Work as OldWork
from backtrack_work import Work as PhysicalWork, UNIT
from staged_work import CE_CAPACITY
from state_cases import slots, decision, summary, fill_work
from robust_search import Search
from robust_decision import combine
from saved_error_budget import Work as Arithmetic, record
from saved_error_math import robust

OLD_SLOTS = tuple((s, k) for k in range(3) for s in SEEDS) + ((8207, 3),)


def extract(path, names, namespace):
    raw = path.read_bytes()
    tree = ast.parse(raw, filename=str(path))
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))
             and n.name in names]
    need({n.name for n in nodes} == set(names) and len(nodes) == len(names),
         "exact_complete_frozen_definitions")
    result = dict(namespace, __name__="finite_robust_fixture", __file__=str(path))
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), result)
    return result


def rejection(action, message):
    try:
        action()
    except ValueError as error:
        need(str(error) == message, "exact_new_boundary_error:" + str(error))
        return dict(type="ValueError", message=str(error))
    raise ValueError("expected_new_boundary_rejection_missing")


def certificate(kind="accept"):
    hard = {n: dict(nonincrease=True) for n in ("negative_quality_delta", "pixel_delta", "MAC_delta")}
    root, status = dict(strict=True), "certified_strict"
    if kind == "pixel":
        hard["pixel_delta"]["nonincrease"] = False
    if kind == "skip":
        hard["MAC_delta"]["nonincrease"] = False
        root, status = None, "not_evaluated"
    if kind == "unknown":
        root, status = dict(strict=None), "unresolved_enclosure"
    return dict(epsilon=[1,512], eta=5, context_count=512,
        context_set="(511/512)*uniform_512+(1/512)*simplex_512", TV_ball_substitution=False,
        hard=hard, root=root, root_status=status, new_exp_log_calls=0,
        all_four_conditions=False if kind in ("pixel","skip") else None if kind=="unknown" else True)


def fixture_search(new_slots=None):
    schedule = {s: list(range(8)) for s in SEEDS}
    if new_slots is not None:
        schedule = {s: [k for seed,k in OLD_SLOTS if seed==s] +
                    [k for seed,k in new_slots if seed==s] for s in SEEDS}
    table = slots(schedule)
    retained = {}
    for key in OLD_SLOTS:
        s,k=key
        retained[key]=dict(seed=s,k=k,proposal=table[s][k],decision=decision(True),
            certificate=certificate("pixel"),complete=True,restored=True,evidence_closed=True,
            source=dict(synthetic_closed_old=True))
    return table, retained, Search(table,retained)


def work_class(root):
    return extract(root/"source/robust_work.py", {"Work"},
        dict(OriginalWork=OldWork,PhysicalWork=PhysicalWork,UNIT=UNIT,
             CE_CAPACITY=CE_CAPACITY,Arithmetic=Arithmetic,need=need))["Work"]


def schedule(root, checkpoint, accepts=(), new_slots=None):
    table,retained,search=fixture_search(new_slots)
    work=work_class(root)(checkpoint)
    visited=[]
    while True:
        checkpoint()
        p=search.next()
        if p is None: break
        key=(p["seed"],p["k"])
        need(key not in OLD_SLOTS,"fixture_never_replays_old")
        search.launched()
        fill_work(work,*key,True,True)
        search.complete(decision(True),True,True,certificate("accept" if key in accepts else "pixel"))
        visited.append(key)
    result=search.report()
    work.check(len(visited))
    need(result["retained_trials"]==10 and result["complete"] is True
         and work.origin_seeds==set(),"retained_ten_and_no_physical_origin")
    return result,work.report(),visited


def exact_certificate(checkpoint, pixel=None, moments="half"):
    signed={n:[F(0)]*512 for n in ("negative_quality_delta","pixel_delta","MAC_delta")}
    if pixel is not None: signed["pixel_delta"]=list(pixel)
    data=None
    if moments is not None:
        data=[dict(baseline=(2,2),candidate=(1,1)) for unused in range(512)]
        if moments=="paired":
            data=[dict(baseline=(v,v),candidate=(v//2,v//2))
                  for v in [2,200]+[20]*510]
        if moments=="unknown":
            data=[dict(baseline=(2,2),candidate=(1,3)) for unused in range(512)]
    w=Arithmetic(checkpoint)
    return robust(data,signed,w),w.report()


def state_fixture(root,checkpoint):
    rng=frozenset(("python_rng","numpy_rng","torch_cpu_rng"))
    fields=rng|{"model","numpy_error_mode","torch_default_dtype","torch_grad_enabled",
        "inference_mode","threads","interop_threads","deterministic_algorithms",
        "deterministic_warn_only","cpu_autocast","linear_instance_override"}
    all_values={n: bytes([i]) for i,n in enumerate(["p"+str(i) for i in range(18)]+
                                                ["b"+str(i) for i in range(3)])}
    def value(payload):
        return NS(device=NS(type="cpu"),dtype="f64",payload=payload)
    class Model:
        def __init__(self):
            self.values={n:value(v) for n,v in all_values.items()}
            self.extra=False
        def named_parameters(self):
            return [(n,v) for n,v in self.values.items() if n.startswith("p")]
        def named_buffers(self):
            return [(n,v) for n,v in self.values.items() if n.startswith("b")]
        def state_dict(self):
            result=dict(self.values)
            if self.extra: result["unbound"]=value(b"x")
            return result
    models={s:Model() for s in SEEDS}
    originals={s:dict(synthetic_model=s) for s in SEEDS}
    current={s:dict(model=originals[s],python_rng="current-p",numpy_rng="current-n",
        torch_cpu_rng="current-t",numpy_error_mode={},torch_default_dtype="float64",
        torch_grad_enabled=True,inference_mode=False,threads=1,interop_threads=1,
        deterministic_algorithms=False,deterministic_warn_only=False,
        cpu_autocast=False,linear_instance_override=False) for s in SEEDS}
    historical={str(s):dict(v,python_rng="old-p",numpy_rng="old-n",torch_cpu_rng="old-t")
                for s,v in current.items()}
    class Fixed:
        def __init__(self,models,originals):
            self.references=copy.deepcopy(current)
        def check(self,seed,model):
            checkpoint()
            return pin(encoded(current[seed]))
    torch=NS(float64="f64",isfinite=lambda v:NS(all=lambda:True),nn=NS(functional=object()))
    namespace=dict(FixedState=Fixed,encoded=encoded,pin=pin,raw=lambda v:v.payload,
        torch=torch,need=need,RNG=rng,STATE_FIELDS=fields,Path=Path)
    ns=extract(root/"source/closed_origin_state.py",
               {"semantic_projection","source_closure","CrossRunState"},namespace)
    return ns,models,originals,historical,current,torch


def source_fixture(root,ns,torch):
    plan=json.loads((root/"HISTORY_INPUTS.json").read_bytes())
    files=plan["deterministic_dependencies"]
    originals={name:(root/name).read_bytes() for name in files}
    need(all(pin(raw)==files[name] for name,raw in originals.items()),"fixture_uses_real_source_bytes")
    modules={Path(name).stem:NS(__file__=str(root/name)) for name in files}
    for module,attrs in {
        "row_ops":["draft_row","finite","choose_token","actor_row","advance_row","terminal"],
        "directed_path":["compile_node","compile_positive_midpoint","reference_node"],
        "positive_midpoint":["compile_positive_midpoint"],"exact_law":["reference_node"],
        "forward_ledger":["finite","Ledger"],"model":["JointLowCost"]}.items():
        for attr in attrs: setattr(modules[module],attr,object())
    modules["endpoint_row"].draft_row=modules["row_ops"].draft_row
    modules["endpoint_row"].compile_node=modules["directed_path"].compile_node
    modules["directed_path"].compile_positive_midpoint=modules["positive_midpoint"].compile_positive_midpoint
    modules["directed_path"].reference_node=modules["exact_law"].reference_node
    modules["row_ops"].finite=modules["forward_ledger"].finite
    modules["pinned_inputs"].JointLowCost=modules["model"].JointLowCost
    modules["endpoint_row"].Ledger=modules["forward_ledger"].Ledger
    for attr in ("choose_token","actor_row","advance_row","terminal"):
        setattr(modules["endpoint_row"],attr,getattr(modules["row_ops"],attr))
    modules["model"].F=torch.nn.functional
    ns["source_closure"].__globals__["sys"]=NS(modules=modules)
    class Reads:
        def __init__(self): self.calls=0;self.change=False
        def read(self,path,expected,limit):
            self.calls+=1
            name=str(path.relative_to(root));raw=originals[name]
            if self.change and self.calls==2: raw+=b"x"
            return raw,pin(raw)
    return files,modules,Reads()


def parent_robust_case(root,checkpoint):
    from robust_saved_rows import Checker
    before={n:F(1) for n in ("quality","pixel_error","macs")}
    after=dict(before,quality=F(2))
    grids={"baseline":dict(lo=str(2<<160),hi=str(2<<160),denominator_power=160),
           "candidate":dict(lo=str(1<<160),hi=str(1<<160),denominator_power=160)}
    class Original:
        def __init__(self,seed,work): self.rows=0
        def add(self,index,identifier,arrays,metrics,pair):
            need(index==self.rows,"synthetic_original_row_order")
            self.rows+=1
        def _ce_row(self,index,output,checkpoint):
            return {r:NS(record=lambda v=v:dict(v)) for r,v in grids.items()},None,None
        def finish(self,output,checkpoint):
            for i in range(512): self._ce_row(i,output,checkpoint)
            return dict(CE_evaluation_status="evaluated")
    cls=extract(root/"source/robust_staged_root.py",{"StagedAcceptance"},
        dict(OriginalAcceptance=Original,robust=robust,need=need,
             SIGNS=("negative_quality_delta","pixel_delta","MAC_delta")))["StagedAcceptance"]
    child_work=NS(robust_arithmetic=Arithmetic(checkpoint))
    child=cls(7103,child_work)
    parent=Checker(NS(need=need,checkpoint=checkpoint),
                   (lambda boot,v:F(int(v["numerator_hex"],16),int(v["denominator_hex"],16)),))
    for i in range(512):
        checkpoint()
        child.add(i,i,None,dict(baseline=dict(means=before),candidate=dict(means=after)),None)
        row=dict(input_index=i,endpoints={r:dict(metrics=dict(expected={n:record(v) for n,v in m.items()}))
                                         for r,m in (("baseline",before),("candidate",after))})
        parent.collect("7103/k3/TRACE_000.jsonl.gz",row)
    result=child.finish(None,checkpoint)
    for i in range(512):
        parent.collect("7103/k3/CE_TRACE_000.jsonl.gz",dict(input_index=i,
            endpoints={r:dict(root_mixture_row_moment=v) for r,v in grids.items()}))
    trial=dict(seed=7103,k=3,summary=result,decision=decision(True))
    wanted=combine(trial["decision"],result["robust_fixed_epsilon"])
    helper=NS(read_json=lambda path:wanted)
    observed=parent.finish_trial(trial,Path("/synthetic-new"),helper)
    report=parent.finish(dict(trials=[trial],actual_work=dict(robust_arithmetic=child_work.robust_arithmetic.report())))
    need(observed==wanted and wanted["accepted"] is True and report["complete"] is True
         and report["saved_fraction_parse_attempts"]==report["saved_fraction_parse_returns"]==3072,
         "actual_new_child_adapter_and_parent_same_arithmetic")
    return dict(decision=wanted,arithmetic=report["arithmetic"],parent_fraction_parses=3072,
        original_physical_checker_executed=False,synthetic_original_CE_return_only=True)
