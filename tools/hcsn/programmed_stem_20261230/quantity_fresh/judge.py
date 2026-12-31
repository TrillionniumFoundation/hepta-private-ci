"""One-way release, pre-score prediction commitment, exact arithmetic and aggregate reports."""
from pathlib import Path
from fractions import Fraction
import argparse
import hashlib
import json
import os
import re

D = Path(__file__).resolve().parent
LOCK_BYTES = (D/"LOCK.json").read_bytes()
LOCK = json.loads(LOCK_BYTES)
N = LOCK["rows"]


def need(ok):
    if not ok:
        raise ValueError("quantity-fresh protocol mismatch")


def h(data):
    return hashlib.sha256(data).hexdigest()


def digest(s):
    need(type(s) is str and re.fullmatch("[0-9a-f]{64}",s))
    return s


def packed(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()


def put(path, raw):
    with path.open("xb") as f:
        os.fchmod(f.fileno(),0o400)
        need(f.write(raw) == len(raw))
        f.flush()
        os.fsync(f.fileno())
    need(path.read_bytes() == raw)


def verified(path, expected):
    need(not path.is_symlink() and path.is_file())
    raw = path.read_bytes()
    need(h(raw) == digest(expected))
    return raw


def number(token):
    if token is None:
        return None
    need(type(token) is str and 1 <= len(token) <= 512 and
         re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:[.][0-9]+|/[1-9][0-9]*)?",token))
    return Fraction(token)


def validate(raw):
    values = json.loads(raw.decode("utf8"))
    need(type(values) is list and len(values) == N)
    return [number(x) for x in values]


def declaration(model, primary, arms):
    need(type(arms) is list and all(type(x) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,71}", x) for x in arms))
    need(primary in arms and len(arms) == len(set(arms)))
    return dict(protocol=LOCK["protocol"], panel_lock=h(LOCK_BYTES), model=digest(model), primary=primary,
                arms=sorted(arms), source=LOCK["projection"]["questions.json"], rows=N)


def release(folder, path, model, primary, arms):
    doc = declaration(model, primary, arms)
    raw = verified(folder/"questions.json", doc["source"])
    items = json.loads(raw.decode("utf8"))
    need(type(items) is list and len(items)==N and all(type(x) is str for x in items))
    need(not path.exists() and not path.is_symlink() and path.parent.is_dir())
    # Keep the receipt with the assessor, not alongside the projection.
    put(folder/"released.json", packed(doc))
    put(path, raw)
    return doc


def submissions(folder, directory, expected=None):
    doc = json.loads((folder/"released.json").read_bytes())
    need(declaration(doc["model"], doc["primary"], doc["arms"]) == doc)
    outputs = {}
    results = {}
    for name in doc["arms"]:
        source = directory / (name + ".json")
        need(source.is_file() and not source.is_symlink())
        raw = source.read_bytes() if expected is None else verified(source, expected["runs"][name]["answer"])
        answers = validate(raw)
        outputs[name] = dict(answer=h(raw), issued=sum(x is not None for x in answers), count=len(answers))
        results[name] = answers
    doc["runs"] = outputs
    if expected is not None:
        need(doc == expected)
    return doc, results


def commit(folder, directory, manifest):
    doc, _ = submissions(folder, directory)
    put(manifest, packed(doc))
    return dict(sha256=h(packed(doc)), **doc)


def segment(pairs):
    n = len(pairs)
    right = sum(y==z for y,z in pairs if z is not None)
    wrong = sum(y!=z for y,z in pairs if z is not None)
    attempted = right + wrong
    net = right - 4*wrong
    return dict(n=n, right=right, wrong=wrong, abstentions=n-attempted, issued=attempted, net=net,
                coverage_ok=20*attempted>=3*n, enough=n>=30, positive=net>0,
                passed=n>=30 and 20*attempted>=3*n and net>0)


def score(folder, directory, manifest, registered):
    expected = json.loads(verified(manifest, registered))
    doc, outputs = submissions(folder, directory, expected)
    # Only this stage opens references, after all arms are locked and validated.
    labels = json.loads(verified(folder/"labels.json", LOCK["projection"]["labels.json"]))
    need(len(labels)==N)
    targets = [number(x["target"]) for x in labels]
    need(None not in targets)
    counts = {k:sum(x["lang"]==k for x in labels) for k in ("en","zh")}
    need(counts == LOCK["counts"] and sum(counts.values())==N)
    scored = {}
    for name, answers in outputs.items():
        pairs = list(zip(targets, answers, strict=True))
        by_language = {k:segment([p for p,r in zip(pairs,labels,strict=True) if r["lang"]==k]) for k in counts}
        total = segment(pairs)
        total.pop("passed")
        scored[name] = dict(languages=by_language, total=total,
                            both_passed=all(s["passed"] for s in by_language.values()))
    return dict(primary=doc["primary"], joint_pass=scored[doc["primary"]]["both_passed"],
                model=doc["model"], panel_lock=doc["panel_lock"], predictions=registered, scores=scored)


def smoke():
    need(number("2/4")==number("0.5") and number("-0.1")==Fraction(-1,10) and number(None) is None)
    for bad in [0, True, .1,"001","1/0","1/-2","1e3"," 1","-","5%","5 kg","−3",{}]:
        try:
            number(bad)
        except ValueError:
            continue
        raise AssertionError
    # The two gates are strict positivity and inclusive 15 percent.
    s = [(1,1)]*5 + [(1,2)] + [(1,None)]*34
    need(segment(s)["passed"])
    need(not segment(s + [(1,None)])["passed"])
    need(not segment([(1,1)]*4 + [(1,2)] + [(1,None)]*25)["passed"])
    need(not segment([(1,1)]*29)["passed"])
    need(validate(json.dumps([None]*N).encode())==[None]*N)
    return dict(protocol=LOCK["protocol"], n=N, self_test=True)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="op")
    r = sub.add_parser("release")
    r.add_argument("folder",type=Path)
    r.add_argument("path",type=Path)
    r.add_argument("model")
    r.add_argument("primary")
    r.add_argument("arms",nargs="+")
    for mode in ("commit","score"):
        f = sub.add_parser(mode)
        f.add_argument("folder",type=Path)
        f.add_argument("directory",type=Path)
        f.add_argument("manifest",type=Path)
        if mode=="score":
            f.add_argument("registered")
    v=sub.add_parser("validate")
    v.add_argument("path",type=Path)
    kw = vars(p.parse_args())
    op = kw.pop("op")
    if op is None:
        return smoke()
    if op=="validate":
        raw = kw["path"].read_bytes()
        arr = validate(raw)
        return dict(rows=len(arr),issued=sum(x is not None for x in arr),sha256=h(raw))
    return dict(release=release,commit=commit,score=score)[op](**kw)


if __name__=="__main__":
    print(packed(main()).decode(),end="")
