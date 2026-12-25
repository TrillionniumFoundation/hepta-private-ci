"""Build the native objects, rerun the studies, and compare frozen non-timing outputs."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
COMPILER = "62649f3b05e84ef1309837de52958ca6df8fb923"


def read(name):
    return json.loads((HERE/name).read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def same(a, b, label):
    if a != b:
        raise ValueError(f"mismatch in {label}")


def python(cwd, script, *args):
    return subprocess.check_output([sys.executable, "-B", HERE/script, *args],
                                   text=True, cwd=cwd).strip()


def build(compiler, work, source, name, library_pin):
    obj, lib = work/(name+".o"), work/(name+".so")
    info = json.loads(subprocess.check_output(
        [sys.executable, "-B", "-m", "hepta", "build", "--backend", "native",
         "--kind", "object", HERE/source, "-o", obj], cwd=compiler))
    same(info["claims"]["direct_machine_code"], True, name)
    same(info["claims"]["fallback_used"], False, name)
    same(info["object_sha256"], digest(obj), name)
    subprocess.run(["ld", "-shared", "-z", "noexecstack", "-o", lib, obj], check=True)
    same(digest(lib), library_pin, name+" binary")
    print(name, "machine text", info["machine_text_sha256"], flush=True)
    return lib


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("compiler", type=Path)
    parser.add_argument("csv", type=Path)
    parser.add_argument("fresh", type=Path)
    parser.add_argument("--population", type=Path)
    args = parser.parse_args()
    compiler, csv, work = args.compiler.resolve(), args.csv.resolve(), args.fresh.resolve()
    same(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=compiler,
                                 text=True).strip(), COMPILER, "compiler")
    work.mkdir(mode=0o700)
    first, second, live = work/"first", work/"second", work/"live"
    first.mkdir()
    second.mkdir()
    pins, meter = read("locks.json"), read("meter.json")
    credit = build(compiler, work, "local_credit.hepta", "credit", pins["first"]["library_sha256"])
    gate = build(compiler, work, "read_gate.hepta", "read", meter["library"])
    circuit = read("circuit.json")
    build(compiler, work, "roles.hepta", "roles", circuit["libraries"]["roles"])
    trace = read("trace.json")
    temporal = build(compiler, work, "temporal_q24.hepta", "temporal", trace["library"])
    same(json.loads(python(work, "check_trace.py", temporal)), trace, "temporal kernel")
    counts, masks = first/"counts.npy", first/"masks.json"
    python(first, "panels.py", "--cpu")
    same(digest(counts), pins["first"]["counts_sha256"], "CPU and Colab")
    pin = python(first, "evaluate.py", counts, credit, masks)
    same(pin, pins["first"]["actions_sha256"], "first actions")
    report = json.loads(python(first, "consume.py", counts, credit, masks, pin))
    for panel in report["by_panel"].values():
        for arm, values in panel["arms"].items():
            panel["arms"][arm] = dict(zip(report["fields"][:len(values)], values, strict=True))
    same(report, read("scores.json"), "all first panels")
    print("first panels match", flush=True)
    second_pin = python(work, "labels.py", "freeze", csv, credit, second)
    same(second_pin, pins["labels"]["actions_sha256"], "follow-up actions")
    same(digest(second/"counts.npy"), pins["labels"]["counts_sha256"], "follow-up counts")
    same(json.loads(python(work, "labels.py", "report", second, second_pin)),
         read("label_scores.json"), "all follow-up panels")
    subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", "test_credit",
                    "test_labels", "test_paid", "test_swap", "test_roles"], cwd=HERE, check=True,
                   env={**os.environ, "COUNTS": str(counts), "CREDIT_LIBRARY": str(credit),
                        "LEDGER": str(masks), "READ_LIBRARY": str(gate),
                        "ROLE_LIBRARIES": str(work)})
    swap_path = work/"transfer.lock"
    locked = json.loads(python(work, "swap.py", "freeze", csv, temporal, swap_path))
    same(locked, read("swap_lock.json"), "temporal updater selection")
    swapped = json.loads(python(work, "swap.py", "report", csv, temporal, swap_path, locked["pin"]))
    same(swapped, read("swap_scores.json"), "all crossed temporal forecasts")
    same(json.loads(python(work, "capacity.py", csv)), read("capacity.json"), "family limits")
    print("temporal transfers, oracle switch counts and mixture bounds match", flush=True)
    ledger = second/"actions.json"
    measured = json.loads(python(work, "paid.py", "run", csv, ledger, gate, live))
    for entry in measured["arms"].values():
        entry.pop("panels")  # paid.score already checks each panel
    for result in (measured, meter):
        result.pop("timing")
    same(measured, meter, "meter, requests, deliveries and predictions")
    role_run = json.loads(python(work, "circuit.py", "run", csv, work, live, ledger, work/"roles"))
    same(role_run, circuit, "seven-role HIA decisions, reads and predictions")
    print("native role circuit matches", flush=True)
    staged = work/"native-input"
    projected = json.loads(python(work, "bridge.py", "project", csv, work, live/"visible.npz", staged))
    same(projected, read("bridge_lock.json"), "native A/B counts and queries")
    proj = work/"projection.json"
    python(work, "population.py", "export", second, proj)
    same(proj.read_bytes(), (staged/"projection.json").read_bytes(), "native vs reference inputs")
    proj = staged/"projection.json"
    expected = read("handoff.json")
    same(digest(proj), expected["population"]["input_sha256"], "native input")
    print("second panels, actual reads and population inputs match", flush=True)
    if args.population is None:
        print("population execution skipped (no --population)")
        return
    out = work/"population"
    python(work, "population.py", "run", args.population.resolve(), proj, out, digest(proj))
    actual = json.loads((out/"summary.json").read_bytes())
    print("population executable", actual["executable_sha256"])
    for result in (actual, expected["population"]):
        for k in ("executable_sha256", "seconds"):
            result.pop(k)
    same(actual, expected["population"], "population")
    used = json.loads(python(work, "native_link.py", live, ledger, gate, out/"results.json",
                             actual["results_sha256"], work/"reopened"))
    for result in (used, expected["consumption"]):
        result.pop("seconds")
    same(used, expected["consumption"], "native readback")
    order, delivered, pred = work/"order", work/"delivery", work/"prediction"
    fresh = json.loads(python(work, "bridge.py", "serve", work, staged/"queries", out/"results.json", order))
    same(fresh["calls"], {"read_gate": 27520}, "C read calls")
    python(work, "paid.py", "provide", live/"features.bin", order, delivered)
    python(work, "paid.py", "predict", live/"visible.npz", order, delivered, pred)
    python(work, "paid.py", "score", live/"answers.npz", pred, "label")
    for src, key in ((order, "order"), (delivered, "delivered"), (pred, "prediction")):
        same(digest(src), circuit["matched"][key], "HIA to population to HIA "+key)
    print("all population transitions and HIA consumption match")


if __name__ == "__main__":
    main()
