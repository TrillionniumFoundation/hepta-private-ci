"""Audit a finite encoder model and the scoped scalar V2 fix."""
from pathlib import Path
import json,sys,hashlib
from ..main_delta11_20261229.check import blob,check
from ..main_delta13_20261229.check import read,identity
from ..main_delta16_20261229.check import inventory,HEAD as BASE
from .compat import HERE

HEAD="1475073bd1d1262860d016f28a4cbc3aeee1d30d"
EN="experiments/multimodal_output_portfolio/encoder_abstraction_20261229"
REP="research/cell_system_review_20261229/moment_risk_v2"


def run(root,out):
    data=read(HERE/"SOURCES.json")
    n=inventory(root,data,BASE,HEAD,11,42)
    e=read(out/"encoder_a/QUALIFICATION.json")
    check(e["all_passed"] and identity(root/EN/"SOURCE_FREEZE.json")==e["source_freeze_sha256"],"encoder")
    for name,num in [("coupling_checks",64),("transport_checks",16),("finite_models",36)]:
        entries=e[name]
        check([x["index"] for x in entries]==list(range(num)) and all(x["passed"] for x in entries),name)
    check(all(u["exact_budget_masks_preserved"] for u in e["finite_models"]),"masks")
    lost=e["lost_input_bit"]
    check(lost["full_information_value"]-lost["compressed_value"]==lost["loss"]>0.45,"encoder loss")
    t=(out/"test_a.log").read_text()
    check("Ran 12 tests" in t and t.rstrip().endswith("OK") and t.count(" ... ok")==12,"unit log")
    prior=data["prior"]
    c=read(out/"compat_a/SUMMARY.json")
    archive=read(root/REP/"compatibility_v2_run1/SUMMARY.json")
    check(c["reference_commit"]==prior["rev"] and len(prior["files"])==9,"base")
    check(c["source_v2_sha256"]==identity(root/prior["dir"]/"moment_risk_v2.py"),"V2")
    for k,v in prior["files"].items():
        raw=blob(root,prior["dir"]+"/"+k,v)
        check(hashlib.sha256(raw).hexdigest()==c["frozen_v1_artifacts_sha256"][k],k)
    check(c["cases"]==c["passed"]==128 and c["all_passed"] and not c["failed_case_indices"],"compat")
    check(c["input_sequence_sha256"]==archive["input_sequence_sha256"] and c["training_steps"]==0,"draws")
    def rows(p):
        return [json.loads(line) for line in (p/"CASES.jsonl").read_bytes().splitlines()]
    a=rows(out/"compat_a")
    b=rows(root/REP/"compatibility_v2_run1")
    check(len(a)==len(b)==128 and all(x["case"]==y["case"]==i and x["inputs"]==y["inputs"]
          and x["inputs_sha256"]==y["inputs_sha256"] for i,(x,y) in enumerate(zip(a,b))),"each regenerated input")
    return dict(head=HEAD,paths=42,bytes=n,inputs=128,prior_blobs=9,training_steps=0,tests=12,errors=c["maxima"],
                finite_models=36,coupling=64,transport=16,loss=lost["loss"],
                finite_residual=max(x["maximum_implicit_residual"] for x in e["finite_models"]),
                regret=max(max(x["policy_regret_max_by_stage"]) for x in e["finite_models"]))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2))
