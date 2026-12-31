"""Post-lock replay. No solver import. Independent integer-ratio scoring beside challenge.py."""
from pathlib import Path
import hashlib
import json
import re
import runpy
from collections import Counter

BASE = Path(__file__).resolve().parent
LOCK = "2d4733571a52e57a66641aa67f890e09417d866f379a5b47447eb944ed39f82c"
PRED = "570a49f249754c7bf9c7a6da4acdbdfcc1e6f7f940d1b6bf30f4f54cfb4a4adc"
ARMS = ["05_no_relations", "05_no_scale", "05_previous", "05_primary", "10_primary"]


def need(x):
    if not x:
        raise ValueError("locked quantity replay inconsistent")


def verified(name, digest):
    raw = (BASE / name).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == digest)
    return raw


def parse(x):
    if x is None:
        return None
    need(type(x) is str and 0 < len(x) <= 512)
    need(re.fullmatch(r"-?(0|[1-9][0-9]*)([.][0-9]+|/[1-9][0-9]*)?", x))
    if "/" in x:
        a, b = x.split("/")
        return int(a), int(b)
    if "." in x:
        a, b = x.split(".")
        return int(a + b), 10**len(b)
    return int(x), 1


def same(a, b):
    if a is None or b is None:
        return a is b
    return a[0]*b[1] == a[1]*b[0]


def manual():
    out = {}
    for line in (BASE / "manual.txt").read_text(encoding="utf8").splitlines():
        code, *values = line.split()
        for p, value in enumerate(values):
            idx = code if len(code) == 4 else code + str(p//4+1) + str(p%4+1)
            need(idx not in out)
            out[idx] = parse(value)
    need(len(out) == 144)
    return out


def rows(spec):
    sources = json.loads(verified("source.json", spec["source_sha256"]))
    for name, key in sources.items():
        verified(name, key)
    # Compare the two arithmetic traces and the manually keyed reference.
    need(runpy.run_path(str(BASE / "generate.py"))["build"](False)["labels.json"] == spec["reference_sha256"])
    bank = manual()
    text_to_code = {}
    for line in (BASE / "authored.txt").read_text(encoding="utf8").splitlines():
        idx, _, text = line.split("|")
        need(text not in text_to_code and idx not in text_to_code.values())
        text_to_code[text] = idx
    texts = json.loads(verified("questions.json", spec["questions_sha256"]))
    labels = json.loads(verified("labels.json", spec["reference_sha256"]))
    result = []
    for text, label in zip(texts, labels, strict=True):
        name = text_to_code.pop(text)
        need(name[:3] == label["lang"] + label["domain"] + label["kind"])
        gold = bank.pop(name) if name[2] in "12345" else None
        need(same(gold, parse(label["target"])))
        result.append((name, gold))
    need(not text_to_code and not bank and len(result) == spec["rows"])
    return result


def outcome(ref, guess):
    if guess is None:
        return "skip" if ref is not None else "declined"
    if ref is None:
        return "unsupported"
    return "right" if same(ref, guess) else "wrong"


def summarise(status):
    c = Counter(status)
    n = len(status)
    r, w, u = c["right"], c["wrong"], c["unsupported"]
    known = r + w + c["skip"]
    coverage = known > 0 and (r + w) >= (3 * known + 19) // 20
    v = r - 4*(w+u)
    return dict(n=n, solvable=known, answered_solvable=r+w, right=r, wrong=w+u,
                abstentions=c["skip"]+c["declined"], rejected_correctly=c["declined"],
                false_answers=u, net=v, positive=v>0, coverage_ok=coverage,
                passed=coverage and not u and v>0)


def review():
    for line in verified("SHA256SUMS", LOCK).decode().splitlines():
        digest, name = line.split()
        verified(name, digest)
    spec = json.loads((BASE / "LOCK.json").read_bytes())
    registered = json.loads(verified("PREDICTIONS.json", PRED))
    need(registered["source"] == spec["questions_sha256"])
    need(sorted(registered["runs"]) == ARMS)
    frozen = runpy.run_path(str(BASE / "challenge.py"))
    submitted = {}
    for name, record in registered["runs"].items():
        b = verified(name + ".json", record["answer"])
        values = [parse(x) for x in json.loads(b)]
        need(len(values) == record["count"] == spec["rows"])
        need(sum(x is not None for x in values) == record["issued"])
        submitted[name] = values
    data = rows(spec)
    official, detail, all_states = {}, {}, {}
    for name in ARMS:
        gold = registered["runs"][name]["answer"]
        report = frozen["score"](BASE, BASE / (name + ".json"), gold)
        official[name] = report
        state = [outcome(ref, ans) for (_,ref),ans in zip(data, submitted[name], strict=True)]
        all_states[name] = state
        need(summarise(state) == report["total"])
        detail[name] = {}
        for group, pos, keys in [("language", 0, "ez"), ("domain", 1, "abc"), ("depth", 2, "12345UCO")]:
            part = {}
            for key in keys:
                s = [item for item,(idx,_) in zip(state,data) if idx[pos] == key]
                counts = summarise(s)
                if group == "language":
                    need(counts == report[group][{"e":"en", "z":"zh"}[key]])
                else:
                    part[key] = {k:counts[k] for k in ("n","right","wrong","net","abstentions")}
            if part:
                detail[name][group] = part
        need(all(x["passed"] for x in report["language"].values()) == report["pass_joint"])
    paired = {}
    for name in ARMS:
        a, b = all_states[name], all_states["05_primary"]
        counts = Counter(x + "_to_" + y for x,y in zip(a, b))
        paired[name] = dict(transitions=dict(counts),
                            unequal_numeric_predictions=sum(not same(x,y) for x,y in zip(
                                submitted[name], submitted["05_primary"])),
                            delta_net=official["05_primary"]["total"]["net"] - official[name]["total"]["net"])
    need(registered["equal_outputs"] == (submitted["05_primary"] == submitted["10_primary"]))
    return dict(challenge_sha=LOCK, submission_sha=PRED, fixed_scores=official,
                independent_manual_crosscheck=True, descriptive_only=detail, to_05_primary=paired,
                now_development=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    print(json.dumps(review(), sort_keys=True, indent=2))
