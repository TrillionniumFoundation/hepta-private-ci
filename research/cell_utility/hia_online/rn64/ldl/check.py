"""Independent local check of the upstream symbolic menu and the exact binary."""
from hashlib import sha256
from importlib.util import module_from_spec,spec_from_file_location
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

from budget159.reproduce import require

EXPORTS = (("ldl159_rne",68696),)
PINS = {
    "native_lsq159_kernel_reference_v1/CASES.py":"7352fff5941b091d3d6b7c39767dcc4bf81202fb09f7153016dc4979e4fef48f",
    "native_lsq159_kernel_reference_v1/REFERENCE.py":"5c95fa999483289ffe8283b909a5d1cd78b660511eb7d9f7cb23f072a27d22be",
    "native_lsq159_kernel_v1/LDL159.hia":"394f5f65e8806ab1f6b3f92bb091af2b4b1bc60d881e021645647f21a781987e",
    "native_core_budget_v1/FREEZE.json":"05911b855abd2870036c9ec23b2fb2524d604d2e04089486ce7a11c937e41b30"}
EXPECTED = {
    "worker_sha256":"04e4127693499c2eb6e25b9e2551d5c3ee1969c0878e1a8c0504a138b80da94c",
    "backend_sha256":"f945dba0decc9c0b0bca13574b88da569c9ff46d6619d8abe5eca6678a2805b4",
    "catalog_sha256":"e1cbb7889780268d2e41a94daf9f867323065a00b27b0f28df981c37b4c50163"}
CORE = "2501312e959826cbd51538b96c613a13223911665efdad938ebbcca457dee7f9"
MACHINE = "62bc12322b04b40c9833024b3c4b7b2fae4693e53688bd3cc150b484b1525745"
LIMITS = dict(timeout_ms=1200000,memory_bytes=512*1024**2,foreign_buffer_exports=EXPORTS)


def pins(root):
    from hepta.hia_agent_contract import installation_manifest
    require(installation_manifest()==EXPECTED,"installation")
    for f,expected in PINS.items():
        require(sha256((root/f).read_bytes()).hexdigest()==expected,f)


def build(root,tmp):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_agent_service import _signatures
    from hepta.hia_program_native import build_program_machine
    p = assemble_program((root/"native_lsq159_kernel_v1/LDL159.hia").read_text())
    require(p.sha256==CORE,"program")
    dst = tmp/"program.so"
    m = build_program_machine(p,dst,linker="ld",foreign_buffer_exports=EXPORTS)
    raw = dst.read_bytes()
    require(sha256(raw).hexdigest()==m["artifact_sha256"]==MACHINE and len(raw)==63728,"machine code")
    return p,raw,_signatures(p,EXPORTS)


def load(root,name):
    f = root/"native_lsq159_kernel_reference_v1"/(name+".py")
    spec = spec_from_file_location(name,f)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def menu(root):
    m,ref = load(root,"CASES"),load(root,"REFERENCE")
    jobs = []
    for row in m.grouped_cases()["ldl"]:
        answer = ref.expected(row)
        expected = ref.observation(row,answer)
        require(expected["values"]==[row["contract_expected_status"]],"symbolic status")
        case = dict(function=row["function"],arguments=row["arguments"],expected=expected)
        out = [bytes.fromhex(s) for s in (row["arguments"][0]["bytes_hex"],
               answer["workspace_hex"],answer["output_hex"])]
        jobs.append((row["id"],case,out))
    require(len(jobs)==len({x[0] for x in jobs})==12,"case count")
    return jobs


def observe(ret,identity,expected):
    require(ret["status"]=="returned" and ret["termination_confirmed"] and ret["returncode"]==0,
            str((ret["status"],ret.get("returncode"),str(ret.get("stderr",""))[:160])))
    report = ret["report"]
    require(report["complete"] and report["completed_cases"]==report["planned_cases"]==1,"complete")
    require(report["artifact_sha256"]==identity,"identity")
    row, = report["observations"]
    require(not row.get("mismatch") and {key:row[key] for key in expected}==expected,"observation")
    return row


def native(kernel,case):
    from hepta.hia_agent_runner import run_native_batch
    _,image,sigs = kernel
    ret = run_native_batch(image,sigs,[case],capture_buffers=True,**LIMITS)
    observe(ret,MACHINE,case["expected"])
    require(ret["buffer_snapshots"]==[dict(case=0,buffers=case["expected"]["buffers"])],"post-exit")
    captured = [r["data"] for r in ret["captured_buffers"]]
    return captured,dict(native_ns=int(ret["report"]["total_native_ns"]),wall_ns=int(ret["wall_ns"]))


def reference(program,case):
    from hepta.hia_agent_runner import run_reference_batch
    from hepta.hia_core_step_budget import FIELD,POLICY_SCHEMA,RESEARCH_PROFILE,RESEARCH_MAX_STEPS
    policy = {"schema":POLICY_SCHEMA,"profile":RESEARCH_PROFILE,FIELD:RESEARCH_MAX_STEPS}
    ret = run_reference_batch(program,[case],core_step_policy=policy,**LIMITS)
    row = observe(ret,CORE,case["expected"])
    ledger = row["ledger"]
    require(ret["report"]["core_step_policy"]==ledger["core_step_policy"]==policy,"policy")
    require(0<ledger["steps"]<=RESEARCH_MAX_STEPS==100000000,"steps")
    return ledger["steps"],int(ret["wall_ns"])


def record(path,value):
    with path.open("x") as stream:
        print(json.dumps(value,sort_keys=True,indent=2,allow_nan=False),file=stream)


def run(root,out):
    out.mkdir()
    start = monotonic_ns()
    pins(root)
    jobs = menu(root)
    prep = monotonic_ns()-start
    rows,clocks = {},{}
    with TemporaryDirectory(dir=out) as tmp:
        t = monotonic_ns()
        kernel = build(root,Path(tmp))
        compile_time = monotonic_ns()-t
        for label,case,expected in jobs:
            captured,clocks[label] = native(kernel,case)
            require(captured==expected,"returned bytes")
            rows[label] = dict(expected=case["expected"],native_matches_bytes=True)
            print(label,"native",clocks[label]["native_ns"],flush=True)
        for label,case,_ in jobs:
            steps,elapsed = reference(kernel[0],case)
            require(steps<=90911072,"published static bound")
            rows[label].update(steps=steps,core_matches=True)
            clocks[label]["reference_wall_ns"] = elapsed
            print(label,"Core",steps,flush=True)
    pins(root)
    record(out/"results.json",dict(menu=rows,program=CORE,image=MACHINE,installation=EXPECTED,
                                    sources=PINS,model_updates=0))
    record(out/"timing.json",dict(rows=clocks,setup_ns=prep,build_ns=compile_time,
                                   total_ns=monotonic_ns()-start))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
