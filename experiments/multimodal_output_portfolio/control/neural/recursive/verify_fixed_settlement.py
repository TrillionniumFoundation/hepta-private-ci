#!/usr/bin/env python3
"""Synthetic semantic witnesses for the fixed-T diagnostic; no Torch/GPU."""
import argparse, ast, hashlib, itertools, json, pathlib, platform, sys, time
import numpy as np
parser=argparse.ArgumentParser()
parser.add_argument("--output",required=True)
args=parser.parse_args()
stage=pathlib.Path(__file__).resolve().parent
payload={"source":(stage/"analyze_fixed_settlement.py").read_text(),
         "protocol":(stage/"FIXED_SETTLEMENT_PROTOCOL.md").read_text()}
source=payload["source"]
namespace={"__name__":"fixed_settlement_synthetic","__file__":str(stage/"analyze_fixed_settlement.py")}
exec(compile(source,namespace["__file__"],"exec"),namespace)
raw=(stage/"run_recursive_neural.py").read_bytes()
assert hashlib.sha256(raw).hexdigest()==namespace["RUNNER_SHA"]
assert namespace["blob_sha"](stage/"FIXED_SETTLEMENT_PROTOCOL.md")==namespace["FIXED_PROTOCOL_BLOB"]
functions=[x for x in ast.parse(raw).body if isinstance(x,ast.FunctionDef) and x.name in ("ce","graph","solve")]
runner={"np":np,"itertools":itertools,"INITIAL":10368,"A":(3504,3504,3600,5328),"KAPPA":.01/18336,"PATHS":[()]+[(a,) for a in range(4)]+list(itertools.product(range(4),repeat=2))}
exec(compile(ast.Module(body=functions,type_ignores=[]),"frozen_runner_solver_only","exec"),runner)
nodes,children=runner["graph"]()
rng=np.random.default_rng(730141)
posterior=rng.dirichlet(np.ones(60),32)
checks=namespace["Checks"]()
cases,rows=0,[]
started=time.perf_counter()
for kind in ("zero_noise","random_coins","hidden_payoff_deterministic","constant_payoff"):
    utility=rng.uniform(.15,.9,(73,32,60)).astype(np.float32)
    sigma=.05
    if kind=="zero_noise":
        sigma=0.
        groups={};paths=[()]
        for i,node in enumerate(nodes):
            if i: paths.append(paths[node["parent"]]+(node["action"],))
            if paths[i] in groups: utility[i]=utility[groups[paths[i]]]
            else: groups[paths[i]]=i
    if kind=="hidden_payoff_deterministic":
        utility[:]=utility[:,:,:1]
    if kind=="constant_payoff":
        utility[:]=np.float32(.65)
        sigma=0.
    for profile,eta in namespace["PROFILES"].items():
        for budget in namespace["BUDGETS"]:
            original,summary=runner["solve"](utility,posterior,nodes,children,eta,budget)
            original.update(namespace["trace"](original["action"],utility,posterior,nodes,children,eta,budget,checks))
            reference=namespace["solve_contract"](utility,posterior,nodes,children,eta,budget,False,checks)
            for field in ("stop","value","open_values"):
                checks.close("frozen_original_"+field,reference[field],original[field])
            fixed=namespace["solve_contract"](utility,posterior,nodes,children,eta,budget,True,checks)
            comparison,extra=namespace["compare_contracts"](original,fixed,utility,posterior,nodes,children,eta,budget,sigma,checks)
            if kind=="hidden_payoff_deterministic":
                checks.close("known_payoff_settlement_invariance",fixed["value"],original["value"])
            if kind=="constant_payoff":
                checks.truth("constant_payoff_stop",bool(np.all(fixed["action"][0]==-1)))
                checks.close("constant_payoff_analytic",fixed["value"][0]-namespace["PRICE"]*namespace["INITIAL"],
                             np.full(32,float(np.float32(.65))-namespace["PRICE"]*namespace["INITIAL"]))
            rows.append(dict(kind=kind,profile=profile,budget=budget,**comparison["fixed_minus_immediate"]))
            cases+=1
# Analytic settlement-induced action change with no generation information.
utility=np.full((73,32,60),np.float32(.22),dtype=np.float32)
utility[0,:,:30]=0.;utility[0,:,30:]=1.
posterior=np.full((32,60),1/60)
eta=namespace["PROFILES"]["increasing"];budget=13872
original,_=runner["solve"](utility,posterior,nodes,children,eta,budget)
original.update(namespace["trace"](original["action"],utility,posterior,nodes,children,eta,budget,checks))
fixed=namespace["solve_contract"](utility,posterior,nodes,children,eta,budget,True,checks)
comparison,extra=namespace["compare_contracts"](original,fixed,utility,posterior,nodes,children,eta,budget,0.,checks)
checks.truth("analytic_original_stops",bool(np.all(original["action"][0]==-1)))
checks.truth("analytic_fixed_refines",bool(np.all(fixed["action"][0]==0)))
checks.close("analytic_immediate_root_ce",original["value"][0],
             np.full(32,-np.log((1+np.exp(-2))/2)/2))
checks.close("analytic_fixed_root_value",fixed["value"][0],
             np.full(32,float(np.float32(.22))-namespace["PRICE"]*namespace["ACTION"][0]))
cases+=1
report=dict(schema="fixed-settlement-synthetic-smoke-v1",complete=not checks.failures,
            scope="Synthetic numerical witnesses; not actual neural-output audit",
            source_sha256=hashlib.sha256(source.encode()).hexdigest(),source_bytes=len(source.encode()),
            protocol_sha256=hashlib.sha256(payload["protocol"].encode()).hexdigest(),
            protocol_bytes=len(payload["protocol"].encode()),protocol_git_blob=namespace["FIXED_PROTOCOL_BLOB"],
            runner_sha256=namespace["RUNNER_SHA"],python=platform.python_version(),numpy=np.__version__,
            cases=cases,groups=rows,analytic_settlement_action_change=comparison,
            check_counts=checks.counts,maximum_absolute_errors=checks.maximum_error,
            failures=checks.failures,seconds=time.perf_counter()-started)
p=pathlib.Path(args.output)
p.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
print(json.dumps(dict(complete=report["complete"],cases=cases,seconds=report["seconds"],
                     source_sha256=report["source_sha256"],source_bytes=report["source_bytes"],
                     protocol_sha256=report["protocol_sha256"],protocol_bytes=report["protocol_bytes"],
                     maximum_absolute_errors=checks.maximum_error,failures=checks.failures,
                     analytic_settlement_action_change=comparison,
                     receipt_path=str(p),receipt_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                     receipt_bytes=p.stat().st_size),allow_nan=False))
sys.exit(bool(checks.failures))
