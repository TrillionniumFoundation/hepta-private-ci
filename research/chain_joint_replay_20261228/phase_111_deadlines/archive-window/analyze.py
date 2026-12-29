"""Replay historical 100 ms traces, or check one subsequent instrumented log."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
R = ROOT / "records"
REF = ROOT.parent / "archive-local"
REL = "trillionnium/crates/trnm-data-availability/src/cell/"
SELECTOR = "cell::archive::tests::partial_physical_reservation_keeps_complete_pending_root_across_restart"
BUDGET = 100_000_000
LEGACY = """attempt intent_begin catalog_begin catalog_acquired catalog_body_ok
catalog_commit catalog_committed catalog_on_time intent_return intent_reread
physical_begin returned""".split()
ASSERTIONS = """foreign_released expected_busy pending_checked reopen_begin reopen_end
resume_begin resume_end ack_begin ack_end duty_retired all_retired""".split()
COUNTERS = """transaction_lookup outside_lookup lookup_hit lookup_miss scan_done
raw_readback physical_lock_begin physical_lock_acquired physical_tx_return""".split()


def need(condition, label):
    if not condition:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def blob(b):
    return hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest()


def fixed_json(name, expected):
    data = (R / name).read_bytes()
    need(sha(data) == expected, name)
    return json.loads(data)


def bind():
    src37 = fixed_json("sources37.json", "afebb5786a67b696403eaf66a155fb51052171ac4450b3fa4baa2c90877edd7a")
    src45 = fixed_json("source45.json", "fa9da29d6f8c7556ddbeb82b599eba4ba95e687fe73319bfd7b580f297db00fb")
    need(sha((R / "archive43.patch").read_bytes()) == src45["patch_sha256"], "old probe")
    refs = {
        "archive.rs": REF / "base" / REL / "archive.rs",
        "archive_tests.rs": REF / "base" / REL / "archive_tests.rs",
        "retention.rs": R / "retention.rs",
        "discovery/tests.rs": R / "discovery-tests.rs",
        "discovery/directory.rs": R / "directory.rs",
        "erasure/retained_plan/file.rs": R / "file.rs",
        "version_retention/tests/shard_plan_capacity.rs": R / "old-capacity.rs",
        "version_retention/tests.rs": R / "retention-tests.rs",
        "version_retention/owner.rs": R / "owner.rs",
    }
    out = {}
    for rel, p in refs.items():
        data = p.read_bytes()
        facts = dict(blob=blob(data), bytes=len(data), sha256=sha(data))
        for n in ("61", "62"):
            need(src37["inputs"][n][REL + rel] == facts, str(p))
        if rel in src45["objects"]:
            need(src45["objects"][rel]["before"] == facts["blob"], rel)
        out[rel] = facts["blob"]
    need(blob((R / "transport.rs").read_bytes()) == src45["objects"]["discovery/transport.rs"]["before"], "transport")
    now = (R / "capacity-tests.rs").read_bytes()
    need(blob(now) == "ac11b5bb23a7bebd2ce87806af049a6e1031e432", "capacity #91")
    need(now.splitlines(keepends=True)[:224] == (R / "old-capacity.rs").read_bytes().splitlines(keepends=True)[:224], "same fixture")
    return dict(previous=out, original=src45["parent"], diagnostic=src45["diagnostic"],
                capacity91=blob(now), matching_capacity_prefix_lines=224)


def analyze(raw, generation, arm=None):
    text = raw.decode()
    need(re.findall(r"^test (cell::\w+(?:::\w+)*) \.\.\.", text, re.M) == [SELECTOR], "original case")
    payloads = re.findall(r"ARCH" + str(generation) + r" (\{[^\n]*\})", text)
    need(len(payloads) == 1, "one trace")
    capture = json.loads(payloads[0])
    ev = capture["events"]
    need(capture["lost"] == 0 and 1 <= len(ev) <= 128, "loss")
    names, times = zip(*ev)
    need(all(isinstance(t, int) and t >= 0 for t in times) and sorted(times) == list(times), "clock")
    need(names.count("attempt") == names.count("returned") == 1, "real test boundaries")
    a, b = names.index("attempt"), names.index("returned")
    need(a < b, "order")
    labels = names[a:b+1]
    ts = times[a:b+1]
    passed = "test result: ok. 1 passed; 0 failed;" in text
    need(passed != capture["panicking"], "harness")
    if not passed:
        need("test result: FAILED. 0 passed; 1 failed;" in text, "failed harness")
    result = dict(pass_assertions=passed, pid=capture["pid"], total_ns=ts[-1] - ts[0],
                  reached=labels[-2], failure=None if passed else text.split("panicked at ", 1)[-1].split("note:", 1)[0].strip()[:360])
    if generation == 96:
        counts = {k: labels.count(k) for k in COUNTERS}
        result["first_counts"] = counts
        windows = []
        for j, tag in enumerate(labels):
            if tag in ("transaction_lookup", "outside_lookup"):
                if labels[j+1] not in ("lookup_hit", "lookup_miss"):
                    need(not passed, "lookup end")
                    continue
                windows.append([tag, labels[j+1], ts[j+1]-ts[j]])
        result["first_lookup_windows_ns"] = windows
        if passed:
            ref = [3, 2, 4, 1, 4, 1, 1, 0, 1] if arm == "A" else [1, 2, 3, 0, 4, 1, 1, 0, 1]
            need(counts == dict(zip(COUNTERS, ref)), "observed counter values")
    if not passed:
        result["first_path"] = list(zip(labels, [t-ts[0] for t in ts]))
        return result
    need([name for name in labels if name in LEGACY] == LEGACY, "original order")
    need([name for name in names[b+1:] if name in ASSERTIONS] == ASSERTIONS, "restored state assertions")
    need("physical_ok" not in labels, "initial contention")
    fresh = names[names.index("resume_begin"):names.index("resume_end")]
    need(fresh.count("physical_begin") == fresh.count("physical_ok") == 3, "all three resumed")
    timeline = dict(zip(labels, ts))
    first = {name: timeline[name] - timeline["attempt"] for name in LEGACY}
    need(first["returned"] < 600_000_000, "test limit")
    need(first["catalog_committed"] < BUDGET and first["physical_begin"] < BUDGET, "on-time catalog")
    disjoint = {left + "_to_" + right: first[right] - first[left] for left, right in zip(LEGACY, LEGACY[1:])}
    need(sum(disjoint.values()) == result["total_ns"], "first interval partition")
    result.update(first_elapsed_ns=first, disjoint_ns=disjoint,
                  budget_left_at_physical_ns=BUDGET-first["physical_begin"],
                  budget_left_at_return_ns=BUDGET-first["returned"],
                  separate_reopen_ns=times[names.index("reopen_end")]-times[names.index("reopen_begin")],
                  separate_resume_ns=times[names.index("resume_end")]-times[names.index("resume_begin")])
    if generation == 96:
        need(timeline["physical_lock_begin"] <= timeline["physical_tx_return"] <= timeline["returned"], "physical order")
        result["physical_begin_to_transaction_return_ns"] = timeline["physical_tx_return"] - timeline["physical_lock_begin"]
        result["first_locator_windows_ns"] = {i: timeline[i]-ts[0] for i in
            ("preflight_begin", "write_begin", "raw_readback", "physical_lock_begin", "physical_tx_return")}
    return result


def history():
    subprocess.run([sys.executable, "-IBO", ROOT / "build_probe.py", "--check"], check=True, stdout=subprocess.PIPE)
    subprocess.run([sys.executable, "-IBO", REF / "verify96.py", "--check"], check=True, stdout=subprocess.PIPE)
    files = fixed_json("index.json", "78336f07634b19f5788fdb3dc3c88c83adab3ffffbce682c18b9d83ca1b99e4c")
    filtered = [r for r in files if r[0].startswith("archive")]
    need(len(filtered) == 8 and {x[0] for x in filtered} == {f"archive{i}-{v}" for i in range(4) for v in ("base", "trace")}, "roster")
    captures = {}
    for name, status, count, digest, _ in filtered:
        raw = (R / (name + ".log")).read_bytes()
        need(len(raw) == count and sha(raw) == digest and status == 0, "binding " + name)
        need(SELECTOR in raw.decode() and "test result: ok. 1 passed; 0 failed;" in raw.decode(), name)
        if name.endswith("trace"):
            captures[name] = analyze(raw, 43)
        else:
            need(b"ARCH43 " not in raw, "base")
    need(len(captures) == 4, "meter")
    return dict(sources=bind(), archived44=captures, base_pass=4, trace_pass=4, first_budget_ns=BUDGET,
                later_than_budget=sum(r["budget_left_at_return_ns"] < 0 for r in captures.values()),
                paired35b_archive_failures_with_segments=0, archived44_candidate_captures=0)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--probe" and sys.argv[2] in ("A", "B"):
        print(json.dumps(analyze(Path(sys.argv[3]).read_bytes(), 96, sys.argv[2]), indent=2, sort_keys=True))
    elif sys.argv[1:] in ([], ["--check"]):
        text = json.dumps(history(), indent=2, sort_keys=True) + "\n"
        if sys.argv[1:]:
            need((ROOT / "verified.json").read_text() == text, "history report")
            print("Verified 4+4 historical archive calls, prior source bindings and two reproducible temporary patches.")
        else:
            print(text, end="")
    else:
        raise SystemExit("analyze.py [--check | --probe A|B LOG]")
