"""Read-only pinned sources, native HCSN decisions and host-controlled generational replay."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import struct
import tempfile

D = Path(__file__).resolve().parent
BASE = D.parent / "joint_genesis"
PIN = "0194eecb144d254047fa37c0c93709b100cd80ef447880b4e97001833636ce7e"
NAMES = ["main.rs","head.rs","proposal.rs","journal.rs","neuron.rs","policy.rs"]


def build_api():
    assert sha256((BASE / "replay.py").read_bytes()).hexdigest() == PIN
    spec = importlib.util.spec_from_file_location("genesis", BASE / "replay.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.D = D
    mod.NAMES = NAMES
    return mod


def prepare(here, work):
    build_api().prepare(here, work)



PINS = {
    "design.py": "bcf12c917cb8a6d538d0875617188c3a4572d92fed833882da8810b9d6c440c7",
    "RESULTS.json": "f01fee4b572a449212ea8c7ef1513c674e7255e41154206e38077ea77306d731",
}
PARENT = D.parent / "joint_adopt"


def inputs(work):
    for name, pin in PINS.items():
        assert sha256((PARENT/name).read_bytes()).hexdigest() == pin
    spec = importlib.util.spec_from_file_location("design", PARENT/"design.py")
    trial = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trial)
    report = json.loads((PARENT/"RESULTS.json").read_bytes())
    rounds = report["rounds"]
    rows = []
    for r in rounds:
        cases = trial.draw(bytes.fromhex(r["seed"]))
        assert trial.sha(trial.encoded(cases)) == r["cases"] and len(cases) == 4096
        rows.extend(cases)
    payload = bytearray()
    refs = [rounds[0]["freeze"]["old"], rounds[0]["active"], rounds[1]["active"]]
    for key, ref in zip(("wide", "exact", "source"), refs):
        page = (work/"signal/linked"/(key+"34.u8")).read_bytes()
        assert sha256(page).hexdigest() == ref["page"]
        data = page[70328:70816]
        pack = bytes(sum(x << j for j, x in enumerate(data[i:i+8])) for i in range(0, 488, 8))
        assert sha256(pack).hexdigest() == ref["code"]
        payload.extend(page)
    assert sha256((work/"signal/linked/source34.f32").read_bytes()).hexdigest() == refs[2]["matrix"]
    assert [r[2] for r in report["history"]] == [refs[i]["matrix"] for i in (0,1,2,1,0)]
    for role, kind, a, d, e in rows:
        payload.extend(struct.pack("<BBhhh",role,trial.TAGS.index(kind),a,d,e))
    return refs, trial, rounds, rows, bytes(payload)


def call(here, exe, mode, payload):
    return json.loads(subprocess.check_output([exe, mode], input=payload, cwd=here, timeout=480))


def score(here, exe, work):
    refs, trial, rounds, rows, payload = inputs(work)
    output = call(here, exe, "score", payload)
    columns = output.pop("decisions")
    assert all(len(v)==len(rows) for v in columns)
    reports = []
    for t, old, new in [(1,0,1),(2,1,2),(4,2,1)]:
        r = rounds[t-1]
        span = slice(4096*(t-1),4096*t)
        assert r["freeze"]["t"] == t
        assert r["freeze"]["old"]["matrix"] == refs[old]["matrix"]
        assert r["freeze"]["trial"]["matrix"] == refs[new]["matrix"]
        a, b = refs[old]["mode"], refs[new]["mode"]
        cuts = [list(map(int, col[span])) for col in columns]
        full = trial.paired(a,b,rows[span],cuts[old],cuts[new])
        rules = trial.result(t,full["total"])
        assert rules == r["rules"]
        assert full == r["metrics"]
        idx = new if rules["promote"] else old
        assert r["active"]["matrix"] == refs[idx]["matrix"]
        reports.append(dict(t=t, old=old,new=new, promote=rules["promote"], stats=full["total"]))
    output.update(rows=len(rows), exact_native_triples=3*len(rows), releases=reports,
                  inputs=[dict(page=r["page"],matrix=r["matrix"],code=r["code"]) for r in refs])
    return output



JOURNAL_CASES=[
    (0,0,1,0,0), (1,0,-1,-1,0), (2,0,0,0,0), (3,1,3,0,1), (5,1,-999,-999,-268),
    (6,2,999,999,268), (4,3,1,0,0), (3,4,3,0,0), (0,1,0,0,1), (2,2,0,0,1),
    (5,0,999,999,0), (0,2,-1,0,65)
]


def commands(metrics):
    # Only a replay of the two accepted transitions and two explicitly logged rollbacks.
    old = (PARENT / "RESULTS.json").read_bytes()
    assert sha256(old).hexdigest() == PINS["RESULTS.json"]
    report = json.loads(old)
    records = report["history"]
    refs = metrics["inputs"]
    events = [(0, 0)]
    for event in metrics["releases"]:
        assert events[-1][1] == event["old"]
        if event["promote"]:
            events.append((1, event["new"]))
    for r in report["rewind"]:
        assert r["before"] == refs[events[-1][1]]["matrix"]
        target = [v["matrix"] for v in refs].index(r["restored"])
        events.append((2, target))
    prior = None
    out = bytearray()
    for n, ((op, i), (g, prev, actual, why)) in enumerate(zip(events, records, strict=True), 1):
        assert prev == prior and actual == refs[i]["matrix"] and n == g
        assert why.split()[0] == ["start", "adopt", "undo"][op]
        if op == 2:
            assert why == "undo " + prev
        out.extend(bytes([g, op]) + bytes.fromhex(refs[i]["page"]))
        prior = actual
    assert len(out) == 170
    return bytes(out)


def exercise(exe,work):
    with tempfile.TemporaryDirectory(dir=D) as here:
        stage=Path(here)
        metrics=score(stage,exe,work)
        assert [v["promote"] for v in metrics["releases"]]==[True,True,False]
        pages=inputs(work)[-1][:71680*3]
        data=pages+b"".join(struct.pack("<BBhhh",*v) for v in JOURNAL_CASES)+commands(metrics)
        with tempfile.TemporaryDirectory(dir=stage) as s:
            legacy=call(Path(s),exe,"raw",data)
        misses=sum(len(v["missed"]) for v in legacy["versions"])
        assert misses==6
        fresh=call(stage,exe,"create",data)
        cold=call(stage,exe,"cold",data)
        assert fresh["versions"]==cold.pop("versions")
        assert not cold["edits"] and cold["cell_model_calls"]==0
        for a,b in zip(fresh["neurons"],cold["neurons"],strict=True):
            assert a["binding"]==b["binding"] and a["anchor"]==b["recovered"]
        return dict(source=build_api().SOURCE,files=97,control=metrics,
                    live=fresh,cold=cold,cases=JOURNAL_CASES,baseline=dict(misses=misses,
                      agreement_rule=[v["review"]["agreement_rule"] for v in legacy["versions"]],
                      actions=[v["actions"] for v in legacy["versions"]],
                      failures=[v["missed"] for v in legacy["versions"]] ))


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit("python3 -IB replay.py WORK_ROOT")
    work = Path(sys.argv[1]).resolve()
    os.environ.update(TMPDIR=str(D), CARGO_NET_OFFLINE="true")
    with tempfile.TemporaryDirectory(dir=D) as here:
        here = Path(here)
        prepare(here, work)
        result = exercise(build_api().compile_local(here), work)
        print(json.dumps(result, sort_keys=True, indent=2))
