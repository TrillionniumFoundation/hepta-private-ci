"""Rebuild a frozen standalone execution package; do not execute the panel."""
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
HEADER = "import os,sys,json,hashlib,time,runpy,traceback,io,contextlib,platform\nfrom pathlib import Path\nos.environ['OPENBLAS_NUM_THREADS']='1'\nos.environ['OMP_NUM_THREADS']='1'\nos.environ['HCSN_EXECUTION_PROVIDER']=\"Local executor CPU (h connector unavailable)\"\nos.environ['HCSN_EXECUTION_ID']=\"hcsn-first-passage-reset-20261230-local-v1\"\nsys.dont_write_bytecode=True\n"
TAIL = "started=time.perf_counter()\nwork=Path.cwd()/'hcsn_first_passage_reset_work'\nwork.mkdir(exist_ok=False)\nfor name,content in FILES.items():\n p=work/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content)\nmodule=work/'tools/hcsn/first_passage_reset_20261230_r2'\nsys.path.insert(0,str(module))\nsys.argv=[str(module/'qualify.py'),'--source-commit','b634da05655277cb6166a93105dbd8bb132edf4c','--output',str(module/'RESULTS.json')]\nstdout,stderr=io.StringIO(),io.StringIO()\nexit_code=0\nwith contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):\n try:\n  runpy.run_path(str(module/'qualify.py'),run_name='__main__')\n except SystemExit as error:\n  exit_code=0 if error.code is None else int(error.code)\n except Exception:\n  exit_code=1;traceback.print_exc()\nartifacts={}\np=module/'RESULTS.json'\nif p.exists():\n content=p.read_text();artifacts['RESULTS.json']={'content':content,'sha256':hashlib.sha256(content.encode()).hexdigest()}\nresult={'schema':'hepta.hcsn.first-passage-reset.execution.v1','source_commit':'b634da05655277cb6166a93105dbd8bb132edf4c','execution_id':os.environ['HCSN_EXECUTION_ID'],'provider':os.environ['HCSN_EXECUTION_PROVIDER'],'files_sha256':{k:hashlib.sha256(v.encode()).hexdigest() for k,v in FILES.items()},'files_git_blob_sha1':{k:hashlib.sha1(('blob '+str(len(v.encode()))+'\\0').encode()+v.encode()).hexdigest() for k,v in FILES.items()},'stdout':stdout.getvalue(),'stderr':stderr.getvalue(),'exit_code':exit_code,'artifacts':artifacts,'elapsed_seconds':time.perf_counter()-started,'python':platform.python_version()}\nPath('hcsn_first_passage_reset_bundle.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\\n')\nprint(json.dumps({'execution_id':result['execution_id'],'exit_code':exit_code,'artifacts':list(artifacts),'elapsed_seconds':result['elapsed_seconds']}))\nraise SystemExit(exit_code)\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=HERE.parents[2])
    parser.add_argument("--execution-id", required=True)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", args.execution_id):
        raise ValueError("A simple nonempty execution identity is required")
    if not args.provider.strip() or len(args.provider) > 200:
        raise ValueError("An explicit actual execution provider is required")
    if args.output.exists():
        raise ValueError("Refuse overwriting an existing package")
    manifest = json.loads((HERE / "SOURCE_MANIFEST.json").read_text())
    files = {}
    for entry in manifest["files"]:
        raw = (args.source_root / entry["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("Pinned source hash mismatch: " + entry["path"])
        files[entry["path"]] = raw.decode("utf-8")
    literal = lambda text: json.dumps(text, ensure_ascii=False, separators=(",", ":"))
    header = HEADER.replace("os.environ['HCSN_EXECUTION_ID']=" + literal(manifest["original_execution_id"]),
                            "os.environ['HCSN_EXECUTION_ID']=" + literal(args.execution_id))
    header = header.replace("os.environ['HCSN_EXECUTION_PROVIDER']=" + literal(manifest["original_provider"]),
                            "os.environ['HCSN_EXECUTION_PROVIDER']=" + literal(args.provider))
    encoded = literal(literal(files))
    data = (header + "FILES=json.loads(" + encoded + ")\n" + TAIL).encode("utf-8")
    digest = hashlib.sha256(data).hexdigest()
    same_identity = (args.execution_id == manifest["original_execution_id"]
                     and args.provider == manifest["original_provider"])
    if same_identity and digest != manifest["payload_sha256"]:
        raise ValueError("Original-byte reconstruction differs")
    args.output.write_bytes(data)
    print(json.dumps({"source_commit": manifest["source_commit"], "execution_id": args.execution_id,
                      "provider": args.provider, "bytes": len(data), "sha256": digest,
                      "matches_original_payload": digest == manifest["payload_sha256"],
                      "ran_experiments": False}))


if __name__ == "__main__":
    main()
