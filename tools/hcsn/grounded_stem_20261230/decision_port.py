"""Exercise the real typed Control/Decision journal with the frozen HIA v9 policy.

Linux CPU, local shadow replay only. Never loads a new cohort or grants authority.
"""
from collections import Counter
from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import tracemalloc

from hia_cell_bridge import MODEL, Q, digest, need, observe, probe, wire

HERE = Path(__file__).resolve().parent
PIN = "cd79f5edd17f6e50c24c00702c6d1b12644d28ad"
FILES = {
    "decision_port_sources.sha256":"5a00ed6b9449f39512883b6e31ce4c373e8f569322cc52d357b3f014e769bfed",
    "decision_port.lock":"57290f774f768b97c8b58ca06550ceebc7553516094f973d5a8fd7d5c1fd5265",
    "hia-vm-sources.sha256":"36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48",
    "hia_cell_bridge.py":"e1f05c72efbce1ebb2e404c406be8819909532c3ed80be62ed399ccfe3a97fca",
    "propose_probe.py":"6c6f902bff132885bbd2f2ed7d3b42666655e1b3d06fc1c1b83f015a9dde7336",
    "propose_receipts.json":"17e4872c489730a03ca61a3ae5a793c5e36e2d88644e2e87c0d47d2b7e8d335e",
}
STEM = {
    "stem.py":"ceffc3bd724bc4c1ce120678b502d27782057e9fb0c225aae18881809f55da25",
    "hia_theta.py":"f67fe08b53e875d30ea919b33634603a19daf5479293f7d3fd4b9ec586daa1e7",
}
WORKSPACE = """[workspace]
resolver="3"
members = ["hepta-types","hepta-infer-core","hepta-neuron","probe"]
[workspace.package]
edition="2024"
version="0.1.0"
license="Apache-2.0"
[workspace.lints.rust]
[workspace.dependencies]
sha2="=0.10.9"
serde="1"
serde_json="1"
pretty_assertions="1"
"""
PROBE = """[package]
name="hia-decision"
edition="2024"
version="0.1.0"
[dependencies]
codex-hepta-infer-core = {path="../hepta-infer-core"}
codex-hepta-types = {path="../hepta-types"}
codex-hepta-neuron = {path="../hepta-neuron"}
serde = {workspace=true,features=["derive"]}
serde_json={workspace=true}
[lints]
workspace=true
"""


def hashed(path):
    return sha256(path.read_bytes()).hexdigest()


def checked(root, name):
    for line in (HERE/name).read_text().splitlines():
        pin, path = line.split("  ", 1)
        raw = (root/path).read_bytes()
        need(sha256(raw).hexdigest() == pin, "changed source " + path)
        yield path, raw


def verify_inputs(vm):
    for root, files in [(HERE, FILES), (MODEL, probe.FROZEN), (MODEL.parent/"programmed_stem_20261230", STEM)]:
        for path, pin in files.items():
            need(hashed(root/path) == pin, "changed input " + path)
    vm_files = dict(checked(vm, "hia-vm-sources.sha256"))
    sys.path.insert(0, str(vm))
    from policy import ThetaMemory, SPEC
    import hepta.hia_program
    need(Path(hepta.hia_program.__file__).resolve() == (vm/"hepta/hia_program.py").resolve(), "VM path")
    need(SPEC["threshold"] == 100 and SPEC["margin"] == 1, "unsupported gate")
    return ThetaMemory(backend="hia"), len(vm_files)


def compile_port(root, work):
    for path, data in checked(root, "decision_port_sources.sha256"):
        out = work/Path(path).relative_to("codex-rs")
        out.parent.mkdir(exist_ok=True, parents=True)
        out.write_bytes(data)
    (work/"probe/src").mkdir(parents=True)
    (work/"Cargo.toml").write_text(WORKSPACE)
    (work/"Cargo.lock").write_bytes((HERE/"decision_port.lock").read_bytes())
    (work/"probe/Cargo.toml").write_text(PROBE)
    (work/"probe/src/main.rs").write_bytes((HERE/"decision_port.rs").read_bytes())
    subprocess.run(["cargo","build","--locked","-p","hia-decision","--target-dir",str(work/"target")],
                   cwd=work,check=True)
    return work/"target/debug/hia-decision"


def channels(packet):
    """Preserve original child and mother scores, with one explicit abstention slot."""
    if packet["kind"] == "pre_vm_abstain":
        return [0]*5, [0]*5
    drive, pred = packet["drive_q24"], packet["prediction_q24"]
    need(packet["kind"] == "hia" and 1 <= len(drive) == len(pred) <= 4, "unsupported candidate shape")
    best = max(drive)
    choice = drive.index(best) if best >= 100*(Q//2048) and drive.count(best) == 1 else -1
    need(choice == packet["index"], "VM gate mismatch")
    # A threshold rejection already maps to no positive activation. Resolve a positive tie
    # with a strictly larger abstention drive, so native index tie-breaking cannot override it.
    stop = best + Q//2048 if best >= 100*(Q//2048) and choice < 0 else 0
    need(stop <= 8*Q, "tie outside Q24 channel")
    return drive+[0]*(4-len(drive))+[stop], pred+[0]*(5-len(pred))


def forward(obs, kernel):
    """No labels, reference action, case ID, score target, or prior history in this call."""
    need(set(obs) == {"nodes","p","q"} and len(obs["nodes"]) <= 4, "unknown observation")
    action, packet = observe(obs, kernel)
    drive, pred = channels(packet)
    actual = None if action is None else [list(action.point), action.text]
    slot = 4 if action is None else packet["index"]
    error = max(abs(a-b) for a,b in zip(drive,pred,strict=True))
    return {
        "slot":slot, "actual":actual, "drive":drive, "prediction":pred,
        "artifact":digest([obs,packet,actual]), "vm":packet["kind"]=="hia",
        "confidence":1_000_000 - min(1_000_000,error*1_000_000//(16*Q)),
        "ood":min(1_000_000,error*1_000_000//(8*Q)),
    }


def calibration(rows):
    """Descriptive only. Exact single-step match, ten equal-width confidence bins."""
    need(len(rows)==100, "calibration denominator")
    bins = [[0,0,0] for _ in range(10)]
    negatives = []
    for row in rows:
        c = row["confidence"]
        need(type(c) is int and 0 <= c <= 1_000_000, "bad confidence")
        b = bins[min(9,c//100_000)]
        b[0] += 1
        b[1] += c
        b[2] += int(row["actual"] == row["expected"])
        if row["expected"] is None:
            negatives.append([row["artifact"], row["ood"], row["actual"] is not None])
    need(len(negatives)==50, "negative denominator")
    return dict(ece=sum(abs(s-1_000_000*k) for _,s,k in bins)//len(rows),
                far=sum(r[2] for r in negatives)*1_000_000//len(negatives),
                calibration=digest(bins), rejection=digest(negatives))


def prepass(samples,kernel):
    refs = json.loads((HERE/"propose_receipts.json").read_bytes())
    need(refs["model"] == probe.FROZEN and refs["cases_sha256"] == probe.CASES, "reference mismatch")
    rows = []
    for case, ref in zip(samples,refs["entries"],strict=True):
        row=forward(probe.observation(case),kernel)
        expected=probe.result(case,None)["expected"]
        need(ref["id"]==case["id"] and ref["actual"]==row["actual"] and ref["expected"]==expected,
             "prepass diverged from published baseline")
        rows.append(dict(row,expected=expected))
    return rows


def validate_record(record, request, row):
    need(record["request"]==request and record["slot"]==row["slot"], "native decision disagrees")
    need(record["ppm"]==[1_000_000 if i==row["slot"] else 0 for i in range(5)], "invalid propensity")
    need(all(record[k]==row[k] for k in ("confidence","ood")), "native calibration differs")
    need(all(record[k]>0 for k in ("rss","transient","state","latency")), "unmeasured execution")


def serve(proc, spec, obs, kernel, baseline):
    def send(value):
        proc.stdin.write(wire(value)+b"\n")
        proc.stdin.flush()
    def read():
        line = proc.stdout.readline()
        need(bool(line),"native diagnostic stopped")
        return json.loads(line)
    send(spec)
    records, rows = [], []
    tracemalloc.start()
    try:
        for item in obs:
            text = wire(item).decode("utf-8")
            need(len(text.encode()) <= 512, "encoder capacity")
            send(text)
            query = read()
            need(query["observation"] == text,"Q24 roundtrip")
            tracemalloc.reset_peak()
            before = tracemalloc.get_traced_memory()[0]
            row = forward(json.loads(query["observation"]),kernel)
            transient = tracemalloc.get_traced_memory()[1] - before
            rss = int(Path("/proc/self/status").read_text().split("VmRSS:",1)[1].split()[0])*1024
            # Only actual channels and their observation digest cross back. Rust selects the slot.
            send(dict(request=query["request"], drive=row["drive"], prediction=row["prediction"],
                      artifact=row["artifact"], rss=rss, transient=transient))
            record = read()
            validate_record(record, query["request"], row)
            records.append(record)
            rows.append(row)
        result=read()
    finally:
        tracemalloc.stop()
    need(proc.wait()==0 and proc.stdout.read()==b"", "native run incomplete")
    for row, ref in zip(rows,baseline,strict=True):
        row["expected"]=ref["expected"]
        need(row==ref, "live replay changed")
    return records,rows,result


def aggregate(records,rows,result):
    need(len(records)==len(rows)==len({r["subject"] for r in records})==100, "incomplete journal")
    need(all(result[k]==100 for k in ("committed","cold_replayed","calls","incomplete_rejected"))
         and result["authority"]=="DENY_ALL" and result["first_missing"]=="DecisionRegret"
         and all(result[k] is True for k in ("ece_fixture_rejected","far_fixture_rejected",
             "wrong_family_rejected","wrong_journal_frontier_rejected")), "native checks")
    labels = Counter()
    for r in rows:
        a,b = r["actual"],r["expected"]
        if b is None:
            labels["correct_reject" if a is None else "false_action"]+=1
        elif a is None:
            labels["missed_action"]+=1
        else:
            labels["correct_action" if a==b else "wrong_action"]+=1
    need(labels==json.loads((HERE/"propose_receipts.json").read_bytes())["counts"], "diagnostic outcomes")
    vm = sum(r["vm"] for r in rows)
    covered = sum(r["slot"]<4 for r in records)
    propensity = sum(r["ppm"][r["slot"]] for r in records)//len(records)
    summary = dict(native=result, single_decision=labels, in_sample=calibration(rows),
        hia_action_calls=vm, hia_parent_calls=vm, before_vm_abstentions=len(rows)-vm,
        vm_abstentions=vm-covered, observations=len(rows),
        diagnostic_ppm=dict(DecisionCoverage=covered*10_000,DecisionAbstention=(100-covered)*10_000,
            DecisionPropensity=propensity),
        missing=["DecisionRegret","DecisionTaskSuccess"], accepted_role_metrics=0,
        device_actions=0, formal_admission=False, independent_window=False,
        replay_digest=digest(rows))
    telemetry=dict(role_evidence_sha256=digest([r["subject"] for r in records]))
    for key in ("latency","queue","rss","transient","state"):
        values=sorted(r[key] for r in records)
        telemetry[key]=dict(min=values[0],p95=values[94],p99=values[98],max=values[-1])
    return summary, telemetry


def replay(binary,work,kernel,vm_files):
    samples=probe.cases()
    observations=[probe.observation(c) for c in samples]
    baseline=prepass(samples,kernel)
    rust=hashed(HERE/"decision_port.rs")
    python=hashed(HERE/"decision_port.py")
    model=digest([probe.FROZEN,STEM,FILES,rust,python])
    spec=dict(model=model, head=probe.FROZEN["policy.py"], weights=probe.FROZEN["weights.json"],
              runtime=digest([hashed(binary),FILES["hia-vm-sources.sha256"],sys.version]),
              host=digest([platform.system(),platform.machine(),platform.release(),os.cpu_count()]),
              baseline=FILES["propose_receipts.json"],observations=digest(observations),
              **calibration(baseline))
    with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=work) as proc:
        try:
            records,rows,result=serve(proc,spec,observations,kernel,baseline)
        except BaseException:
            proc.kill()
            raise
    summary,timing=aggregate(records,rows,result)
    return dict(schema="research.hcsn.native-decision.v1",commit=PIN,vm_files=vm_files,
                model=model,probe=probe.CASES,results=summary,run_specific=timing)


def run(source,vm):
    kernel,vm_files=verify_inputs(vm)
    with tempfile.TemporaryDirectory(prefix="decision-port-") as temp:
        work=Path(temp)
        return replay(compile_port(source,work),work,kernel,vm_files)


def compare(output,expected):
    """Timestamps enter the evidence digest. Check its format, not equality across runs."""
    fields = {"latency","queue","rss","transient","state"}
    for doc in (output,expected):
        measured = doc["run_specific"]
        need(set(measured)==fields|{"role_evidence_sha256"}, "unexpected telemetry")
        root = measured["role_evidence_sha256"]
        need(len(root)==64 and int(root,16)>0 and bytes.fromhex(root).hex()==root, "summary digest")
        for key in fields:
            p = measured[key]
            need(set(p)=={"min","p95","p99","max"} and all(type(x) is int for x in p.values())
                 and 0<=p["min"]<=p["p95"]<=p["p99"]<=p["max"],"invalid telemetry")
    need(wire({**expected,"run_specific":None})==wire({**output,"run_specific":None}),
         "deterministic summary differs")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--vm",type=Path,required=True)
    parser.add_argument("--check",type=Path)
    args=parser.parse_args()
    output=run(args.source.resolve(),args.vm.resolve())
    if args.check:
        compare(output,json.loads(args.check.read_bytes()))
    print(json.dumps(output,sort_keys=True,indent=2))
