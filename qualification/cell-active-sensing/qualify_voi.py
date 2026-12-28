"""Compile information-value arithmetic and retain exact decision calculations."""

import argparse
from fractions import Fraction as F
import gzip
import itertools
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
import time

from native_voi import COMPILER_COMMIT, NativeValue, Q, REJECT, digest, enumerate_value, reference


HERE = Path(__file__).resolve().parent
SEED = 2026121506
FILES = ("voi_q24.hepta", "native_voi.py", "qualify_voi.py", "DERIVATION.md")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                  env=dict(os.environ, GIT_NO_LAZY_FETCH="1"), timeout=30)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def check_numeric(kernel, records):
    grid = [i*Q//8 for i in range(9)]
    cases = [("grid", values) for values in itertools.product(grid, grid, [0, Q//8, Q//4, 3*Q//8, Q//2],
                                                             [0, Q//16, Q//4, Q//2, Q])]
    rng = random.Random(SEED)
    cases += [("random", (rng.randint(0, Q), rng.randint(0, Q), rng.randint(0, Q//2), rng.randint(0, Q)))
              for _ in range(512)]
    cases += [("ties", (Q//2+i, Q//2, Q//4, 0)) for i in (1, 3, 5, -1, -3, -5)]
    for index in range(4):
        upper = Q//2 if index == 2 else Q
        for invalid in (-(2**63), -1, upper+1, 2**63-1):
            values = [Q//2, Q//2, Q//8, Q//16]
            values[index] = invalid
            cases.append(("refusal", tuple(values)))
    counts = dict(valid=0, refused=0, exact_bayes_enumerations=0)
    max_error = F(0)
    for label, values in cases:
        expected = reference(*values)
        outputs = [kernel.invoke(values), kernel.invoke(values)]
        require(outputs == [expected, expected], "native disagreement: " + repr(values))
        row = dict(label=label, values=values, expected=expected, native=outputs)
        if expected == REJECT:
            counts["refused"] += 1
        else:
            q, p, e, c = [F(v, Q) for v in values]
            direct = enumerate_value(q, p, e, c)
            formula = abs(2*q-1)*max(0, 1-e-max(p, 1-p))-c
            require(direct == formula, "closed-form and sensor enumeration differ")
            error = abs(F(expected, Q)-direct)
            require(error <= F(1, 2*Q), "represented arithmetic bound violated")
            require(-Q <= expected <= Q//2, "valid range violated")
            row.update(exact_net=[str(direct.numerator), str(direct.denominator)],
                       rounding_error=[str(error.numerator), str(error.denominator)])
            max_error = max(max_error, error)
            counts["valid"] += 1
            counts["exact_bayes_enumerations"] += 1
        records.append(row)
    counts["maximum_represented_error"] = float(max_error)
    return counts


def check_quantization(kernel, records):
    rng = random.Random(SEED + 1)
    max_error, mismatches = F(0), 0
    cases = []
    for _ in range(1024):
        denominator = rng.randint(1000, 10**9)
        original = [F(rng.randint(0, denominator), denominator) for _ in range(4)]
        original[2] /= 2
        cases.append(original)
    # Exercise the decision boundary explicitly; random draws rarely land here.
    for offset in (-3, -1, 0, 1, 3):
        for goal in (F(0), F(1)):
            cases.append([goal, F(1, 2), F(0), F(1, 2)+F(offset, 4*Q)])
    for index, original in enumerate(cases):
        represented = [round(v*Q) for v in original]
        expected = enumerate_value(*original)
        actual = kernel.invoke(represented)
        require(actual != REJECT, "rounded domain unexpectedly refused")
        error = abs(F(actual, Q)-expected)
        require(error <= F(5, 2*Q), "full quantization error bound violated")
        different = (actual > 0) != (expected > 0)
        if different:
            require(abs(expected) <= F(5, 2*Q), "decision mismatch outside bounded margin")
        mismatches += different
        max_error = max(max_error, error)
        records.append(dict(label="original-probability", index=index,
            original=[[str(v.numerator), str(v.denominator)] for v in original],
            represented=represented, native=actual, decision_mismatch=different,
            exact_net=[str(expected.numerator), str(expected.denominator)]))
    require(mismatches > 0, "decision-margin cases did not exercise a disagreement")
    return dict(cases=len(cases), decision_mismatches=mismatches, maximum_error=float(max_error),
                proved_error_bound=float(F(5, 2*Q)))


def check_wrapper(kernel):
    cases = [[], [0]*3, [0]*5, [True, 0, 0, 0], [0.0, 0, 0, 0],
             [2**63, 0, 0, 0], [-(2**63)-1, 0, 0, 0], [None, 0, 0, 0]]
    before = kernel.calls
    for values in cases:
        try:
            kernel.invoke(values)
        except ValueError:
            continue
        raise ValueError("malformed host input was not refused")
    require(kernel.calls == before, "wrapper refusal invoked native code")
    return dict(cases=len(cases), native_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage", choices=("development", "formal"), required=True)
    parser.add_argument("--source-commit")
    args = parser.parse_args()
    repository, compiler = HERE.parents[1], args.compiler.resolve()
    require(git(compiler, "rev-parse", "HEAD").decode().strip() == COMPILER_COMMIT, "compiler pin differs")
    require(not git(compiler, "status", "--porcelain", "--untracked-files=no"), "compiler tree changed")
    require(not any(k.startswith("HEPTA_HIA_") for k in os.environ), "inherited HIA backend selection")
    sources = {name: (HERE/name).read_bytes() for name in FILES}
    if args.stage == "formal":
        require(args.source_commit and len(args.source_commit) == 40, "formal source commit required")
        for name, raw in sources.items():
            relative = (HERE/name).relative_to(repository).as_posix()
            require(git(repository, "show", args.source_commit + ":" + relative) == raw, "uncommitted formal source")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = dict(schema="hepta.cell.information-value-qualification.v1", status="STARTED", stage=args.stage,
        source_commit=args.source_commit, compiler_commit=COMPILER_COMMIT, seed=SEED,
        python=platform.python_version(), source_files={k: digest(v) for k, v in sources.items()},
        task_confirmation_generated=False, owner_or_external_probe_executed=False,
        learning_gain=False, architecture_advantage=False, rsi=False)
    write_json(output/"REPORT.json", report)
    records, kernel = [], None
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        sys.path.insert(0, str(compiler))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        core = assemble_program(sources["voi_q24.hepta"])
        (output/"Core.json").write_bytes(core.canonical_bytes)
        builds = {}
        for kind, suffix in (("object", "o"), ("shared", "so")):
            builds[kind] = build_core(core, output/("voi."+suffix), backend="native", kind=kind)
        identity = dict(artifact_sha256=builds["shared"]["artifact_sha256"],
                        core_sha256=builds["shared"]["core_sha256"],
                        source_sha256=digest(sources["voi_q24.hepta"]), compiler_commit=COMPILER_COMMIT)
        kernel = NativeValue(output/"voi.so", identity)
        report.update(builds=builds, native_identity=identity,
                      numeric=check_numeric(kernel, records), quantization=check_quantization(kernel, records),
                      wrapper=check_wrapper(kernel))
        require(all((HERE/k).read_bytes() == v for k, v in sources.items()), "source changed during qualification")
        require(not git(compiler, "status", "--porcelain", "--untracked-files=no"), "compiler mutated")
        report.update(status="PASS_FINITE_NATIVE_INFORMATION_VALUE", exact_integer_error=0)
    except Exception as error:
        report.update(status="FAILED", error=repr(error))
        raise
    finally:
        for name, raw in sources.items():
            (output/name).write_bytes(raw)
        corpus = ("\n".join(json.dumps(v, separators=(",", ":")) for v in records)+"\n").encode()
        (output/"CASES.jsonl.gz").write_bytes(gzip.compress(corpus, mtime=0))
        report.update(native_calls=kernel.calls if kernel else 0, records=len(records),
                      cases_sha256=digest(corpus), wall_seconds=time.perf_counter()-wall,
                      cpu_seconds=time.process_time()-cpu)
        write_json(output/"REPORT.json", report)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
