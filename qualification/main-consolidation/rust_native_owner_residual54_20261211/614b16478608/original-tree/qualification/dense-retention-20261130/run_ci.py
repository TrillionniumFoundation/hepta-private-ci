"""Keep engineering checks separate from the closed, consumed research study."""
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

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path,value):
    with path.open("x") as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")

def run(args):
    repo=Path(__file__).resolve().parents[2]
    root=args.output.resolve()
    if root.is_relative_to(repo):
        raise ValueError("evidence must be outside the source checkout")
    root.mkdir(parents=True,exist_ok=False)
    if args.mode == "study":
        # Refuse before source snapshots: the historical qualification directory
        # contains a ZIP whose opaque bytes are part of engineering source identity.
        refusal=dict(schema="hepta.consumed-study-refusal.v1",mode="study",
            status="blocked_consumed_final",study="dense-retention-20261130",
            candidate_gate_passed=None,scientific_study_executed=False,
            dataset_downloaded=False,benchmark_execution_inputs_loaded=False,
            final_decoded=False,final_scored=False,archived_evidence_bytes_hashed=False,
            native_commands_executed=0,adoption=False,reward=False,authority="DENY_ALL",
            consumed_raw_final_sha256="e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd",
            consumed_pool_sha256="a7229c5b6dc2a0fd6c4c872cd3577f3e5b893f44f5f1fe4336e6a9d692997dd3",
            consumed_archive_sha256="87ca4efaa71e1285c924369deea242a02640d13158a6e7f162374f5859e5ac8d",
            consumed_result="https://github.com/TrillionniumFoundation/hepta-private-ci/blob/918f45490bfa6cf87964d187f7e5481fa70c19f0/qualification/dense-calibrated-router-results-20261201/FINAL_RESULT.zh-CN.md",
            final_owner_namespace="UNKNOWN",
            next_step="A separately admitted new study and new data are required; this closed study cannot certify another candidate.")
        save(root/"REFUSAL.json",refusal)
        save(root/"MANIFEST.json",{"REFUSAL.json":dict(bytes=(root/"REFUSAL.json").stat().st_size,
            sha256=sha((root/"REFUSAL.json").read_bytes()))})
        print(json.dumps(refusal),flush=True)
        raise SystemExit(3)
    if args.mode != "engineering":
        raise ValueError("unknown execution mode")
    logs=root/"logs"
    logs.mkdir()
    started=time.perf_counter()
    env=dict(os.environ,CARGO_TERM_COLOR="never")
    manifest_paths=["AGENTS.md","codex-rs/Cargo.toml","codex-rs/Cargo.lock","justfile",
        "scripts/run-nextest.py","scripts/just-shell.py","scripts/format.py",
        "codex-rs/.cargo/config.toml","codex-rs/.config/nextest.toml","codex-rs/rust-toolchain.toml"]
    manifest_paths+=subprocess.check_output(["git","ls-files","codex-rs/hepta-neuron","qualification/dense-retention-20261130",".github/workflows/hepta-native-retention-research.yml"],cwd=repo,text=True).splitlines()
    source=dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip(),
        tree=subprocess.check_output(["git","rev-parse","HEAD^{tree}"],cwd=repo,text=True).strip(),
        files={p:sha((repo/p).read_bytes()) for p in manifest_paths if (repo/p).is_file()},
        platform=platform.platform(),python=sys.version,authority="DENY_ALL",
        workflow_run=os.environ.get("GITHUB_RUN_ID"),workflow_attempt=os.environ.get("GITHUB_RUN_ATTEMPT"))
    if subprocess.check_output(["git","status","--porcelain"],cwd=repo):
        raise ValueError("engineering qualification requires a clean source checkout")
    source["archived_evidence_bytes_hashed"]=True
    source["mode"]="engineering"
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
        binaries=repo/"codex-rs/target/release/examples"
        save(root/"BINARIES.json",{name:sha((binaries/path).read_bytes()) for name,path in
            (("compare","digits_head_compare"),("retained","digits_retention"),("editor","digits_weight_program"))})
        command("format-check",["cargo","fmt","--package","codex-hepta-neuron","--","--check"],repo/"codex-rs")
        command("unmodified-source",["git","diff","--exit-code"])
        after={p:sha((repo/p).read_bytes()) for p in manifest_paths if (repo/p).is_file()}
        save(root/"SOURCE_AFTER.json",after)
        if after!=source["files"] or subprocess.check_output(["git","status","--porcelain"],cwd=repo):
            raise RuntimeError("engineering commands changed source bytes or status")
        save(root/"OUTCOME.json",dict(mode="engineering",engineering_qualified=True,
            scientific_study_executed=False,candidate_gate_passed=None,
            dataset_downloaded=False,benchmark_execution_inputs_loaded=False,
            final_decoded=False,final_scored=False,archived_evidence_bytes_hashed=True,
            adoption=False,reward=False,authority="DENY_ALL"))
        status="engineering_completed"
    finally:
        save(root/"EXECUTION.json",dict(mode="engineering",scientific_study_executed=False,status=status,complete_wall_seconds=time.perf_counter()-started,commands=commands))
        save(root/"MANIFEST.json",{str(p.relative_to(root)):dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes()))
            for p in sorted(root.rglob("*")) if p.is_file()})
        print(json.dumps({"status":status,"evidence":str(root),"manifest_sha256":sha((root/"MANIFEST.json").read_bytes())}),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--mode",choices=("study","engineering"),default="study")
    run(parser.parse_args())
