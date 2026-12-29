"""Root-only source/metadata control preparation; never submits a process."""
from pathlib import Path
import argparse,hashlib,json,os,sys
sys.dont_write_bytecode=True

def main():
    p=argparse.ArgumentParser()
    for n in ("root","source-sha","root-review","root-review-sha","output"):p.add_argument("--"+n,required=True)
    a=p.parse_args();root=Path(a.root).resolve(strict=True);sys.path.insert(0,str(root/"source"))
    import am_io as io
    # Pure source/metadata functions only. No am_admission or scientific imports.
    source=io.source_inventory(root,a.source_sha,32<<20)
    plan=io.read_json(root/"metadata/EXECUTION_PLAN.json",1<<20)
    raw=io.read_file(a.root_review,32<<20)
    if io.sha(raw)!=a.root_review_sha:raise ValueError("Exact root-reviewed actual admission")
    review=json.loads(raw)
    if (review.get("schema")!="ndu.active-mask.root-review.v1"
        or review.get("source_manifest_sha256")!=a.source_sha
        or review.get("source_review_passed") is not True
        or review.get("single_fixed_qualification_authorized") is not True
        or review.get("exact_ROG_environment_and_private_inputs_admitted") is not True):
        raise ValueError("No template/false authorization")
    commit=review["publication_commit"]
    if type(commit) is not str or len(commit)!=40 or any(c not in "0123456789abcdef" for c in commit):
        raise ValueError("Actual root-verified publication commit")
    pf=review["preflight"]
    pre=io.read_json(pf["path"],32<<20,pf)
    if pre.get("passed") is not True or pre.get("source_manifest_sha256")!=a.source_sha:
        raise ValueError("Existing successful same-source current-host preflight")
    if str(root)!=plan["source_root"]:raise ValueError("Fixed actual source root")
    out=io.directory(a.output,exclusive=True);w=io.Writer(out,file_cap=32<<20,count_cap=8,total_cap=64<<20)
    w.raw("ROOT_REVIEW.original.json",raw)
    binding={"schema":"ndu.active-mask.root-binding.v1","profile":plan["profile"],
      "source_manifest_sha256":a.source_sha,"normal_key":plan["normal_key"],"output_root":plan["output_root"],
      "resource_limits":plan["resource_contract"],"stage":"fixed76-active-mask-qualification-on-exposed-development",
      "no_retry":True,"automatic_adoption":False,
      "publication":{"commit":commit,"source_manifest_sha256":a.source_sha,
                     "root_review":{"path":str(out/"ROOT_REVIEW.original.json"),**io.pin(raw)}}}
    b=w.json("ROOT_RUN_BINDING.json",binding)
    req=dict(plan["science_normal"])
    req["args"]=["-I","-B","-u",str(root/"source/run_once.py"),"--root",str(root),
      "--source-sha",a.source_sha,"--binding",b["path"],"--binding-sha",b["sha256"],"--output",plan["output_root"]]
    w.json("NORMAL_REQUEST.json",req)
    w.json("CONTROL_PREPARATION.json",{"schema":"ndu.active-mask.control-preparation.v1",
        "passed":True,"source":source,"binding":b,"publication_commit":commit,
        "remote_process_submitted":False,"scientific_execution":None})
    print(json.dumps({"output":str(out),"binding":b,"process_submitted":False}),flush=True)
if __name__=="__main__":main()
