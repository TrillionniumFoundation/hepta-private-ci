#!/usr/bin/env python3
"""Run bounded source mutations against learning.operator safety invariants."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "codex-rs/Cargo.toml"


@dataclass(frozen=True)
class Mutant:
    name: str
    path: str
    original: str
    replacement: str
    command: tuple[str, ...]
    required_test: str
    replace_last: bool = False


OPERATOR_TEST = (
    "cargo",
    "test",
    "--manifest-path",
    str(MANIFEST),
    "--locked",
    "-p",
    "codex-hepta-bellman-operator",
)
OWNER_TEST = (
    "cargo",
    "test",
    "--manifest-path",
    str(MANIFEST),
    "--locked",
    "-p",
    "codex-hepta-agentd",
    "--test",
    "terminal_cell_owner",
    "real_owner_decision_outcome_freeze_fit_registry_reload_and_withdrawal",
    "--",
    "--exact",
    "--test-threads=1",
)

CURRENT_MUTANTS = (
    Mutant(
        name="duplicate-evidence-admission",
        path="codex-rs/hepta-bellman-operator/src/learned.rs",
        original="if !seen_evidence.insert(sample.evidence_digest) {",
        replacement="if false && !seen_evidence.insert(sample.evidence_digest) {",
        command=OPERATOR_TEST,
        required_test="learned::tests::op_05_default_fit_rejects_relabelled_duplicate_evidence",
    ),
    Mutant(
        name="payload-pin-digest-binding",
        path="codex-rs/hepta-bellman-operator/src/loaded.rs",
        original=(
            ".any(Digest32::is_zero)\n"
            "            || Digest32::of_bytes(bytes) != pin.payload_digest"
        ),
        replacement=(
            ".any(Digest32::is_zero)\n"
            "            && Digest32::of_bytes(bytes) != pin.payload_digest"
        ),
        command=OPERATOR_TEST,
        required_test="loaded::tests::independent_pin_and_all_truncations_are_checked",
    ),
    Mutant(
        name="fit-time-ledger-revalidation",
        path="codex-rs/hepta-bellman-operator/src/owner_terminal.rs",
        original="owner.revalidate_dataset_snapshot(&frozen.dataset, now)?;",
        replacement="let _ = (owner, now);",
        command=OWNER_TEST,
        required_test="real_owner_decision_outcome_freeze_fit_registry_reload_and_withdrawal",
        replace_last=True,
    ),
)


# The retained Source numerical/codec profile is a separate live namespace.
# Its original guards are tested independently of the Current default profile.
SOURCE16D_OWNER_TEST = (
    *OWNER_TEST[:9],
    "source16d::real_owner_decision_outcome_freeze_fit_registry_reload_and_withdrawal",
    *OWNER_TEST[10:],
)
SOURCE16D_MUTANTS = (
    Mutant(
        name="source16d-duplicate-evidence-admission",
        path="codex-rs/hepta-bellman-operator/src/legacy_source16d_v1/learned.rs",
        original="if !seen_evidence.insert(sample.evidence_digest) {",
        replacement="if false && !seen_evidence.insert(sample.evidence_digest) {",
        command=OPERATOR_TEST,
        required_test="legacy_source16d_v1::learned::tests::op_05_default_fit_rejects_relabelled_duplicate_evidence",
    ),
    Mutant(
        name="source16d-payload-pin-digest-binding",
        path="codex-rs/hepta-bellman-operator/src/legacy_source16d_v1/loaded.rs",
        original=(
            "if pin.payload_digest.is_zero() || "
            "Digest32::of_bytes(bytes) != pin.payload_digest {"
        ),
        replacement=(
            "if pin.payload_digest.is_zero() && "
            "Digest32::of_bytes(bytes) != pin.payload_digest {"
        ),
        command=OPERATOR_TEST,
        required_test="legacy_source16d_v1::loaded::tests::independent_pin_and_all_truncations_are_checked",
    ),
    Mutant(
        name="source16d-fit-time-ledger-revalidation",
        path="codex-rs/hepta-bellman-operator/src/legacy_source16d_v1/owner_terminal.rs",
        original="owner.revalidate_dataset_snapshot(&frozen.dataset, now)?;",
        replacement="let _ = (owner, now);",
        command=SOURCE16D_OWNER_TEST,
        required_test="source16d::real_owner_decision_outcome_freeze_fit_registry_reload_and_withdrawal",
        replace_last=True,
    ),
)
MUTANTS = (*CURRENT_MUTANTS, *SOURCE16D_MUTANTS)


def run(command: tuple[str, ...]) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["CARGO_TERM_COLOR"] = "never"
    return subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def replace(text: str, mutant: Mutant) -> str:
    count = text.count(mutant.original)
    if count == 0:
        raise ValueError(f"mutation anchor missing: {mutant.name}")
    if mutant.replace_last:
        index = text.rfind(mutant.original)
        return text[:index] + mutant.replacement + text[index + len(mutant.original) :]
    if count != 1:
        raise ValueError(f"mutation anchor is ambiguous: {mutant.name} count={count}")
    return text.replace(mutant.original, mutant.replacement, 1)


def rust_test_observation(text: str) -> dict[str, object]:
    """Observe completed libtest cases; build errors and ignored tests never kill.

    Existing ignored performance tests remain visible in the record. The named
    safety test itself must pass in the baseline and fail under its mutation.
    """
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    summaries = re.findall(
        r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; "
        r"(\d+) ignored; (\d+) measured; (\d+) filtered out; finished in .+$",
        text,
        re.MULTILINE,
    )
    cases = re.findall(
        r"^test (.+?) \.\.\. (ok|FAILED|ignored)(?:[ ,].*)?$",
        text,
        re.MULTILINE,
    )
    passed = [name for name, result in cases if result == "ok"]
    failed = [name for name, result in cases if result == "FAILED"]
    ignored = [name for name, result in cases if result == "ignored"]
    counts = {
        "passed": sum(int(row[1]) for row in summaries),
        "failed": sum(int(row[2]) for row in summaries),
        "ignored": sum(int(row[3]) for row in summaries),
    }
    # A build failure after an earlier test binary completed still invalidates
    # this attempt. Cargo's normal "test failed" trailer is not a build error.
    compiler_failure = bool(
        re.search(
            r"^error(?:\[[^\]]+\])?: (?!test failed(?:,|$))[^\n]*",
            text,
            re.MULTILINE,
        )
    )
    return {
        **counts,
        "summaryCount": len(summaries),
        "passedTests": passed,
        "failedTests": failed,
        "ignoredTests": ignored,
        "caseCountsMatch": bool(summaries)
        and (counts["passed"], counts["failed"], counts["ignored"])
        == (len(passed), len(failed), len(ignored)),
        "compilerFailure": compiler_failure,
    }


def baseline_passed(
    completed: subprocess.CompletedProcess[str],
    observation: dict[str, object],
    required_tests: list[str],
) -> bool:
    return (
        bool(required_tests)
        and completed.returncode == 0
        and observation["caseCountsMatch"] is True
        and observation["compilerFailure"] is False
        and observation["failed"] == 0
        and all(name in observation["passedTests"] for name in required_tests)
    )


def mutant_killed(
    completed: subprocess.CompletedProcess[str],
    observation: dict[str, object],
    mutant: Mutant,
) -> bool:
    return (
        completed.returncode > 0
        and observation["caseCountsMatch"] is True
        and observation["compilerFailure"] is False
        and observation["failed"] > 0
        and mutant.required_test in observation["failedTests"]
    )


def retain_command_output(
    output_path: Path, label: str, completed: subprocess.CompletedProcess[str]
) -> dict[str, object]:
    path = output_path.with_name(f"{output_path.stem}.{label}.log")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = completed.stdout.encode("utf-8")
    with path.open("xb") as stream:
        stream.write(data)
    return {
        "path": str(path.relative_to(ROOT)),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output_path = (ROOT / args.output).resolve()
    if ROOT.resolve() not in output_path.parents:
        print("output must remain inside repository workspace", file=sys.stderr)
        return 1

    baseline_commands: dict[tuple[str, ...], dict[str, object]] = {}
    results: list[dict[str, object]] = []
    try:
        for index, command in enumerate(
            dict.fromkeys(mutant.command for mutant in MUTANTS)
        ):
            completed = run(command)
            observation = rust_test_observation(completed.stdout)
            required_tests = [
                mutant.required_test for mutant in MUTANTS if mutant.command == command
            ]
            output_log = retain_command_output(
                output_path, f"baseline-{index}", completed
            )
            baseline_commands[command] = {
                "command": list(command),
                "returnCode": completed.returncode,
                "observation": observation,
                "requiredPassedTests": required_tests,
                "outputLog": output_log,
            }
            if not baseline_passed(completed, observation, required_tests):
                print(completed.stdout, file=sys.stderr)
                raise RuntimeError(f"baseline command failed: {' '.join(command)}")

        for mutant in MUTANTS:
            path = ROOT / mutant.path
            original_bytes = path.read_bytes()
            original_text = original_bytes.decode("utf-8")
            mutated_text = replace(original_text, mutant)
            try:
                path.write_text(mutated_text, encoding="utf-8")
                completed = run(mutant.command)
                observation = rust_test_observation(completed.stdout)
                output_log = retain_command_output(output_path, mutant.name, completed)
                killed = mutant_killed(completed, observation, mutant)
                results.append(
                    {
                        "name": mutant.name,
                        "source": mutant.path,
                        "command": list(mutant.command),
                        "returnCode": completed.returncode,
                        "killed": killed,
                        "requiredFailedTest": mutant.required_test,
                        "observation": observation,
                        "outputLog": output_log,
                        "outputTail": completed.stdout[-4000:],
                    }
                )
                if not killed:
                    raise RuntimeError(f"surviving safety mutant: {mutant.name}")
            finally:
                path.write_bytes(original_bytes)

        clean = subprocess.run(
            ("git", "diff", "--exit-code", "--", *(mutant.path for mutant in MUTANTS)),
            cwd=ROOT,
            check=False,
        )
        if clean.returncode != 0:
            raise RuntimeError("mutation sources were not restored")

        payload = {
            "schema": "hepta.learning-operator.mutation.v1",
            "baselineCommands": list(baseline_commands.values()),
            "mutants": results,
            "requiredMutants": len(MUTANTS),
            "killedMutants": sum(1 for result in results if result["killed"]),
            "thresholdPercent": 100,
            "passed": all(result["killed"] for result in results),
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    except (OSError, UnicodeError, ValueError, RuntimeError) as error:
        print(f"learning.operator mutation failure: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
