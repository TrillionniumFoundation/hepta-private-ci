"""Independent replay using checked-out Git files. Never execute the upstream logs."""
from collections import Counter
from pathlib import Path
from hashlib import sha1, sha256
import gzip
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
PUB = ROOT / "research/hcsn_main_delta7_20261229"
PREVIOUS = ROOT / "research/hcsn_content_audit_20261229/objects.jsonl"


def require(value, case):
    if not value:
        raise ValueError(case)


def digest(b):
    return sha256(b).hexdigest()


def git(b):
    return sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def pinned(root, pins):
    paths = set()
    for pin in pins:
        name = Path(pin["filename"])
        require(not name.is_absolute() and ".." not in name.parts and name not in paths, name)
        paths.add(name)
        require(git((root / name).read_bytes()) == pin["sha"], name)
    return len(paths)


def split(d):
    index = read(d / "TRACKED_FILES.parts.json")
    parts = []
    for i, item in enumerate(index["parts"]):
        require(item["path"] == f"TRACKED_FILES.jsonl.gz.part-{i:03}", "part index")
        b = (d / item["path"]).read_bytes()
        require(len(b) == item["bytes"] and digest(b) == item["sha256"], i)
        parts.append(b)
    b = b"".join(parts)
    require(len(b) == index["bytes"] and digest(b) == index["sha256"], "assembly")
    return [json.loads(line) for line in gzip.decompress(b).splitlines()]


def census(d, old, src):
    s = read(d / "SUMMARY.json")
    require(s["baseline"] == src["baseline"], "source")
    rows = split(d)
    require(len({x["path"] for x in rows}) == len(rows), "paths")
    selected = {x["path"]: x for x in rows if x.get("term_hits")}
    text = [x for x in rows if x["scan"] == "utf8_text"]
    totals = dict(tracked_entries=len(rows), text_files_scanned=len(text),
                  binary_or_large=len(rows) - len(text), blob_bytes=sum(x["bytes"] for x in rows),
                  text_bytes_scanned=sum(x["bytes"] for x in text))
    require(totals == s["totals"], totals)
    hits = Counter()
    for x in selected.values():
        hits.update(x["term_hits"])
    require(hits == s["term_occurrences"], "term frequencies")
    saved = [json.loads(x) for x in gzip.decompress((d/"RELEVANT_TEXT.jsonl.gz").read_bytes()).splitlines()]
    require(len(saved) == len(selected) == s["matching_text_files"], "relevant count")
    for row in saved:
        x = selected.pop(row["path"])
        require(row == {k:x[k] for k in ("path","term_hits","git_blob","bytes")}, row["path"])
    raw = gzip.decompress((d / "REMOTE_HEADS.tsv.gz").read_bytes())
    heads = [line.split(b"\t") for line in raw.splitlines()]
    require(len(heads) == len({h[1] for h in heads}) == s["remote_heads"] and
            digest(raw) == s["remote_heads_sha256"], "heads")
    pool = {r["oid"]: r for r in map(json.loads, PREVIOUS.read_bytes().splitlines())}
    matches = [x for x in text if x["term_hits"].get("hcsn")]
    missing = {x["path"] for x in matches if x["git_blob"] not in pool}
    require(missing == {x["filename"] for x in src["extra"]}, "extra files")
    for x in matches:
        b = (old / x["path"]).read_bytes()
        require((git(b), len(b), digest(b)) == (x["git_blob"], x["bytes"], x["sha256"]), x["path"])
        require(len(re.findall(r"\bHCSN\b",b.decode())) == x["term_hits"]["hcsn"], x["path"])
        if x["path"] not in missing:
            got = pool[x["git_blob"]]
            require((got["sha256"], got["bytes"]) == (x["sha256"], x["bytes"]), x["path"])
    return dict(**totals, terms=len(saved), heads=len(heads), hcsn_paths=len(matches),
                hcsn_blobs=len({x["git_blob"] for x in matches}), mentions=hits["hcsn"],
                extra=len(missing), extra_bytes=sum(x["bytes"] for x in matches if x["path"] in missing))


def parse(log, reported):
    tests = {}
    for status, n, total, name in re.findall(
            rb"^ +(PASS|FAIL) +\[[^]]+\] \( *(\d+)/(\d+)\) (.+)$",log,re.M):
        require(int(total) == reported["tests_run"], "run size")
        require(tests.setdefault(name, status) == status, "contradiction")
    results = Counter(tests.values())
    require(len(tests) == reported["tests_run"] and
            (results[b"PASS"],results[b"FAIL"]) == (reported["passed"],reported["failed"]), results)
    require(len([k for k,v in tests.items() if b"::historical_credit_tests::" in k and v==b"PASS"])
            == reported["new_historical_credit_tests_passed"], "credit")
    summary = [line for line in log.splitlines() if b"Summary [" in line]
    require(len(summary)==1 and summary[0].endswith(f'{reported["skipped"]} skipped'.encode()), "summary")
    return tests


def logs(d, main):
    before = read(d / "TESTED_SOURCE_BEFORE.json")
    runs = {}
    unchanged = 0
    prior = None
    for base in ["RUST_TEST_INITIAL", "RUST_TEST_PASSED", "RUST_FIX_FMT"]:
        rec = read(d / (base+".json"))
        for name, meta in rec["logs"].items():
            require(name in ("stdout","stderr") and meta["file"]==base+"."+name+".log.gz", name)
            packed = (d/meta["file"]).read_bytes()
            require(meta["complete"] and digest(packed)==meta["compressed_sha256"], "packed log")
            log = gzip.decompress(packed)
            require(len(log)==meta["published_bytes"] and digest(log)==meta["published_sha256"], "log")
            unchanged += int((meta["raw_bytes"],meta["raw_sha256"])==(len(log),digest(log)))
            if name=="stderr" and "summary" in rec:
                require(rec["source_payload_sha256"] == before["payload_sha256"], "payload")
                tests = parse(log, rec["summary"])
                if prior is not None:
                    require(prior.keys()==tests.keys(), "test names")
                prior = tests
                runs[base] = {k:v for k,v in rec["summary"].items() if isinstance(v,int)}
    after = rec["final_sources"]
    require(before["files"].keys() == after.keys(), "format scope")
    changed = []
    for name, x in after.items():
        b = (main/name).read_bytes()
        require((len(b),digest(b),git(b)) == (x["bytes"],x["sha256"],x["git_blob"]), name)
        require(before["files"][name]["sha256"]==x["tested_sha256"], "previous source")
        require((digest(b)==x["tested_sha256"]) == x["exact_tested_bytes"], "equivalence")
        if not x["exact_tested_bytes"]:
            changed.append(name)
    reg = read(d/"MODULE_REGISTRY_AFTER_BINDING.json")
    packed = (d/"module_registry_after_fuzz_binding.log.gz").read_bytes()
    raw = gzip.decompress(packed)
    require((len(raw),digest(packed))==(reg["output_bytes"],reg["log_sha256"]), "registry")
    require(digest((main/"docs/modules/CARGO_BINDINGS.json").read_bytes())==reg["cargo_bindings_sha256"], "bindings")
    drift = json.loads(raw)
    return dict(runs=runs, published_logs=6, raw_exact=unchanged, files=len(after), formatted=changed,
                after_format_rerun=not rec["no_tests_rerun_after_fix_fmt"], registry_exit=reg["exit_code"],
                bound=drift["boundCrateCount"], crates=drift["cargoHeptaCrateCount"],
                unclaimed=drift["unclaimedCargoCrates"])


def verify(main, old):
    src = read(PUB / "SOURCES.json")
    d = main / "research/cell_system_review_20261229"
    return dict(main=src["main"], baseline=src["baseline"], commits=len(src["commits"]),
                delta=pinned(main,src["changes"]), extra=pinned(old,src["extra"]),
                inventory=census(d/"inventory",old,src), validation=logs(d/"validation",main))


if __name__ == "__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
