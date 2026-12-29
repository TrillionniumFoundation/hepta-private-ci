"""Offline-only integration runner. --check verifies the local archive without running Cargo."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
NATIVE = HERE.with_name("causal_native_20261229")
HANDOFF = HERE.with_name("causal_handoff_20261229")
TEST = "independent_cell_consumer"
FILES = {
    "causal_consumer.rs": "79793411175ddffa5562f16be4b634ff92a2d7d909a71091d1ee4873d12dd510",
    "compact.hex": "d2799236f815ca459f181121794790c70b46381b893c58cd0923946f4127ea87",
}
SCALE = 4 * 2**48


def pinned(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(path.name)
    return raw


pinned(NATIVE / "source.py", "a7a7e717ecd0963834661f9188c05949938970f69830c45d18ca6975a0a4a926")
pinned(NATIVE / "run.py", "494144840a50227e8fdc4153f2646efc6f93b2f21107bd7060bacadb9f622b47")
pinned(HERE / "build.py", "130c0330154945a1d7fea179c7756939df16f02eb21cf55a75b438a0409990a9")
import build
sys.path.insert(0, str(NATIVE))
from run import build as clone, command, require
from source import REGULAR, HOST, TREE, COUNT, oid


def read_inputs():
    raw = {name: pinned((HANDOFF if name == "compact.hex" else HERE) / name, digest)
           for name, digest in FILES.items()}
    require(build.code() == raw["causal_consumer.rs"], "test source is out of sync")
    fixture = bytes.fromhex(raw["compact.hex"].decode())
    require(hashlib.sha256(fixture).hexdigest() ==
            "e59b2a8753c90408796dc9a08478500a1e951cba02b7658236b9cef86931992d", "compact")
    src = json.loads(pinned(HERE / "SOURCES.json",
        "6093a635948cfb2c22cc9a17490b4379e54f906bbb51b246763485736bde6854"))
    require((src["baseline"], src["base_tree"], len(src["files"])) == (HOST, TREE, 29), "source")
    require([crate for crate, (x, y) in src["subtrees"].items() if x != y]
            == ["hepta-bellman-operator"], "source comparison")
    reference = json.loads(pinned(HERE / "LOCAL.json",
        "8f2684a25241307a9574935f036bf49b4776bf8b795df58b7abfb38e11b4cb7f"))
    require(hashlib.sha256(fixture[769*4:]).hexdigest() == reference["heads"][0], "original head")
    require(reference["heads"][1].encode() in raw["causal_consumer.rs"], "proposal head")
    require(reference["samples_each"] == 4 and reference["threshold"] == .01, "decision rule")
    for row in reference["probes"]:
        a, b = row["q48_sum"]
        require(row["losses"] == [a / SCALE, b / SCALE], "Python sums")
        require((a > b + SCALE // 100) == (row["result"] == "reset"), "Python decision")
    return raw, src, reference


def parse(output, reference):
    tests = re.findall(r"^test ([a-z0-9_:]+) \.\.\. ", output, re.M)
    lines = re.findall(r"CONSUMER [^\r\n]+", output)
    summaries = [s for s in output.splitlines() if s.startswith("test result:")]
    require(tests == [TEST] and len(lines) == 1 and len(summaries) == 1, "missing or extra tests")
    require(summaries[0].startswith(
        "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;"), "summary")
    match = re.fullmatch(r"CONSUMER reset (\d+) (\d+) 7 3 \| retain (\d+) (\d+) 6 1 "
                         r"\| preserve_rejected=2 rollback_generation=3 authority=DENY_ALL", lines[0])
    require(match, "Rust results")
    sums = list(map(int, match.groups()))
    probes = []
    for i, expected in enumerate(reference["probes"]):
        a, b = sums[2*i:2*i+2]
        require(0 <= min(a, b) <= max(a, b) <= SCALE, "Brier range")
        losses = [a / SCALE, b / SCALE]
        require((a > b + SCALE // 100) == (i == 0), "adoption threshold")
        error = max(abs(x-y) for x, y in zip(losses, expected["losses"], strict=True))
        require(error <= .0002, "Python comparison")
        probes.append(dict(profile=expected["profile"], q48_sum=[a, b], losses=losses,
                           maximum_delta_from_python=error, result=expected["result"],
                           iteration_receipts=[7, 6][i], parameter_records=[3, 1][i]))
    return dict(tests=tests, lines=lines, result=summaries[0], probes=probes)


def receipt(version, record):
    return dict(scope="offline Linux CPU, compact only, synthetic validation, local process separation",
                host_commit=HOST, tree=TREE, regular_files=COUNT, manifest_sha256=REGULAR,
                toolchain=version, authority="DENY_ALL", external_signatures=0, production_adoptions=0,
                files=FILES, record=record)


def audit():
    _, src, reference = read_inputs()
    archive = HERE / "RESULTS.json"
    if archive.exists():
        saved = json.loads(archive.read_bytes())
        require(saved["toolchain"].startswith("rustc 1.96.0 "), "rustc")
        rec = saved["record"]
        text = "test " + rec["tests"][0] + " ... " + rec["lines"][0] + "\nok\n" + rec["result"]
        require(saved == receipt(saved["toolchain"], parse(text, reference)), "archive")
    return dict(ran_rust=False, archived_result=archive.exists(), source_files=len(src["files"]),
                host_commit=HOST, files=FILES)


def run(args):
    raw, src, reference = read_inputs()
    out, binary = args.new_directory.resolve(), args.bin.resolve()
    env = dict(os.environ, PATH=str(binary)+os.pathsep+os.environ["PATH"],
               CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0", CARGO_PROFILE_TEST_DEBUG="0",
               CARGO_BUILD_JOBS="4", CARGO_TARGET_DIR=str(out/"target"), TMPDIR=str(out/"tmp"),
               GIT_CEILING_DIRECTORIES=str(out.parent))
    require("HCSN_CONSUMER_ROLE" not in env, "reserved child mode")
    version = command([binary / "rustc", "-V"], HERE, env).strip()
    require(version.startswith("rustc 1.96.0 "), "rustc")
    rs, _ = clone(args.checkout.resolve(), out, 0, env)
    (out/"tmp").mkdir(mode=0o700)
    for path, wanted in src["files"].items():
        require(oid(rs / path) == wanted, path)
    for name, data in raw.items():
        with (rs / "hepta-intelligence" / "tests" / name).open("xb") as f:
            f.write(data)
    cmd = [binary/"cargo", "test", "--offline", "--locked", "--config",
           "profile.test.package.codex-hepta-intelligence.opt-level=3", "-p",
           "codex-hepta-intelligence", "--test", "causal_consumer", TEST, "--", "--exact",
           "--test-threads=1", "--nocapture"]
    return receipt(version, parse(command(cmd, rs, env), reference))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("checkout", "new_directory", "bin"):
        p.add_argument(key, type=Path, nargs="?")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if not a.check and not (a.checkout and a.new_directory and a.bin):
        p.error("pass checkout, new_directory, bin or --check")
    print(json.dumps(audit() if a.check else run(a), indent=2))
