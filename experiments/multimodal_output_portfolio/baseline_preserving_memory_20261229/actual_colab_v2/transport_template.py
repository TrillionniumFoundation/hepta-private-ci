"""Transport the frozen baseline-preserving v2 qualification with private inputs."""
import base64
import hashlib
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
import traceback
import zipfile
import zlib

PACKET_B64 = None
FREEZE_SHA = "89683d3d39fb7e99e3d840a3dec49000ea91f31a89db2d0e89ef3bc2e426c0a4"
MODULE = "experiments.multimodal_output_portfolio.baseline_preserving_memory_20261229.qualify"
PREFIX = "experiments/multimodal_output_portfolio/baseline_preserving_memory_20261229/"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")


def identity(path):
    data=path.read_bytes()
    return dict(bytes=len(data),sha256=digest(data))


def main():
    os.umask(0o077); begin=time.perf_counter(); destination=Path.cwd()
    work=Path(tempfile.mkdtemp(prefix="hepta-baseline-preserving-v2-")); repo=work/"science_repo"
    output=work/"results"; members={}; receipt=dict(schema="hepta.baseline-preserving-transport.v2",
        source_freeze_sha256=FREEZE_SHA,training_steps=0,optimizer_steps=0,execution_passed=False,
        timed_out=False,exit_code=None,private_checkpoint_bytes_in_public_artifact=False)
    try:
        packet=json.loads(zlib.decompress(base64.b64decode(PACKET_B64,validate=True)))
        for name,item in packet["files"].items():
            relative=Path(name)
            assert not relative.is_absolute() and ".." not in relative.parts
            data=base64.b64decode(item["base64"],validate=True)
            assert len(data)==item["bytes"] and digest(data)==item["sha256"]
            path=repo/relative; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(data)
            members["source/"+name]=data
        freeze_path=repo/PREFIX/"SOURCE_FREEZE.json"
        assert digest(freeze_path.read_bytes())==FREEZE_SHA
        freeze=json.loads(freeze_path.read_text())
        assert all(digest((repo/name).read_bytes())==sha for name,sha in freeze["scientific_sources"].items())
        spec=json.loads((repo/PREFIX/"PRE_RUN_PROTOCOL.json").read_text())
        private=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        before={name:identity(private/name) for name in spec["private_inputs"]}
        assert before==spec["private_inputs"]
        receipt["private_input_identities"]=before
        bootstrap=work/"bootstrap.py"
        bootstrap.write_text("""import json,os,resource,runpy,sys
from pathlib import Path
sys.dont_write_bytecode=True
cfg=json.loads(sys.argv[1])
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
limits=dict(cpu_affinity=sorted(os.sched_getaffinity(0)),address_space_limit=list(resource.getrlimit(resource.RLIMIT_AS)),threads={k:os.environ.get(k) for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS")})
Path(cfg["limits"]).write_text(json.dumps(limits,indent=2)+"\\n")
os.chdir(cfg["repo"]);sys.path.insert(0,cfg["repo"])
sys.argv=["qualify","--baseline-dir",cfg["private"],"--output-dir",cfg["output"]]
runpy.run_module(cfg["module"],run_name="__main__")
""")
        limits_path=work/"RESOURCE_LIMITS.json"
        config=dict(repo=str(repo),private=str(private),output=str(output),module=MODULE,limits=str(limits_path))
        env=dict(os.environ,OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",
                 NUMEXPR_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
        command=[sys.executable,"-I","-u",str(bootstrap),json.dumps(config)]
        started=time.perf_counter()
        stdout,stderr=work/"STDOUT.txt",work/"STDERR.txt"
        with stdout.open("wb") as out,stderr.open("wb") as err:
            child=subprocess.Popen(command,cwd=repo,env=env,stdout=out,stderr=err,start_new_session=True)
            try:
                receipt["exit_code"]=child.wait(timeout=60)
            except subprocess.TimeoutExpired:
                receipt["timed_out"]=True
                os.killpg(child.pid,signal.SIGTERM)
                try:child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
        receipt["child_elapsed_seconds"]=time.perf_counter()-started
        limits=json.loads(limits_path.read_text())
        receipt["actual_resource_limits"]=limits
        receipt["resource_gate_passed"]=(len(limits["cpu_affinity"])==1 and
            limits["address_space_limit"]==[2147483648,2147483648] and
            all(value=="1" for value in limits["threads"].values()))
        receipt["source_and_private_inputs_unchanged"]=(all(identity(private/name)==item for name,item in before.items())
            and all(digest((repo/name).read_bytes())==sha for name,sha in freeze["scientific_sources"].items())
            and digest(freeze_path.read_bytes())==FREEZE_SHA)
        report=json.loads((output/"QUALIFICATION.json").read_text()) if (output/"QUALIFICATION.json").exists() else {}
        receipt["scientific_seconds"]=report.get("elapsed_seconds")
        receipt["scientific_all_passed"]=report.get("all_passed") is True
        receipt["group_records"]=report.get("group_records")
        receipt["individual_cases"]=report.get("total_individual_cases")
        receipt["execution_passed"]=(receipt["exit_code"]==0 and not receipt["timed_out"]
            and receipt["resource_gate_passed"] and receipt["source_and_private_inputs_unchanged"]
            and receipt["scientific_all_passed"] and receipt["individual_cases"]==52)
    except Exception:
        receipt["failure"]=traceback.format_exc()
    finally:
        receipt.update(elapsed_seconds=time.perf_counter()-begin,python=platform.python_version(),
            child_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            transport_source_sha256=digest(Path(__file__).read_bytes()),scientific_timeout_seconds=60)
        for path in output.glob("*.json") if output.exists() else []:
            assert not path.is_symlink() and path.stat().st_size<=4*1024*1024
            members["results/"+path.name]=path.read_bytes()
        for name in ("bootstrap.py","RESOURCE_LIMITS.json","STDOUT.txt","STDERR.txt"):
            if (work/name).exists():members["execution/"+name]=(work/name).read_bytes()
        members["RUN_RECEIPT.json"]=(json.dumps(receipt,indent=2,allow_nan=False)+"\n").encode()
        assert sum(map(len,members.values()))<4*1024*1024
        archive=destination/"baseline_preserving_functional_results.zip"
        with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED) as target:
            for name,data in members.items():target.writestr(name,data)
        receipt["artifact"]=identity(archive)
        write(destination/"bundle_receipt.json",receipt)
        print(json.dumps(receipt),flush=True)
    return 0 if receipt["execution_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
