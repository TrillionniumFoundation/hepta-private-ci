"""CPU replay of the independent ten-source continuation, optionally with CUDA output."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys


from eligibility import HERE, examine, freeze, report
from eligibility_sources import generate
from replay import build, COMPILER, digest, read, same
from rounding import run
from time_family import run as family


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("compiler", type=Path)
    parser.add_argument("csv", type=Path)
    parser.add_argument("fresh", type=Path)
    parser.add_argument("--cuda-output", type=Path)
    parser.add_argument("--run-cuda", action="store_true")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    folder = args.csv.resolve()
    work = args.fresh.resolve()
    same(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=compiler,
                                 text=True).strip(), COMPILER, "compiler")
    if args.cuda_output and args.run_cuda:
        parser.error("choose one CUDA option")
    work.mkdir(mode=0o700)
    old = build(compiler, work, "temporal_q24.hepta", "temporal", read("trace.json")["library"])
    fused = build(compiler, work, "eligibility_q24.hepta", "eligibility",
                  read("rounding.json")["eligibility_sha256"])
    subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", "test_eligibility"],
                   cwd=HERE, check=True,
                   env={**os.environ, "TEMPORAL_LIBRARY": str(old),
                        "ELIGIBILITY_LIBRARY": str(fused), "RDATA_DIR": str(folder)})
    program = work/"training.py"
    generate(folder, program)
    same(digest(program), read("eligibility_sources.json")["cuda_source_sha256"], "A-only source")
    gpu = args.cuda_output
    if args.run_cuda:
        subprocess.run([sys.executable, "-B", program], check=True, cwd=work)
        gpu = work/"derivatives.npy"
    if args.cuda_output:
        same(digest(gpu), read("eligibility_device.json")["sha256"], "archived CUDA output")
    if gpu:
        print("CUDA matrix SHA256", digest(gpu))
    checks = examine(folder, old, gpu)
    expected = read("eligibility_checks.json")
    for item in expected["sources"].values():
        item.pop("autograd_error")
    for item in checks["sources"].values():
        item.pop("autograd_error", None)
    same(checks, expected, "continuous and two-stage checks")
    one = run(folder, old, fused)
    same(one, read("rounding.json"), "repaired and original limits")
    locked = work/"choices.json"
    freeze(folder, old, locked)
    pin = sha256((HERE/"initial_eligibility.json").read_bytes()).hexdigest()
    same(digest(locked), pin, "A/B policies")
    for name, entry in one["sources"].items():
        same(entry["fused_action"], entry["original_action"], name+" fused choice")
    scores = report(folder, old, locked, pin)
    same(scores, read("eligibility_scores.json"), "C outputs")
    same(family(folder, old), read("time_family.json"), "time family and moment rule")
    print("All ten sources match. Independent CUDA check", "complete" if gpu else "skipped")


if __name__ == "__main__":
    main()
