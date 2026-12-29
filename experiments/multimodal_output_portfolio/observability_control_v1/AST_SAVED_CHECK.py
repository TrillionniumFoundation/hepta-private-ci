#!/usr/bin/env python3
"""Saved-file identities and AST only. Never imports or executes REFERENCE.py."""
import ast
import hashlib
import json
from pathlib import Path
import sys

PINS = {
 "REFERENCE.py": (16583,"49fe76cf44ecbffc6d2ba04a74e4c80a84df39b7a2434cd221bc4ae4c8a3cd59"),
 "INPUT.json": (1898,"25b597179b66ab07e22593ddc7e3979aa9b58efdfee005c4490db9f4ce914280"),
 "PROOF_ZH.md": (16566,"145f8349154f467e982d9c4b054195475fb3a276087cda4cc2947231c1ebaaa9"),
 "EXPECTED_VALUES.json": (2355,"9d76bf397ae2f655b695c227b42fa34e8b36ff320dadada9c5ecc6ff6d9efc66"),
 "RUNNER_PROTOCOL.md": (4599,"985bbc621fdf0534361c937b83211bcdfc8e98c68f1abcf30960b56dc79cc661"),
 "README.md": (833,"533b14d0bdb099454d982c226a5588227aa9c098e1300eaa64ce1eb089bc870f"),
 "INPUT_PROVENANCE.json": (942,"741bcb006ddddf3e47ac54dbd7bff8a302ef6cdacfc917b006925a2e310a3fd2"),
 "inputs/MODEL_ERROR_ZH.original.md": (9752,"4aa5e077395f0a043bc35e793d0774cadb4d8c0f0755867343004aaa0c3e4f21"),
 "inputs/MONOTONE_SCHEME_ZH.original.md": (9982,"1d3da47f6dfa6f16f0ceeeed4de0938421a8939045a5d00308331dec18c07ae2"),
}

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def main(directory):
    checks=[]
    raw={}
    def check(name, condition, observed=None):
        checks.append({"name":name,"pass":bool(condition),"observed":observed})
    for name,(size,digest) in PINS.items():
        content=(directory/name).read_bytes()
        raw[name]=content
        got=pin(content)
        check("saved identity "+name,got["bytes"]==size and got["sha256"]==digest,got)
    source=raw["REFERENCE.py"].decode("utf-8")
    module=ast.parse(source,filename="REFERENCE.py")
    check("AST parse success",isinstance(module,ast.Module))
    check("no floating constants",not any(isinstance(n,ast.Constant) and isinstance(n.value,float) for n in ast.walk(module)))
    imports=[]
    for node in ast.walk(module):
        if isinstance(node,ast.Import):
            imports.extend(alias.name for alias in node.names)
        if isinstance(node,ast.ImportFrom):
            imports.append(node.module)
    allowed=["argparse","fractions","hashlib","json","pathlib","re","sys"]
    check("only declared stdlib imports",sorted(imports)==sorted(allowed),imports)
    forbidden_names={"eval","exec","compile","__import__","open","getattr","setattr"}
    forbidden_attributes={"write_text","write_bytes","Popen","system","spawn","execv","load_module","urlopen","request"}
    calls=[n for n in ast.walk(module) if isinstance(n,ast.Call)]
    bad=[ast.unparse(n.func) for n in calls if
         (isinstance(n.func,ast.Name) and n.func.id in forbidden_names) or
         (isinstance(n.func,ast.Attribute) and n.func.attr in forbidden_attributes)]
    check("no dynamic execution/network/process/file-write call syntax",bad==[],bad)
    definitions={n.name:n for n in module.body if isinstance(n,ast.FunctionDef)}
    assignments={}
    for node in module.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            if node.targets[0].id in {"CHECK_NAMES","EXPECTED_INPUT_BYTES","EXPECTED_INPUT_SHA256"}:
                assignments[node.targets[0].id]=ast.literal_eval(node.value)
    names=assignments["CHECK_NAMES"]
    direct=[]
    for node in definitions["run_fixed"].body:
        if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id=="record":
            direct.append(ast.literal_eval(node.value.args[0]))
    check("21 unique fixed check names",len(names)==len(set(names))==21,list(names))
    check("21 direct record calls exactly match fixed order",tuple(direct)==names,direct)
    check("input size literal matches saved input",assignments["EXPECTED_INPUT_BYTES"]==len(raw["INPUT.json"]),assignments["EXPECTED_INPUT_BYTES"])
    check("input hash literal matches saved input",assignments["EXPECTED_INPUT_SHA256"]==pin(raw["INPUT.json"])["sha256"],assignments["EXPECTED_INPUT_SHA256"])
    check("one run_fixed call site",sum(isinstance(n.func,ast.Name) and n.func.id=="run_fixed" for n in calls)==1)
    check("one print call site",sum(isinstance(n.func,ast.Name) and n.func.id=="print" for n in calls)==1)
    check("two explicit read_bytes sites source and input",sum(isinstance(n.func,ast.Attribute) and n.func.attr=="read_bytes" for n in calls)==2)
    check("378 source lines",len(source.splitlines())==378,len(source.splitlines()))
    data=json.loads(raw["INPUT.json"])
    expected=json.loads(raw["EXPECTED_VALUES.json"])
    check("fixed public cohort has both worlds together",data["hidden_public_groups"]==["h0","h0"])
    check("disclosed profile has two distinct groups",len(set(data["disclosed_before_choice_groups"]))==2)
    check("public actor rows equal",data["public_actor"][0]==data["public_actor"][1])
    check("hidden lookup rows differ",data["hidden_lookup_actor"][0]!=data["hidden_lookup_actor"][1])
    check("expected run scope is unexecuted",expected["status"]=="HAND_DERIVED_EXPECTATIONS_NOT_EXECUTION" and expected["expected_run"]["check_count"]==21)
    report={"schema":"hepta.observability-control.ast-review.v1",
            "status":"SOURCE_ONLY_AND_AST_VALIDATED_UNRUN" if all(c["pass"] for c in checks) else "AST_REVIEW_FAILED",
            "all_checks_passed":all(c["pass"] for c in checks),"check_count":len(checks),"checks":checks,
            "reference_AST_parses":1,"reference_module_imports":0,"reference_executions":0,
            "model_executions":0,"old_reference_executions":0,"H_calls":0,"ordinary_ref_writes":0,
            "qualifications":["AST and saved bytes only; not runtime correctness.",
                              "Expected numerical values are hand-derived, not observed reference output."]}
    (directory/"AST_REPORT.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"checks":len(checks),"failed":[c for c in checks if not c["pass"]]},ensure_ascii=False))
    return 0 if report["all_checks_passed"] else 1

if __name__=="__main__":
    raise SystemExit(main(Path(sys.argv[1])))
