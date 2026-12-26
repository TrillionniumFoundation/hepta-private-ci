"""Check both HIA Core and its byte-identical native artifact independently of the remote runner."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = "f33d8da316de8fdf27b504371f1a5310997ff548"
SOURCES = {
    "PRIMITIVES.hia":"1f860d095d12e050df001ce578345fd3e7c092b59a58dde47a283c4f559831b2",
    "reference_prepare_v1/CASES.py":"c56faa8105baaa23e276e30dfad9d3a0569afbc850ab5a33e86938c4c7c3fcb8",
    "reference_prepare_v1/REFERENCE.py":"8c8da0c1fac31c952adc2b2b52902e55dfbc2a728a15f1103826db5485ed890a",
}
EXPORTS = tuple((f,1024) for f in ("f64_add_rne","f64_mul_rne","f64_dot53_rne"))
IMAGE = "edc63728bf4b11434f3fd8c39a4ae2eca8bd9f81a41685ca1f98907cc54a54fa"
CORE = "c67d809c8ce3469124f173741b72b5034afda6504cb37ca7af7bfc8d288ffc93"


def require(ok,why):
    if not ok:
        raise ValueError(why)


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def verified(root,src):
    def git(*cmd):
        return subprocess.check_output(["git","-C",str(root),*cmd])
    require(git("rev-parse","HEAD").decode().strip()==ROOT,"Hepta revision")
    require(not git("status","--short","--untracked-files=all","--","hepta"),"dirty Hepta")
    for name,h in SOURCES.items():
        require(sha256((src/name).read_bytes()).hexdigest()==h,name)
    require(not any(k=="hepta" or k.startswith("hepta.") for k in sys.modules),"fresh process")
    sys.path.insert(0,str(root))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_agent_service import _signatures
    from hepta.hia_program_native import build_program_machine
    program = assemble_program((src/"PRIMITIVES.hia").read_bytes())
    require(program.sha256==CORE,"wrong core")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)/"rn.so"
        record = build_program_machine(program,out,linker="ld",foreign_buffer_exports=EXPORTS)
        image = out.read_bytes()
    require(sha256(image).hexdigest()==IMAGE==record["artifact_sha256"] and len(image)==34712,
            "native bytes differ")
    return ((program,image,_signatures(program,EXPORTS)),
            module("fixed_cases",src/"reference_prepare_v1"/"CASES.py"),
            module("rational",src/"reference_prepare_v1"/"REFERENCE.py"))


def compare(kernel,cases,vm=False):
    from hepta.hia_agent_runner import run_native_batch,run_reference_batch
    program,image,sigs = kernel
    opts = dict(timeout_ms=120000,memory_bytes=512*1024*1024,foreign_buffer_exports=EXPORTS)
    if vm:
        reply = run_reference_batch(program,cases,**opts)
    else:
        reply = run_native_batch(image,sigs,cases,**opts)
    require(reply["status"]=="returned" and reply["termination_confirmed"],str(reply["status"]))
    info = reply["report"]
    require(info["artifact_sha256"]==(CORE if vm else IMAGE),"wrong runner identity")
    require(info["complete"] and info["completed_cases"]==len(cases),"batch short")
    for row,case in zip(info["observations"],cases,strict=True):
        expected = case["expected"]
        require(not row.get("mismatch",False) and {k:row[k] for k in expected}==expected,
                "HIA observation mismatch")
    return dict(process_wall_ns=int(reply["wall_ns"]),native_ffi_ns=int(info.get("total_native_ns","0")))


def run(root,src):
    started = time.perf_counter_ns()
    kernel,c,r = verified(root,src)
    build = time.perf_counter_ns()-started
    g = c.grouped_cases()
    rows = []
    for group in ("add","multiply","dot53"):
        for case in g[group]:
            expected = r.observation(case,r.expected(case))
            rows.append(dict(function=case["function"],arguments=case["arguments"],expected=expected))
    require(len(rows)==480,"case count")
    elapsed = {}
    for name in ("native","core"):
        for rep in range(2):
            elapsed[name+str(rep)] = compare(kernel,rows,vm=name=="core")
            print(name,rep,"passed",flush=True)
    return dict(hepta=ROOT,core=CORE,native=IMAGE,files=SOURCES,counts={k:len(v) for k,v in g.items()},
                canonical_cases=sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
                observations_per_backend=2*len(rows)),dict(build_wall_ns=build,runs=elapsed)


def save(folder,result,times):
    for name,data in (("results",result),("timing",times)):
        (folder/(name+".json")).write_text(json.dumps(data,allow_nan=False,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    for key in ("hepta","source","out"):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    save(args.out,*run(args.hepta.resolve(),args.source.resolve()))
