"""Build a self-contained, source-visible CPU qualification wrapper."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re

SOURCE_SHA = "01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e"
REQUEST_ID = "ce99-natural-text-zero-bp-20261229-v1"
UPSTREAM = "489409ae14c07c2c8cded4b9ecb9719625cb45ad"

WRAPPER = r'''
import base64,gzip,hashlib,json,os,pathlib,subprocess,sys,time,traceback,zipfile
REQUEST_ID=__REQUEST_ID__
FROZEN_COMMIT=__FROZEN_COMMIT__
UPSTREAM_COMMIT=__UPSTREAM__
REVIEW_ONLY=__REVIEW_ONLY__
FILES=__FILES__
EXPECTED=__EXPECTED__
TEXT_GZIP_BASE64=__TEXT_DATA__
SOURCE_SHA=__SOURCE_SHA__
ARTIFACT="natural-text-zero-bp-evidence.zip"

def sha(b):
    return hashlib.sha256(b).hexdigest()

def write_json(p,v):
    p.write_text(json.dumps(v,indent=2,allow_nan=False)+chr(10))

def main():
    if REVIEW_ONLY:
        raise RuntimeError("unfrozen review wrapper cannot execute")
    started=time.perf_counter()
    root=pathlib.Path.cwd()/("natural-text-zero-bp-"+REQUEST_ID)
    root.mkdir(mode=0o700,exist_ok=False)
    manifest=dict(schema="hepta.natural-text-zero-bp-cloud.v1",request_id=REQUEST_ID,
        frozen_commit=FROZEN_COMMIT,upstream_commit=UPSTREAM_COMMIT,
        overall_consistent=False,failures=[],new_alpha=0,adoption_changed=False,
        existing_book_test_already_seen=True,artifact_contains_public_corpus_and_this_task_own_weights=True,
        raw_cli_account_receipts_included=False,source_files_unchanged=False)
    try:
        for relative,text in FILES.items():
            path=root/relative
            path.parent.mkdir(parents=True,exist_ok=True)
            data=text.encode("utf-8")
            if sha(data)!=EXPECTED[relative]["sha256"] or len(data)!=EXPECTED[relative]["bytes"]:
                raise ValueError("embedded scientific source identity mismatch: "+relative)
            path.write_bytes(data)
        source=root/"private_data/pg11.txt";source.parent.mkdir(mode=0o700)
        data=gzip.decompress(base64.b64decode(TEXT_GZIP_BASE64,validate=True))
        if len(data)!=174311 or sha(data)!=SOURCE_SHA:
            raise ValueError("frozen public corpus decoding identity mismatch")
        source.write_bytes(data);os.chmod(source,0o600)
        manifest["source"]={"bytes":len(data),"sha256":sha(data)}
        runner=root/"runner"
        env=dict(os.environ)
        for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
            env[key]="2"
        test_start=time.perf_counter()
        tests=subprocess.run([sys.executable,"-m","unittest","-v","test_ridge_readout.py"],
            cwd=runner,env=env,capture_output=True,timeout=60)
        (root/"unit-tests.stdout.txt").write_bytes(tests.stdout)
        (root/"unit-tests.stderr.txt").write_bytes(tests.stderr)
        manifest["unit_tests"]={"exit_code":tests.returncode,"elapsed_seconds":time.perf_counter()-test_start}
        if tests.returncode!=0:
            raise RuntimeError("independent readout checks failed before neural execution")
        cmd=[sys.executable,str(runner/"run_text_comparison.py"),"--repo",str(root/"repo"),
             "--source",str(source),"--output",str(root/"run")]
        run_start=time.perf_counter()
        with (root/"training.stdout.txt").open("wb") as stdout,(root/"training.stderr.txt").open("wb") as stderr:
            try:
                process=subprocess.run(cmd,cwd=runner,env=env,stdout=stdout,stderr=stderr,
                    timeout=max(1.0,560.0-(time.perf_counter()-started)))
                manifest["training_process"]={"exit_code":process.returncode,
                    "elapsed_seconds":time.perf_counter()-run_start,"timed_out":False}
            except subprocess.TimeoutExpired:
                manifest["training_process"]={"exit_code":None,
                    "elapsed_seconds":time.perf_counter()-run_start,"timed_out":True}
                raise RuntimeError("fixed outer process budget expired; no reduced-seed rerun")
        result_path=root/"run/RESULTS.json"
        if result_path.is_file():
            result=json.loads(result_path.read_bytes())
            manifest["experiment_completed"]=result.get("completed",False)
            manifest["experiment_failure"]=result.get("failure")
            manifest["run_count"]=len(result.get("runs",[]))
            manifest["all_selections_before_test_features"]=result.get("selection_before_any_test_features",False)
        else:
            manifest["experiment_completed"]=False
            manifest["failures"].append("RESULTS.json missing; preserve partial files and logs")
        unchanged=all(sha((root/p).read_bytes())==v["sha256"] for p,v in EXPECTED.items())
        manifest["source_files_unchanged"]=unchanged
        manifest["overall_consistent"]=(manifest["training_process"]["exit_code"]==0
            and manifest["experiment_completed"] and unchanged
            and manifest["all_selections_before_test_features"])
        if not manifest["overall_consistent"]:
            manifest["failures"].append("frozen experiment did not complete all declared checks")
    except BaseException as exc:
        manifest["failures"].append({"type":type(exc).__name__,"message":str(exc),
                                     "traceback":traceback.format_exc()})
    finally:
        manifest["elapsed_seconds"]=time.perf_counter()-started
        retained={}
        for path in sorted(root.rglob("*")):
            if path.is_file():
                data=path.read_bytes()
                retained[str(path.relative_to(root))]={"bytes":len(data),"sha256":sha(data)}
        manifest["retained_files"]=retained
        manifest["working_file_bytes"]=sum(x["bytes"] for x in retained.values())
        if manifest["working_file_bytes"]>1073741824:
            manifest["overall_consistent"]=False
            manifest["failures"].append("1 GiB working-file contract exceeded")
        write_json(root/"MANIFEST.json",manifest)
        target=pathlib.Path.cwd()/ARTIFACT
        with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    archive.write(path,str(path.relative_to(root)))
        actual=target.stat().st_size
        print(json.dumps({"artifact":ARTIFACT,"bytes":actual,"sha256":sha(target.read_bytes()),
            "overall_consistent":manifest["overall_consistent"],"within_32_mib":actual<=33554432}),flush=True)
        if actual>33554432:
            raise RuntimeError("original complete archive exceeds fixed artifact limit; do not silently trim evidence")
    return 0 if manifest["overall_consistent"] else 1

if __name__=="__main__":
    raise SystemExit(main())
'''

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",required=True)
    parser.add_argument("--freeze-commit",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--review-only",action="store_true")
    args=parser.parse_args()
    if args.review_only:
        if args.freeze_commit!="UNFROZEN_REVIEW":
            raise ValueError("review wrapper must be explicitly marked UNFROZEN_REVIEW")
    elif not re.fullmatch("[0-9a-f]{40}",args.freeze_commit) or args.freeze_commit=="0"*40:
        raise ValueError("actual frozen Git commit required")
    here=Path(__file__).resolve().parent
    paths={
        "runner/ridge_readout.py":here/"ridge_readout.py",
        "runner/run_text_comparison.py":here/"run_text_comparison.py",
        "runner/test_ridge_readout.py":here/"test_ridge_readout.py",
        "protocol/PROTOCOL.md":here/"PROTOCOL.md",
        "protocol/SOURCE_PINS.json":here/"SOURCE_PINS.json",
        "protocol/build_cloud_wrapper.py":here/"build_cloud_wrapper.py",
    }
    for relative in (
        "research/ndu_portfolio_continuation_20261229/natural_inputs/corpus.py",
        "research/ndu_portfolio_continuation_20261229/natural_inputs/text_models.py",
        "tools/hcsn/direct_stem_20261227/upstream/model.py",
        "tools/hcsn/direct_stem_20261227/upstream/config.py",
    ):
        paths["repo/"+relative]=here/"frozen"/relative
    source=Path(args.source).read_bytes()
    if len(source)!=174311 or hashlib.sha256(source).hexdigest()!=SOURCE_SHA:
        raise ValueError("exact public corpus required before wrapper build")
    files={name:path.read_text(encoding="utf-8") for name,path in paths.items()}
    expected={name:{"bytes":len(value.encode("utf-8")),
                   "sha256":hashlib.sha256(value.encode("utf-8")).hexdigest()} for name,value in files.items()}
    replacements={
        "__REQUEST_ID__":repr(REQUEST_ID),"__FROZEN_COMMIT__":repr(args.freeze_commit),
        "__UPSTREAM__":repr(UPSTREAM),"__REVIEW_ONLY__":repr(args.review_only),
        "__FILES__":repr(files),"__EXPECTED__":repr(expected),
        "__TEXT_DATA__":repr(base64.b64encode(gzip.compress(source,compresslevel=9,mtime=0)).decode("ascii")),
        "__SOURCE_SHA__":repr(SOURCE_SHA),
    }
    wrapper=re.sub("__(?:REQUEST_ID|FROZEN_COMMIT|UPSTREAM|REVIEW_ONLY|FILES|EXPECTED|TEXT_DATA|SOURCE_SHA)__",
                   lambda match:replacements[match.group(0)],WRAPPER)
    compile(wrapper,"natural_text_zero_bp_cloud.py","exec")
    data=wrapper.encode("utf-8")
    if len(data)>262144:
        raise ValueError("existing Colab source payload limit exceeded")
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True);output.write_bytes(data)
    receipt=dict(wrapper_file=output.name,wrapper_bytes=len(data),
        wrapper_sha256=hashlib.sha256(data).hexdigest(),frozen_commit=args.freeze_commit,
        review_only=args.review_only,request_id=REQUEST_ID,source_bytes=174311,source_sha256=SOURCE_SHA,
        executable_source_compressed=False,existing_colab_source_limit_bytes=262144,
        embedded_sources=expected)
    receipt_path=output.with_suffix(".build.json")
    receipt_path.write_text(json.dumps(receipt,indent=2)+chr(10))
    print(json.dumps(receipt,indent=2))

if __name__=="__main__":
    main()

