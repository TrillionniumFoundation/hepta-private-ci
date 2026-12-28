"""Import real artifacts from both runtimes, preserving their authored identities."""

import argparse
import copy
import hashlib
import importlib
import json
from pathlib import Path
import platform
import sys
from types import MappingProxyType

import numpy as np


def require(condition,message):
    if not condition:
        raise AssertionError(message)


def qualify(args):
    sys.path.insert(0,str(Path(args.repo).resolve()))
    prefix="tools.hcsn.direct_programmed_stem_20261227.r2"
    p=importlib.import_module(prefix+".provider")
    pw=importlib.import_module(prefix+".knowledge.portability.portable_weights")
    require(hashlib.sha256(Path(p.__file__).read_bytes()).hexdigest()==
            "dd5e42c8bc8e80b1ec554665682359755dc480c79bbc55442da725f55d453109",
            "frozen v1 provider source changed")
    fc,dynamics,bp=pw.fc,pw.dynamics,pw.bp
    inputs=json.loads(Path(args.skill_pair).read_text())
    snapshots={"local":json.loads(Path(args.budget_local).read_text()),
               "pocket4":json.loads(Path(args.budget_pocket4).read_text())}
    output=Path(args.out).resolve()
    output.mkdir(parents=True,exist_ok=False)
    results={"skill":{},"budget":{}}
    rejected=[]
    strict_rejections=0
    for label,payload in inputs.items():
        strict={"accepted":True}
        try:
            p.restore_skill(payload)
        except ValueError as error:
            strict=dict(accepted=False,error=str(error))
            strict_rejections+=1
        skill,report=pw.restore_skill(payload,expected_identity=payload["model_digest"])
        require(skill.model_digest==payload["model_digest"],"authored skill identity changed")
        for key,array in fc.numeric_tables(skill.generation).items():
            raw=payload["tables"][key]
            expected=np.array(raw["values"],dtype=raw["dtype"]).reshape(raw["shape"])
            require(array.tobytes()==expected.tobytes(),"restoration replaced authored table bytes")
        scope="portable-qualification"
        session=dynamics.start_session(skill,.4,scope)
        session.observe("hold","active")
        session.observe("emit","quiet")
        checkpoint=session.snapshot()
        resumed=dynamics.restore_session(skill,json.loads(json.dumps(checkpoint)),scope)
        for action,observation in [("hold","quiet"),("emit","active")]:
            session.observe(action,observation)
            resumed.observe(action,observation)
        require(session.snapshot()==resumed.snapshot(),"loaded artifact continuation diverged")
        bundle=p.bundle_identity(p.knowledge.build_default_bank(),skill)
        results["skill"][label]=dict(strict_restore=strict,validation_report=report,
                                     bundle_identity=bundle,checkpoint=checkpoint,
                                     continuation=resumed.snapshot(),decision=resumed.decide())
        try:
            skill.generation.levels[-1][0].setflags(write=True)
        except ValueError:
            pass
        else:
            raise AssertionError("imported coefficients are mutable")
    require(strict_rejections>=1,"real old-import failure was not reproduced")
    base=fc.make_seed()
    for label,snapshot in snapshots.items():
        strict={"accepted":True}
        try:
            bp.restore_budget_policies(snapshot,base)
        except ValueError as error:
            strict=dict(accepted=False,error=str(error))
        restored,report=pw.restore_budget(snapshot,base,expected_identity=snapshot["model_identity"])
        require(restored.snapshot()==snapshot,"budget restoration changed authored coefficients")
        checks=[]
        for belief in [(1.,0.),(.6,.4),(.1,.9),(0.,1.)]:
            for budget in [0,.02,.06,.35,1.]:
                decision=restored.evaluate(belief,budget)
                require(bp.exact(decision["max_cost_exact"])<=bp.exact(budget),"restored policy violates exact budget")
                checks.append(dict(belief=belief,budget=budget,action=decision["action"],value=decision["value"],
                                   max_cost_exact=decision["max_cost_exact"],feasible_count=decision["feasible_policy_count"]))
        results["budget"][label]=dict(strict_restore=strict,validation_report=report,decisions=checks)

    def rejects(name,call):
        try:
            call()
        except (ValueError,TypeError,OverflowError,KeyError):
            rejected.append(name)
        else:
            raise AssertionError("invalid portable artifact accepted: "+name)

    def resign_skill(payload):
        # A syntactically valid new content identity must not bypass the independent oracle.
        arrays={k:np.array(v["values"],dtype=v["dtype"]).reshape(v["shape"])
                for k,v in payload["tables"].items()}
        g=fc.Generation(payload["generation_id"],None,None,3,
             MappingProxyType({k:arrays[k] for k in dynamics.compile_skill(payload["spec"],3,payload["generation_id"]).generation.tensors}),
             tuple((arrays[f"alpha_{h}"],arrays[f"action_{h}"],arrays[f"children_{h}"]) for h in range(4)))
        rehashed=dynamics._assemble(g)
        payload["model_digest"]=rehashed.model_digest
        payload["protected_digest"]=rehashed.protected_digest
        return payload

    payload=inputs["local"]
    rejects("wrong_pinned_skill_identity",lambda:pw.restore_skill(payload,expected_identity="0"*64))
    bad=copy.deepcopy(payload)
    bad["tables"]["alpha_3"]["values"][0]+=1e-4
    resign_skill(bad)
    rejects("rehashed_inaccurate_alpha",lambda:pw.restore_skill(bad,expected_identity=bad["model_digest"]))
    for name,change in [
        ("alpha_bool",lambda v:v["tables"]["alpha_3"]["values"].__setitem__(0,True)),
        ("physical_transition",lambda v:v["tables"]["transition"]["values"].__setitem__(0,.123)),
        ("child_index",lambda v:v["tables"]["children_3"]["values"].__setitem__(0,-1)),
        ("nan",lambda v:v["tables"]["alpha_3"]["values"].__setitem__(0,float("nan"))),
        ("event_weights",lambda v:v["event_weights"]["values"].__setitem__(0,.123)),
        ("shape_bool",lambda v:v["tables"]["alpha_0"]["shape"].__setitem__(0,True))]:
        bad=copy.deepcopy(payload)
        change(bad)
        rejects(name,lambda bad=bad:pw.restore_skill(bad,expected_identity=bad["model_digest"]))
    snapshot=snapshots["local"]
    rejects("wrong_pinned_budget_identity",lambda:pw.restore_budget(snapshot,base,expected_identity="0"*64))
    for name,change in [
        ("rational_cost",lambda v:v["levels"][-1]["costs"][1].__setitem__("numerator","0")),
        ("boolean_budget_action",lambda v:v["levels"][-1]["actions"].__setitem__(0,True)),
        ("budget_alpha_bool",lambda v:v["levels"][-1]["alpha"][0].__setitem__(0,True)),
        ("budget_horizon_bool",lambda v:v.__setitem__("horizon",True)),
        ("budget_generation",lambda v:v.__setitem__("generation_id","different")),
        ("budget_nonfinite",lambda v:v["levels"][-1]["alpha"][0].__setitem__(0,float("inf")))]:
        bad=copy.deepcopy(snapshot)
        change(bad)
        rejects(name,lambda bad=bad:pw.restore_budget(bad,base,expected_identity=bad["model_identity"]))
    if args.peer:
        peer=json.loads(Path(args.peer).read_text())
        for kind in ("skill","budget"):
            for label in inputs:
                require(results[kind][label]["validation_report"]["artifact_identity"]==peer["results"][kind][label]["validation_report"]["artifact_identity"],
                        "artifact identity changed across runtimes")
        for label in inputs:
            skill,_=pw.restore_skill(inputs[label],expected_identity=inputs[label]["model_digest"])
            resumed=dynamics.restore_session(skill,peer["results"]["skill"][label]["checkpoint"],"portable-qualification")
            for action,observation in [("hold","quiet"),("emit","active")]:
                resumed.observe(action,observation)
            own=np.array(results["skill"][label]["continuation"]["posterior"])
            require(np.max(np.abs(np.array(resumed.posterior)-own))<=2e-12,"cross-runtime persisted-state continuation differs")
        peer_checked=True
    else:
        peer_checked=False
    report=dict(schema="hepta.hcsn.portable-alpha-qualification.v1",passed=True,label=args.label,
                runtime=dict(python=platform.python_version(),numpy=np.__version__),
                source_sha256=hashlib.sha256(Path(pw.__file__).read_bytes()).hexdigest(),
                qualifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                results=results,rejected_operations=rejected,peer_continuation_checked=peer_checked,
                optimizer_steps=0,gpu_weight_updates=0,
                limitation="only alpha-table recompilation equality is relaxed under exact-rational error bound; physical kernels must still reproduce identical tensors")
    (output/"QUALIFICATION.json").write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print(json.dumps(dict(passed=True,label=args.label,output=str(output),rejected=len(rejected),
                         peer_continuation_checked=peer_checked,
                         maximum_skill_error=max(v["validation_report"]["maximum_absolute_error"] for v in results["skill"].values()),
                         maximum_budget_error=max(v["validation_report"]["maximum_absolute_error"] for v in results["budget"].values()))))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    for name in ("repo","out","label","skill-pair","budget-local","budget-pocket4"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--peer")
    args=parser.parse_args()
    qualify(args)
