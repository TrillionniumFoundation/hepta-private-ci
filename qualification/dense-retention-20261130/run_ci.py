"""Execute the frozen native research in an isolated, read-only CI checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import urllib.request

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path,value):
    with path.open("x") as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")

def run(args):
    repo=Path(__file__).resolve().parents[2]
    root=args.output.resolve()
    root.mkdir(parents=True,exist_ok=False)
    logs=root/"logs"
    inputs=root/"inputs"
    logs.mkdir()
    inputs.mkdir()
    started=time.perf_counter()
    env=dict(os.environ,CARGO_TERM_COLOR="never")
    manifest_paths=["codex-rs/Cargo.toml","codex-rs/Cargo.lock","justfile"]
    manifest_paths+=subprocess.check_output(["git","ls-files","codex-rs/hepta-neuron","qualification/dense-retention-20261130",".github/workflows/hepta-native-retention-research.yml"],cwd=repo,text=True).splitlines()
    source=dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip(),
        tree=subprocess.check_output(["git","rev-parse","HEAD^{tree}"],cwd=repo,text=True).strip(),
        files={p:sha((repo/p).read_bytes()) for p in manifest_paths if (repo/p).is_file()},
        platform=platform.platform(),python=sys.version,authority="DENY_ALL",
        workflow_run=os.environ.get("GITHUB_RUN_ID"),workflow_attempt=os.environ.get("GITHUB_RUN_ATTEMPT"))
    save(root/"SOURCE.json",source)
    commands=[]
    def command(name,argv,cwd=repo,limit=1200):
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        tick=time.perf_counter()
        with (logs/(name+".log")).open("xb") as f:
            try:
                code=subprocess.run(list(map(str,argv)),cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=limit).returncode
            except subprocess.TimeoutExpired:
                code=124
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        record=dict(name=name,argv=list(map(str,argv)),cwd=str(cwd),exit_code=code,
            wall_seconds=time.perf_counter()-tick,
            child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
        commands.append(record)
        save(logs/(name+".json"),record)
        print(json.dumps(record),flush=True)
        print((logs/(name+".log")).read_text(errors="replace")[-6000:],flush=True)
        if code:
            raise RuntimeError("command refused: "+name)
    status="incomplete"
    try:
        command("native-tests",["just","test","--locked","-p","codex-hepta-neuron","--retries","0"],repo/"codex-rs")
        command("release-build",["cargo","build","--locked","--release","-p","codex-hepta-neuron",
            "--example","digits_head_compare","--example","digits_retention","--example","digits_weight_program"],repo/"codex-rs")
        downloads={}
        urls={
            "digits.csv.gz":("https://raw.githubusercontent.com/scikit-learn/scikit-learn/1.8.0/sklearn/datasets/data/digits.csv.gz",
                "09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22",57523),
            "optdigits.tra":("https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.tra",
                "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd",563639)}
        for name,(url,pin,length) in urls.items():
            tick=time.perf_counter()
            with urllib.request.urlopen(url,timeout=60) as response:
                raw=response.read(1_048_577)
                final_url=response.url
            if len(raw)!=length or sha(raw)!=pin:
                raise RuntimeError("input source differs: "+name)
            (inputs/name).write_bytes(raw)
            downloads[name]=dict(requested_url=url,final_url=final_url,sha256=pin,bytes=len(raw),
                wall_seconds=time.perf_counter()-tick)
        save(inputs/"DOWNLOADS.json",downloads)
        (inputs/"CITATION.txt").write_text(
            "E. Alpaydin and C. Kaynak (1998), Optical Recognition of Handwritten Digits, "
            "UCI Machine Learning Repository, DOI 10.24432/C50P49, CC BY 4.0. "
            "The 1797-row gzip is the byte-pinned scikit-learn 1.8.0 distribution of the UCI test source. "
            "The 3823-row UCI training source is used here as a separate final group.\n")
        binaries=repo/"codex-rs/target/release/examples"
        compare,retained,editor=(binaries/name for name in ("digits_head_compare","digits_retention","digits_weight_program"))
        save(root/"BINARIES.json",{name:sha(path.read_bytes()) for name,path in
            (("compare",compare),("retained",retained),("editor",editor))})
        source_dir=Path(__file__).parent
        command("retention-replay",[sys.executable,source_dir/"run_public_digits.py",
            "--compare",compare,"--retained",retained,"--source-gzip",inputs/"digits.csv.gz",
            "--output",root/"retention-replay"],limit=600)
        command("weight-program",[sys.executable,source_dir/"run_weight_program.py",
            "--compare",compare,"--editor",editor,"--previous",root/"retention-replay",
            "--source-gzip",inputs/"digits.csv.gz","--final-csv",inputs/"optdigits.tra",
            "--output",root/"weight-program"],limit=600)
        # Research negative results are retained as negative; execution success is
        # not an adoption gate or permission to change the declared thresholds.
        observation=json.loads((root/"weight-program/RESULT.json").read_bytes())
        save(root/"OUTCOME.json",dict(execution_complete=True,
            candidate_gate_passed=observation["final_gate"]["passed"],
            selection=observation["selection"],final_gate=observation["final_gate"],
            parent_and_source_child_costs_included_in_retention_replay=True,
            all_editor_candidates_retained=True,adoption=False,reward=False))
        command("format-check",["cargo","fmt","--package","codex-hepta-neuron","--","--check"],repo/"codex-rs")
        command("unmodified-source",["git","diff","--exit-code"])
        status="completed"
    finally:
        save(root/"EXECUTION.json",dict(status=status,complete_wall_seconds=time.perf_counter()-started,commands=commands))
        save(root/"MANIFEST.json",{str(p.relative_to(root)):dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes()))
            for p in sorted(root.rglob("*")) if p.is_file()})
        print(json.dumps({"status":status,"evidence":str(root),"manifest_sha256":sha((root/"MANIFEST.json").read_bytes())}),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args())
