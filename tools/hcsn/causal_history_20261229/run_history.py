"""Offline test installer and captured result checker. Does not access an external service."""
import argparse
import json
from pathlib import Path
import os
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import history as ht
NATIVE = HERE.with_name("causal_native_20261229")
ht.read(NATIVE / "source.py", "a7a7e717ecd0963834661f9188c05949938970f69830c45d18ca6975a0a4a926")
ht.read(NATIVE / "run.py", "494144840a50227e8fdc4153f2646efc6f93b2f21107bd7060bacadb9f622b47")
sys.path.insert(0, str(NATIVE))
from run import build as clone, command, require
from source import REGULAR, HOST, TREE, COUNT, oid

FILES = dict(zip(("causal_history.rs", "history.hex"), (
    "ef7637f62d1c7d4b1bcf64338e699ba3ffedc0fae69fc693907a29c626450076",
    "d1267b04fe4351d7346ea8667d48e13d6481e177c320756c823cea784fe1e1c2"), strict=True))
SUMMARY = "VETO pairs=3686 targets=3174 blocked=4 local_retained=4 next_use=0 authority=DENY_ALL"


def inputs():
    raw = {k: ht.read(HERE/k, v) for k, v in FILES.items()}
    data, local = ht.assemble()
    require(raw["history.hex"] == (data.hex()+"\n").encode(), "archive")
    require(ht.sha(data).encode() in raw["causal_history.rs"], "Rust fixture digest")
    require(json.loads((HERE/"LOCAL.json").read_bytes()) == local, "Python results")
    return raw, local


def parse(text, local):
    tests = re.findall(r"^test ([a-z0-9_:]+) \.\.\. ", text, re.M)
    lines = re.findall(r"HISTORY [^\r\n]+", text)
    end = re.findall(r"^VETO [^\r\n]+", text, re.M)
    results = re.findall(r"^test result: [^\r\n]+", text, re.M)
    require(tests == ["history_veto"] and len(lines) == 4 and end == [SUMMARY], "case count")
    require(len(results) == 1 and results[0].startswith(
        "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;"), "summary")
    expected = [(panel, ht.WIDTH[sz], case["primary"])
                for panel, name in enumerate(("transfer", "risk"), 1)
                for sz, case in local[name]["models"].items()]
    errors = []
    for line, (panel, width, case) in zip(lines, expected, strict=True):
        m = re.fullmatch(r"HISTORY panel=(\d+) width=(\d+) brier=(\d+\.\d{12}),(\d+\.\d{12}) "
                         r"fn=(\d+),(\d+) fp=(\d+),(\d+) added=(\d+) NoUpdate", line)
        require(m, "result format")
        fields = m.groups()
        require(tuple(map(int, fields[0:2])) == (panel, width), "case order")
        require(list(map(int, fields[4:])) == case["missed"]+case["false_alarms"]+[case["added_misses"]],
                "event disagreement")
        require(case["rejected_by_misses_only"] and not case["eligible_by_brier_and_event_gate"],
                "retention expected")
        errors.extend(abs(float(x)-y) for x, y in zip(fields[2:4], case["brier"], strict=True))
    require(max(errors) <= 5.1e-13, "macro Brier")
    return dict(tests=tests, lines=lines, summary=end[0], result=results[0],
                max_abs_macro_error=max(errors))


def receipt(version, record):
    return dict(scope="offline Linux CPU, replay of historical forecast arrays", host_commit=HOST, tree=TREE,
                regular_files=COUNT, manifest_sha256=REGULAR, toolchain=version, authority="DENY_ALL",
                real_signatures=0, live_next_use=0, production_adoptions=0, files=FILES, record=record)


def audit():
    raw, local = inputs()
    path = HERE/"RESULTS.json"
    if path.exists():
        archive = json.loads(path.read_bytes())
        r = archive["record"]
        text = "test "+r["tests"][0]+" ... "+"\n".join(r["lines"]+[r["summary"], "ok", r["result"]])
        require(archive["toolchain"].startswith("rustc 1.96.0 "), "rustc")
        require(receipt(archive["toolchain"], parse(text, local)) == archive, "receipt")
    return dict(ran_rust=False, archived_result=path.exists(), data_bytes=local["data_bytes"],
                pairs=local["paired_scores"], unique_targets=local["unique_targets"], files=FILES)


def run(args):
    raw, local = inputs()
    out, binary = args.new_directory.resolve(), args.bin.resolve()
    env = dict(os.environ, PATH=str(binary)+os.pathsep+os.environ["PATH"],
               CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0", CARGO_PROFILE_TEST_DEBUG="0",
               CARGO_BUILD_JOBS="4", CARGO_TARGET_DIR=str(out/"target"), TMPDIR=str(out/"tmp"),
               GIT_CEILING_DIRECTORIES=str(out.parent))
    version = command([binary/"rustc", "-V"], HERE, env).strip()
    require(version.startswith("rustc 1.96.0 "), "toolchain")
    rs, _ = clone(args.checkout.resolve(), out, 0, env)
    (out/"tmp").mkdir(mode=0o700)
    package = rs/"hepta-learning-artifacts"
    require(oid(package/"Cargo.toml") == "24ef35d8a42adab0a9d4e8adaca4c2422468c8d7", "manifest")
    require(oid(package/"src/learning_iteration.rs") == "6c8d0a6970c1fc17a95b8392f41988db108339e4",
            "coordinator")
    (package/"tests").mkdir(exist_ok=True)
    for k, v in raw.items():
        with (package/"tests"/k).open("xb") as f:
            f.write(v)
    cmd = [binary/"cargo", "test", "--offline", "--locked", "-p", "codex-hepta-learning-artifacts",
           "--test", "causal_history", "history_veto", "--", "--exact", "--test-threads=1", "--nocapture"]
    return receipt(version, parse(command(cmd, rs, env), local))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("checkout", "new_directory", "bin"):
        p.add_argument(key, type=Path, nargs="?")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if not a.check and not (a.checkout and a.new_directory and a.bin):
        p.error("pass checkout, new_directory, bin or --check")
    print(json.dumps(audit() if a.check else run(a), indent=2))
