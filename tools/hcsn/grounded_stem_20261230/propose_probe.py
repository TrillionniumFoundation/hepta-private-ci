"""Single-decision, offline diagnostic. A matching role alone earns no credit."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
MODEL = BASE if (BASE / "policy.py").is_file() else BASE / "tools/hcsn/grounded_stem_20261230"
FROZEN = {
    "policy.py": "99f80c8a9a795be4b1f74dd145803da5a20c3b8253fe139dc90cf7890bd8c24e",
    "lab.py": "b55003f45c69c3f7f58f573472efc73f80cff739fd1890ddfea6551be3a0ed25",
    "weights.json": "940c000cf14edb748aa68a6927c71186dced9a1787e9907fae10b3d9a3f18531",
    "hia_action.py": "89a39bb827b5b4c483d64ff25f4a1ef2849dc587cd33b543fb8e4a44dacffc0d",
    "vision.py": "e54742bf1dd098250d069e9d4c9fd14763ecc69584c8128f8ed9edf29ffe5013",
}
CASES = "37ffec956e3c030e41101a5ee60b71c86816203c376587ec2ba1210c844a3b14"


def cases():
    data = (BASE / "propose_cases.jsonl").read_bytes()
    if sha256(data).hexdigest() != CASES:
        raise ValueError("probe changed")
    samples = [json.loads(row) for row in data.splitlines()]
    if len(samples) != 100 or len({s["id"] for s in samples}) != 100:
        raise ValueError("incomplete probe")
    return samples


def observation(case):
    return {"q":case["q"], "p":list(case["p"]), "nodes":[
        dict(kind=k, text=s, xy=[x,y], value=v, active=a, checked=c)
        for k,s,x,y,v,a,c in case["nodes"]
    ]}


def result(case, proposal):
    want = case["want"]
    expected = None if want is None else [case["nodes"][want[0]][2:4], want[1]]
    actual = None if proposal is None else [list(proposal.point), proposal.text]
    if expected is None:
        outcome = "correct_reject" if actual is None else "false_action"
    elif actual is None:
        outcome = "missed_action"
    elif actual == expected:
        outcome = "correct_action"
    else:
        outcome = "wrong_action"
    return dict(expected=expected, actual=actual,
                proposed_role=proposal.role if proposal is not None else None,
                score=proposal.score if proposal is not None else None, outcome=outcome)


def run():
    samples = cases()
    for name, digest in FROZEN.items():
        if sha256((MODEL/name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"model source changed: {name}")
    sys.path.insert(0, str(MODEL))
    from policy import Policy, ThetaMemory
    kernel = ThetaMemory(backend="hia")
    entries = []
    for sample in samples:
        policy = Policy("full", kernel)
        entry = {k: sample[k] for k in ("id", "role", "kind")}
        try:
            action = policy.propose(observation(sample))
            entry.update(result(sample, action))
        except Exception as error:
            entry.update(outcome="exception", detail=type(error).__name__)
        entries.append(entry)
    return dict(cases_sha256=CASES, model=FROZEN, counts=Counter(r["outcome"] for r in entries),
                entries=entries)


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, separators=(",",":")))
