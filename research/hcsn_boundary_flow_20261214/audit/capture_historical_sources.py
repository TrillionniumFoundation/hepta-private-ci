"""Capture a fixed, read-only subset of historical learning evidence from Git."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

SPEECH="9db378b9a7d1f6d317eca0ddc2afa2d6abed9aba"
IMAGE="caff3c40a6c97623ee1ebe9408d70b99734e1bb2"
QUERY="bdde9361bd1daf8e0693dd9b7a929c53c590f67b"
GROUPS=[
    ("speech",SPEECH,"qualification/hcsn_finite_multilayer_edit_20261128",
     ["PRIMARY_RESULTS.md","PROTOCOL.md","REPRODUCE.md","FORWARD_SENSITIVITY.md",
      "primary_results/summary.json","primary_results/matched.json","SEAL.json",
      "REAL_RESPONSE_CHECK.json","primary_states/manifest.json","inputs/manifest.json",
      "AUDIOMNIST_SOURCE.json","SPEECH_COMMANDS_SOURCE.json","data.py","fresh_data.py",
      "fit_model.py","sensitivity.py","score.py","seal.py","confirm.py","model.py"]),
    ("image_text",IMAGE,"qualification/hcsn_cross_corpus_8559",
     ["PROTOCOL.md","RESULTS.md","RESULTS.json","HARD_RESULTS.json","DATA.json",
      "DATA_REPAIR.md","EVIDENCE.json","SEAL.json","RESTORE.md","prepare.py","fit.py",
      "score.py","report.py","confirm.py","network.py","population_mixer.py"]),
    ("query",QUERY,"qualification/hcsn_query_intervention_20261127",
     ["PROTOCOL.md","SEAL.json","hx_reference.py","dual/PROTOCOL.md","dual/RESULTS.md",
      "dual/strict_interior.json","dual/sharp.py","dual/witnesses.zip"]),
]

def git(repo,*args):
    return subprocess.check_output(["git",*args],cwd=repo,timeout=120)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",type=Path,default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output",type=Path,default=Path(__file__).resolve().parent/"source_receipts.json")
    args=parser.parse_args()
    directory=args.output.parent/"historical_sources"
    receipts=[]
    for group,commit,prefix,names in GROUPS:
        resolved=git(args.repo,"rev-parse",commit).decode().strip()
        for name in names:
            source=prefix+"/"+name
            expected=git(args.repo,"rev-parse",resolved+":"+source).decode().strip()
            raw=git(args.repo,"show",resolved+":"+source)
            actual=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            if actual!=expected:
                raise ValueError("Git blob identity mismatch: "+source)
            path=directory/group/name
            path.parent.mkdir(parents=True,exist_ok=True)
            if path.exists() and path.read_bytes()!=raw:
                raise FileExistsError("retain conflicting evidence: "+str(path))
            path.write_bytes(raw)
            receipts.append({"group":group,"commit":resolved,"source_path":source,
                "git_blob_sha1":actual,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),
                "local_path":str(path.relative_to(args.output.parent)),
                "github_url":"https://github.com/TrillionniumFoundation/hepta-private-ci/blob/"+resolved+"/"+source,
                "operation":"git show; no historical model training executed"})
            print(json.dumps({"captured":group+"/"+name,"bytes":len(raw)},ensure_ascii=False),flush=True)
    result={"schema":"hepta-historical-learning-source-receipts-v1","audit_date":"2026-12-14",
        "scope":"fixed Git source reports, metrics, code and manifests; not a new training run",
        "capture_script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "sources":receipts}
    args.output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"receipt":str(args.output),"sources":len(receipts),"bytes":sum(r["bytes"] for r in receipts)}))

if __name__=="__main__":
    main()

