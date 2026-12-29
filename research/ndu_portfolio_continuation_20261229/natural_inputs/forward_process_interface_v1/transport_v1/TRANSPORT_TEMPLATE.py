"""Bounded real-adapter qualification through declared private CPU600 inputs."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib

PACKET_B64=None


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def zip_bytes(members):
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w",zipfile.ZIP_DEFLATED) as archive:
        for name,raw in sorted(members.items()):
            archive.writestr(name,raw)
    return buffer.getvalue()


def main():
    os.umask(0o077)
    started=time.monotonic()
    allowed=sorted(os.sched_getaffinity(0))
    assert allowed
    os.sched_setaffinity(0,set(allowed[:min(2,len(allowed))]))
    resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
    packet=json.loads(zlib.decompress(base64.b64decode(PACKET_B64,validate=True)))
    assert packet["schema"]=="hepta.real-forward-transport-inputs.v1"
    destination=Path.cwd()
    work=Path(tempfile.mkdtemp(prefix="hepta-real-forward-v1-"))
    public,private_inputs,private_state,private_replay_weights={},{},{},{}
    identities={}
    for name,row in packet["sources"].items():
        path=Path(name)
        assert not path.is_absolute() and ".." not in path.parts
        raw=base64.b64decode(row["base64"],validate=True)
        assert len(raw)==row["bytes"] and sha(raw)==row["sha256"]
        target=work/path
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(raw)
        public["source/"+name]=raw
        identities[name]={k:v for k,v in row.items() if k!="base64"}
    private_root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    assert private_root.is_absolute() and private_root.is_dir()
    assert len(packet["private_inputs"])==10
    for name,row in packet["private_inputs"].items():
        assert Path(name).name==name
        path=private_root/name
        assert path.is_file() and not path.is_symlink() and path.stat().st_nlink==1
        assert path.stat().st_size==row["bytes"]<=4*1024*1024
        raw=path.read_bytes()
        assert sha(raw)==row["sha256"]
        private_inputs["inputs/"+name]=raw
    assert sum(map(len,private_inputs.values()))==1553084
    assert packet["private_inputs"]["INPUT_MANIFEST.json"]["sha256"]=="b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998"
    repo=work/"science_repo"
    script=repo/"research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1/qualify_real.py"
    output=work/"private_results"
    command=[sys.executable,"-B",str(script),"--mode","full","--repo",str(repo),
        "--private-inputs",str(private_root),"--manifest-sha256",packet["private_inputs"]["INPUT_MANIFEST.json"]["sha256"],
        "--output",str(output)]
    env=dict(os.environ,OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2",
             NUMEXPR_NUM_THREADS="2",PYTHONDONTWRITEBYTECODE="1")
    out_path,err_path=work/"qualify.stdout.log",work/"qualify.stderr.log"
    science_start=time.monotonic()
    timed_out=False
    with out_path.open("xb") as out,err_path.open("xb") as err:
        process=subprocess.Popen(command,cwd=repo,env=env,stdout=out,stderr=err,start_new_session=True)
        try:
            code=process.wait(timeout=240)
        except subprocess.TimeoutExpired:
            timed_out=True
            os.killpg(process.pid,signal.SIGTERM)
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL)
                process.wait(timeout=3)
            code=124
    science_seconds=time.monotonic()-science_start
    public["logs/qualify.stdout.log"]=out_path.read_bytes()
    public["logs/qualify.stderr.log"]=err_path.read_bytes()
    allowed_public={"QUALIFICATION.json","BEFORE_RESUME.json","RESUME_PROCESS_RECEIPT.json",
                    "resume.stdout.log","resume.stderr.log","resume_child/QUALIFICATION.json"}
    if output.exists():
        for path in sorted(output.rglob("*")):
            assert not path.is_symlink()
            if not path.is_file():
                continue
            name=path.relative_to(output).as_posix()
            assert path.stat().st_size<=4*1024*1024
            target=public if name in allowed_public else (private_replay_weights if name.startswith("resume_weights_only/") else private_state)
            target["results/"+name]=path.read_bytes()
    report=json.loads((output/"QUALIFICATION.json").read_bytes()) if (output/"QUALIFICATION.json").is_file() else {}
    passed=code==0 and report.get("passed") is True
    for name,row in identities.items():
        assert sha((work/name).read_bytes())==row["sha256"]
    for name,row in packet["private_inputs"].items():
        assert sha((private_root/name).read_bytes())==row["sha256"]
    receipt=dict(schema="hepta.real-forward-transport.v1",execution_passed=passed,
        scientific_exit_code=code,timed_out=timed_out,scientific_elapsed_seconds=science_seconds,
        elapsed_seconds=time.monotonic()-started,command=command,source_identities=identities,
        private_input_identities=packet["private_inputs"],source_candidate_sha256=packet["source_candidate_sha256"],
        bundle_sha256=sha(Path(__file__).read_bytes()),python=platform.python_version(),working_directory=str(work),
        resources=dict(affinity=sorted(os.sched_getaffinity(0)),rlimit_as_soft_hard=list(resource.getrlimit(resource.RLIMIT_AS)),
            scientific_timeout_seconds=240,torch_threads=2,torch_interop_threads=1,
            child_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss),
        selected_checkpoint_sha256=report.get("selected_checkpoint_sha256"),qualification_passed=report.get("passed") is True,
        scope="Three independent real TRAIN requests, historical trained weights, finite forward/replay/accounting qualification; video unavailable.",
        model_training_performed=False,external_delivery_acknowledged=False)
    public["RUN_RECEIPT.json"]=(json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    groups={"forward_public_results.zip":public,"forward_private_inputs.zip":private_inputs,
            "forward_private_state.zip":private_state,"forward_private_replay_weights.zip":private_replay_weights}
    artifacts={}
    for name,members in groups.items():
        raw=zip_bytes(members)
        # Compute the archive in memory before writing under the platform file cap.
        # This fixed qualification has <1.56 MiB in either weights/input group.
        assert len(raw)<=4*1024*1024,(name,len(raw))
        path=destination/name
        with path.open("xb") as target:
            target.write(raw)
        assert sha(path.read_bytes())==sha(raw)
        artifacts[name]=dict(bytes=len(raw),sha256=sha(raw),is_private=name!="forward_public_results.zip",
                             members=len(members),uncompressed_bytes=sum(map(len,members.values())))
    receipt["artifacts"]=artifacts
    assert sum(row["bytes"] for row in artifacts.values())<96*1024*1024
    with (destination/"bundle_receipt.json").open("x") as f:
        json.dump(receipt,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")
    print(json.dumps({k:v for k,v in receipt.items() if k not in ("source_identities","private_input_identities")}),flush=True)
    return 0 if passed else 1


if __name__=="__main__":
    raise SystemExit(main())
