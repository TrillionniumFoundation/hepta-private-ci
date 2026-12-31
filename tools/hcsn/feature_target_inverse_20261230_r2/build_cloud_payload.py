"""Rebuild the pinned single-file Colab payload without running any experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
HEADER = "import os,sys,json,hashlib,time,runpy,traceback,io,contextlib,platform\nfrom pathlib import Path\nos.environ['OPENBLAS_NUM_THREADS']='1'\nos.environ['OMP_NUM_THREADS']='1'\nos.environ['HCSN_EXECUTION_PROVIDER']='Colab CPU via hepta-compute'\nos.environ['HCSN_EXECUTION_ID']='hcsn-target-inverse-20261230-colab-v1'\nsys.dont_write_bytecode=True\n"
TAIL = "started=time.perf_counter()\nwork=Path.cwd()/'hcsn_target_inverse_work'\nwork.mkdir(exist_ok=False)\nfor name,content in FILES.items():\n p=work/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content)\nmodule=work/'tools/hcsn/feature_target_inverse_20261230_r2'\nsys.path.insert(0,str(module))\nsys.argv=[str(module/'qualify.py'),'--source-commit','d95fb6cbf7faed5cd97f593ed7d80dfc4d918e54','--output-dir',str(module)]\nstdout,stderr=io.StringIO(),io.StringIO()\nexit_code=0\nwith contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):\n try:\n  runpy.run_path(str(module/'qualify.py'),run_name='__main__')\n except SystemExit as error:\n  exit_code=0 if error.code is None else int(error.code)\n except Exception:\n  exit_code=1;traceback.print_exc()\nartifacts={}\nfor name in ('TARGETS.json','TRUTHS.json','SOLUTIONS.json','RESULTS.json'):\n p=module/name\n if p.exists():\n  content=p.read_text();artifacts[name]={'content':content,'sha256':hashlib.sha256(content.encode()).hexdigest()}\nresult={'schema':'hepta.hcsn.target-inverse.colab.v1','source_commit':'d95fb6cbf7faed5cd97f593ed7d80dfc4d918e54','execution_id':os.environ['HCSN_EXECUTION_ID'],'provider':os.environ['HCSN_EXECUTION_PROVIDER'],'files_sha256':{k:hashlib.sha256(v.encode()).hexdigest() for k,v in FILES.items()},'files_git_blob_sha1':{k:hashlib.sha1(('blob '+str(len(v.encode()))+'\\0').encode()+v.encode()).hexdigest() for k,v in FILES.items()},'stdout':stdout.getvalue(),'stderr':stderr.getvalue(),'exit_code':exit_code,'artifacts':artifacts,'elapsed_seconds':time.perf_counter()-started,'python':platform.python_version()}\nPath('hcsn_target_inverse_bundle.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\\n')\nprint(json.dumps({'execution_id':result['execution_id'],'exit_code':exit_code,'artifact_files':list(artifacts),'elapsed_seconds':result['elapsed_seconds']}))\nraise SystemExit(exit_code)\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True,
                        help="Checkout/materialization of the original pinned source commit")
    parser.add_argument("--execution-id", required=True,
                        help="Use a fresh identity for a new execution")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", args.execution_id):
        raise ValueError("A simple nonempty execution identity is required")
    if args.output.exists():
        raise ValueError("Refuse overwriting an existing payload")
    manifest = json.loads((HERE / "CLOUD_SOURCE_MANIFEST.json").read_text())
    files = {}
    for entry in manifest["paths"]:
        raw = (args.source_root / entry["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("Pinned source hash mismatch: " + entry["path"])
        files[entry["path"]] = raw.decode("utf-8")
    original = manifest["original_execution_id"]
    header = HEADER.replace(
        "os.environ['HCSN_EXECUTION_ID']=" + repr(original),
        "os.environ['HCSN_EXECUTION_ID']=" + repr(args.execution_id))
    encoded = json.dumps(json.dumps(files, ensure_ascii=False, separators=(",", ":")),
                         ensure_ascii=False, separators=(",", ":"))
    payload = header + "FILES=json.loads(" + encoded + ")\n" + TAIL
    raw = payload.encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    if args.execution_id == original and digest != manifest["payload_sha256"]:
        raise ValueError("Original-byte reconstruction did not match the frozen payload")
    args.output.write_bytes(raw)
    print(json.dumps({"source_commit": manifest["source_commit"],
                      "execution_id": args.execution_id, "bytes": len(raw), "sha256": digest,
                      "matches_original_payload": digest == manifest["payload_sha256"],
                      "ran_experiments": False}))


if __name__ == "__main__":
    main()
