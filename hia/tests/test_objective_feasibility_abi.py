#!/usr/bin/env python3
"""Qualify complete Objective feasibility against the complete frozen Rust owner."""
import argparse
import json
from pathlib import Path
import subprocess

from objective_original import ROOT, frozen_sources, require, sha
from objective_feasibility_cases import corpus
from objective_feasibility_native import Native, invalid_checks
from objective_feasibility_oracle import build_original


def exercise(library, work, report, dependency_target=None):
    work.mkdir(parents=True, exist_ok=False)
    original, original_receipt = build_original(work / "original", dependency_target)
    report["original"] = original_receipt
    workspace = original_receipt.get("dependency_workspace")
    if workspace is not None:
        report.setdefault("inputs", {}).update(workspace["fixture_inputs"])
        report.setdefault("inputs", {}).update(workspace["files"])
    rows = list(corpus())
    require(bool(rows), "empty original corpus")
    input_path = work / "cases.jsonl"
    input_path.write_text("".join(json.dumps(value, separators=(",", ":")) + "\n" for _, value in rows))
    expected_path = work / "original.jsonl"
    with input_path.open("rb") as stdin, expected_path.open("wb") as stdout, (work / "original.stderr").open("wb") as stderr:
        completed = subprocess.run([str(original)], stdin=stdin, stdout=stdout, stderr=stderr, timeout=300)
    require(completed.returncode == 0, "complete original oracle execution failed")
    expected = [json.loads(line) for line in expected_path.read_text().splitlines()]
    require(len(expected) == len(rows), "incomplete original oracle output")
    report.update(oracle_cases=len(rows), original_exit_code=completed.returncode,
                  original_input_sha256=sha(input_path.read_bytes()),
                  original_output_sha256=sha(expected_path.read_bytes()))
    native = Native(library, report)
    maximum_source = 0
    report["native_calls"] = 0
    for index, ((label, value), reference) in enumerate(zip(rows, expected, strict=True)):
        report["last_case"] = label
        actual, size = native.evaluate(value)
        maximum_source = max(maximum_source, size)
        report.update(native_calls=native.calls, checks=native.calls, completed_cases=index + 1)
        if actual != reference:
            (work / "mismatch.json").write_text(json.dumps({
                "case": label, "input": value, "expected": reference, "actual": actual}, indent=2) + "\n")
            raise RuntimeError("complete original mismatch: " + label)
    checks = invalid_checks(native)
    if workspace is not None:
        require(all(sha(Path(path).read_bytes()) == expected
                    for path, expected in {**workspace["fixture_inputs"], **workspace["files"]}.items()),
                "historical dependency inputs changed during ABI qualification")
    report.update(native_calls=native.calls, checks=native.calls, skipped=0,
                  malformed_frame_checks=checks, maximum_source_bytes=maximum_source)
    require(native.calls > len(rows) and report["completed_cases"] == len(rows),
            "incomplete native evidence")


def verify(args, report):
    frozen_sources()
    source = ROOT / "hia/objective_feasibility.hepta"
    contract = json.loads((ROOT / "hia/objective_feasibility.buffer_contract.json").read_bytes())
    require(contract["schema"] == "codex.hia.objective-feasibility-buffer-contract.v1"
            and contract["source_sha256"] == sha(source.read_bytes())
            and contract["source_bytes"] == source.stat().st_size,
            "Objective source differs from its bounded contract")
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    library = directory / "libcodex_hia_objective_feasibility.so"
    require(str(library) in report["inputs"], "Objective library was not admitted")
    names = ("test_objective_feasibility_abi.py", "objective_original.py",
             "objective_feasibility_cases.py", "objective_feasibility_codec.py",
             "objective_feasibility_native.py", "objective_feasibility_oracle.py",
             "fixtures/objective_feasibility_oracle.rs", "fixtures/objective_original.tar.gz",
             "fixtures/objective_original.manifest.json")
    paths = [ROOT / "hia/tests" / name for name in names]
    paths += [ROOT / "hia/objective_feasibility.hepta",
              ROOT / "hia/objective_feasibility.buffer_contract.json", ROOT / "codex-rs/Cargo.lock"]
    for path in paths:
        report["inputs"][str(path)] = sha(path.read_bytes())
    before = dict(report["inputs"])
    exercise(library, args.report.parent / (args.report.stem + "-work"), report,
             args.oracle_dependency_target)
    require(all(sha(Path(p).read_bytes()) == digest for p, digest in before.items()),
            "qualification inputs changed")
    require(recheck_inputs(report), "native build inputs changed")
    report.update(native_abi_passed=True, production_admission=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--oracle-dependency-target", type=Path,
                        help="explicit isolated default Cargo cache; ambiguous artifacts fail")
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents, "report output must be outside the checkout")
    require(not args.report.exists(), "preserve prior evidence; use a fresh report")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.objective-feasibility-abi.v1", passed=False, skipped=0,
                  checks=0, native_calls=0, production_admission=False, native_abi_passed=False,
                  whole_objective_domain_qualified=False,
                  scope="Complete check_feasibility_v1 domain logic against original Objective/types; "
                        "host clock/call budget and receipt construction remain in the Rust consumer.")
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in
                      ("passed", "skipped", "oracle_cases", "native_calls", "production_admission")}))


if __name__ == "__main__":
    main()
