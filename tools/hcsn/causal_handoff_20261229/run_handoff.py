"""Offline build and replay on a new copy of the pinned host. No service calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
H = ROOT.parent
EXEC = H/"causal_execute_20261229"
NATIVE = H/"causal_native_20261229"
BASE = H/"causal_integration_20261229"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def identity(p, expected):
    raw = p.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == expected, p.name)
    return raw


for path, digest in (
    (NATIVE/"source.py", "a7a7e717ecd0963834661f9188c05949938970f69830c45d18ca6975a0a4a926"),
    (NATIVE/"run.py", "494144840a50227e8fdc4153f2646efc6f93b2f21107bd7060bacadb9f622b47"),
    (EXEC/"run_dense.py", "7acfc592630498748bcb6a045557067c2e2c4b9f29452500f871c439e40dcf48"),
    (H/"causal_reopen_20261229/LOCAL.json", "c3cc5e914225b4617356efe6a95f44431da022db29eb218417af5fdd82978f81"),
    (BASE/"register.patch", "cce5688bcb65481ed863901f9c18705b3dcf17362f0dde0a0f568ddf8454fe3f"),
    (BASE/"readouts.json", "297a88de9a61997330d10cc9908dfc3d721fc0df6757bf15cf2dc1aaffd96bc4"),
    (BASE/"causal_registered.rs", "43196b58894989dfd4c2e748ff362adf39034e8170965f5e993ea7368e41221b")
):
    identity(path, digest)

sys.path.insert(0, str(EXEC))
from run_dense import attach, build, command, sha
from source import HOST, TREE, COUNT, REGULAR

LOCAL = json.loads(identity(ROOT/"LOCAL.json",
    "13d8203dee50abed07cc9c0292298763e2bbf406098714e9ceb160ddf999a64f"))
WIDE = json.loads(identity(ROOT/"WIDE.json",
    "b9c7152e58eb9d508ec1afbf142fd4edaaa04edfd199c0a01f032429641f9afe"))

for file, digest in {**LOCAL["files"], **WIDE["files"]}.items():
    identity(ROOT/file, digest)

SMALL_PARENT = LOCAL["patched_parent_sha256"]
WIDE_PARENT = WIDE["parent_with_both_modules_sha256"]
MODELS = {
    "compact": ("handoff::compact_handoff", 192, 6),
    "0.1B": ("handoff::dense_handoff_01b", 1024, 24),
    "0.5B": ("wide::dense_handoff_05b", 2048, 30),
    "1B": ("wide::dense_handoff_1b", 2560, 38)
}
GROUPS = {"compact": ["compact"], "small": ["compact", "0.1B"], "wide": ["0.5B","1B"]}
PREFIX = "causal_registered::dense::"


def patch(out, env, wide):
    src = out/"codex-rs/hepta-neuron/src"
    if not wide:
        attach(src)
    key = "wide.patch" if wide else "attach.patch"
    fixture = ["causal_wide.rs"] if wide else ["compact.hex", "causal_handoff.rs"]
    for n in fixture:
        with (src/n).open("xb") as f:
            f.write((ROOT/n).read_bytes())
    for extra in (["--check"], []):
        command(["git","apply",*extra,str(ROOT/key)],out,env)
    digest = sha(src/"causal_execute.rs")
    check(digest == (WIDE_PARENT if wide else SMALL_PARENT), "bad attachment")
    return digest


def installation():
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        out = Path(tmp)
        src = out/"codex-rs/hepta-neuron/src"
        src.mkdir(parents=True)
        (src/"causal_registered.rs").write_bytes((BASE/"causal_registered.rs").read_bytes())
        env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(ROOT))
        parents = [patch(out, env, wide) for wide in (False, True)]
    record = json.loads((ROOT/"RESULTS.json").read_bytes())
    check((record["host_commit"],record["tree"],record["regular_files"],record["manifest_sha256"])
        == (HOST,TREE,COUNT,REGULAR), "recorded source mismatch")
    check(record["toolchain"].startswith("rustc 1.96.0 ") and
          (record["authority"],record["adopted_models"]) == ("DENY_ALL",0), "conditions")
    artifacts = ["causal_handoff.rs","compact.hex","causal_wide.rs","attach.patch",
                 "wide.patch","LOCAL.json","WIDE.json"]
    check(record["artifacts"] == {n:sha(ROOT/n) for n in artifacts}, "source artifacts")
    groups = record["records"]
    check(set(groups) in ({"small"},{"small","wide"}), "group coverage")
    observations = []
    for group, item in groups.items():
        validate(group, item["tests"], item["lines"], item["result"])
        observations.extend(GROUPS[group])
    return {"rust_executed":False, "patched_parents_sha256":parents,
            "archived_sizes":observations, "archived_commits":len(observations)*8}


def validate(group, tests, lines, summary):
    expected, logs = [], []
    for name in GROUPS[group]:
        path, d, layers = MODELS[name]
        expected.append(PREFIX+path)
        if group=="wide":
            row = WIDE["models"][name]
            logs.append(f'LOADED {name} bytes={row["file_bytes"]} tensors={8*layers+2} scratch=65536 invalid=7')
        n = d*layers
        logs.append(f"HANDOFF width={d} pairs={n} bytes={8*n+32} children=3 commits=8")
    n = len(expected)
    total = 353 if group == "wide" else 351
    check(tests == expected and lines == logs, "missing tests or handoff observations")
    prefix = f"test result: ok. {n} passed; 0 failed; 0 ignored; 0 measured; {total-n} filtered out;"
    check(summary.startswith(prefix), "unexpected Cargo result")
    return dict(tests=tests, lines=lines, result=summary)


def parse(group, output):
    tests = re.findall(r"^test (causal_registered::dense::[a-z0-9_:]+) \.\.\.", output, re.M)
    lines = re.findall(r"(?:LOADED|HANDOFF) [^\r\n]+", output)
    summaries = [x for x in output.splitlines() if x.startswith("test result:")]
    check(len(summaries)==1, "missing or duplicate summary")
    return validate(group, tests, lines, summaries[0])


def run(args):
    out, binary = args.new_directory.resolve(), args.bin.resolve()
    groups = ["small", "wide"] if args.group=="all" else [args.group]
    env = dict(os.environ, PATH=str(binary)+os.pathsep+os.environ["PATH"],
               CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0", CARGO_PROFILE_TEST_DEBUG="0",
               CARGO_BUILD_JOBS="4", CARGO_TARGET_DIR=str(out/"target"), TMPDIR=str(out/"tmp"),
               GIT_CEILING_DIRECTORIES=str(out.parent))
    if args.group!="compact":
        check(args.weights is not None, "pass --weights")
        folder = args.weights.resolve()
        for group in groups:
            for size in GROUPS[group]:
                if size=="compact":
                    continue
                _, d, l = MODELS[size]
                f = folder/(size+".f32")
                check(f.is_file() and f.stat().st_size == 4*(32*d+4*l*d*(d+1)+28*(d+1)), f.name)
        env["HCSN_TEST_ROOT"] = str(folder)
    version = command([binary/"rustc","-V"],ROOT,env).strip()
    check(version.startswith("rustc 1.96.0 "), "toolchain")
    rs,_ = build(args.checkout.resolve(), out, 1, env)
    (out/"tmp").mkdir(mode=0o700)
    patch(out, env, False)
    cargo = [binary/"cargo","test","--offline","--locked","--config",
             "profile.test.package.codex-hepta-neuron.opt-level=3","-p","codex-hepta-neuron","--lib"]
    records = {}
    for group in groups:
        if group=="wide":
            patch(out, env, True)
        name = {"small":"handoff::","compact":"handoff::compact_handoff","wide":"wide::"}[group]
        cmd = [*cargo, PREFIX+name,"--","--test-threads=1","--nocapture"]
        if group=="compact":
            cmd.append("--exact")
        records[group] = parse(group, command(cmd,rs,env))
    return dict(host_commit=HOST, tree=TREE, regular_files=COUNT, manifest_sha256=REGULAR,
                toolchain=version, records=records, authority="DENY_ALL", adopted_models=0)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for item in ("checkout", "new_directory", "bin"):
        p.add_argument(item, type=Path, nargs="?")
    p.add_argument("--weights", type=Path)
    p.add_argument("--group", choices=["all", *GROUPS], default="all")
    p.add_argument("--check", action="store_true", help="verify source identities, patch installation and receipt fields without Cargo")
    a = p.parse_args()
    if a.check:
        result = installation()
    else:
        if not (a.checkout and a.new_directory and a.bin):
            p.error("pass checkout, new_directory and bin, or --check")
        result = run(a)
    print(json.dumps(result, indent=2))
