"""Bind the original a0 requirements to exact commands, binaries, and test names."""

import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
INPUT_PATH = ".github/qualification/a0-required-inputs.json"
BINDING_PATH = ".github/qualification/a0-required-bindings.json.gz"
INPUT_SHA256 = "883380be0e33c0e07dc0887b86ffcf0ff2d17359192c11e98e07f884e88474e6"
DRIVER_SHA256 = "785740900622a0378a5309dcc4141a34b0c9407dc38e8892ed3d966cbb631f32"
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
PASS = re.compile(
    r"^[ \t]*PASS[ \t]+\[[^\]\r\n]+\][ \t]+"
    r"(?:\([ \t]*(\d+)/[ \t]*(\d+)\)[ \t]+)?([^\s]+)[ \t]+([^\s]+)[ \t]*$",
    re.MULTILINE,
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def binding_identities(binding):
    if binding["status"] == "bound":
        return [binding["identity"]]
    if binding["status"] == "require_all":
        return binding["identities"]
    return []


def load_contract(root=ROOT):
    raw = (root / INPUT_PATH).read_bytes()
    if sha256(raw) != INPUT_SHA256:
        raise ValueError("the physical original a0 required-inputs file changed")
    inputs = json.loads(raw)
    encoded = gzip.decompress((root / BINDING_PATH).read_bytes())
    contract = json.loads(encoded)
    if (
        len(inputs) != 1758
        or contract["original_input_sha256"] != INPUT_SHA256
        or contract["original_driver_sha256"] != DRIVER_SHA256
        or len(contract["requirements"]) != len(inputs)
        or len(contract["original_steps"]) != 22
    ):
        raise ValueError("incomplete original a0 input or command provenance")
    steps = {step["name"]: step for step in contract["original_steps"]}
    if len(steps) != 22 or len({tuple(s["command"]) for s in steps.values()}) != 22:
        raise ValueError("original command identities are not unique")
    for index, (original, binding) in enumerate(zip(inputs, contract["requirements"])):
        if binding["index"] != index or any(
            binding[key] != original[key] for key in ("package", "name")
        ):
            raise ValueError("binding differs from the original required-name record")
        if binding["lane"] not in contract["lanes"]:
            raise ValueError("requirement has no reviewed lane")
        if binding["status"] in ("bound", "require_all"):
            identities = binding_identities(binding)
            if not identities or len({tuple(row) for row in identities}) != len(
                identities
            ):
                raise ValueError("canonical identities are empty or duplicated")
            package = binding["package"]
            for binary, test in identities:
                if binary != package and not binary.startswith(package + "::"):
                    raise ValueError("test binary belongs to another package")
                if test.split("::")[-1] != original["name"].split("::")[-1]:
                    raise ValueError(
                        "canonical test changed the original test function"
                    )
            if not binding["eligible_steps"] or not binding["evidence"]:
                raise ValueError(
                    "bound identity has no original source or step evidence"
                )
            for name in binding["eligible_steps"]:
                command = steps[name]["command"]
                packages = [
                    command[i + 1] for i, arg in enumerate(command[:-1]) if arg == "-p"
                ]
                if package not in packages:
                    raise ValueError(
                        "original step does not select the required package"
                    )
        elif binding["status"] not in ("unknown", "ambiguous"):
            raise ValueError("unsupported binding status")
    contract["input_identity"] = {
        "required_inputs_sha256": INPUT_SHA256,
        "bindings_sha256": sha256(encoded),
        "original_driver_sha256": DRIVER_SHA256,
    }
    return contract


def parse_pass_records(text):
    records = []
    for match in PASS.finditer(ANSI.sub("", text)):
        current, total, binary, test = match.groups()
        if current is not None and not 1 <= int(current) <= int(total):
            raise ValueError("invalid nextest progress column")
        records.append([binary, test])
    if len({tuple(row) for row in records}) != len(records):
        raise ValueError("duplicate PASS identity with retries disabled")
    return records


def original_step(contract, command):
    return next(
        (s for s in contract["original_steps"] if s["command"] == command), None
    )


def step_requirements(contract, command, records):
    step = original_step(contract, command)
    if step is None:
        return {"original_step": None, "required": [], "missing": []}
    present = {tuple(row) for row in records}
    missing = [
        row
        for row in step["required_bindings"]
        if not binding_identities(row)
        or any(tuple(identity) not in present for identity in binding_identities(row))
    ]
    return {
        "original_step": step["name"],
        "required": step["required_bindings"],
        "missing": missing,
    }


def verify_step_requirements(contract, lane, step, records):
    required = step_requirements(contract, step["command"], records)
    if not required["missing"]:
        return
    present = {tuple(identity) for identity in records}
    detail = {
        "lane": lane,
        "step": step["name"],
        "original_step": required["original_step"],
        "command": step["command"],
        "exit": step["exit"],
        "passed": step["passed"],
        "missing": [
            {
                "name": binding["name"],
                "status": binding["status"],
                "identities": [
                    identity
                    for identity in binding_identities(binding)
                    if tuple(identity) not in present
                ],
            }
            for binding in required["missing"]
        ],
    }
    raise ValueError(
        "native step omitted an original per-command requirement: "
        + json.dumps(detail, sort_keys=True)
    )


def check_requirements(contract, results, lane=None):
    observed = {}
    for result in results:
        step = original_step(contract, result["command"])
        if step is not None:
            observed.setdefault(step["name"], set()).update(
                tuple(row) for row in result["pass_records"]
            )
    rows = []
    for binding in contract["requirements"]:
        if lane is not None and binding["lane"] != lane:
            continue
        identities = binding_identities(binding)
        evidence = [
            {"original_step": name, "binary": identity[0], "test": identity[1]}
            for identity in identities
            for name in binding["eligible_steps"]
            if tuple(identity) in observed.get(name, set())
        ]
        passed_identities = {(item["binary"], item["test"]) for item in evidence}
        passed = bool(identities) and all(
            tuple(identity) in passed_identities for identity in identities
        )
        rows.append(
            {
                "index": binding["index"],
                "package": binding["package"],
                "name": binding["name"],
                "status": "passed"
                if passed
                else ("missing" if identities else binding["status"]),
                "required_identities": identities,
                "passed_identity_count": len(passed_identities),
                "evidence": evidence,
            }
        )
    return {
        "scope": "all original requirements"
        if lane is None
        else "original requirements assigned to " + lane,
        "input_identity": contract["input_identity"],
        "required": len(rows),
        "required_identity_bindings": sum(
            len(row["required_identities"]) for row in rows
        ),
        "unique_required_identities": len(
            {tuple(identity) for row in rows for identity in row["required_identities"]}
        ),
        "passed": sum(row["status"] == "passed" for row in rows),
        "unresolved": sum(row["status"] in ("unknown", "ambiguous") for row in rows),
        "verified": all(row["status"] == "passed" for row in rows),
        "requirements": rows,
    }


def aggregate(artifact_root, output, root=ROOT):
    contract = load_contract(root)
    sha = os.environ["GITHUB_SHA"]
    attempt = os.environ["GITHUB_RUN_ATTEMPT"]
    tree = subprocess.check_output(
        ["git", "rev-parse", "HEAD^{tree}"], cwd=root, text=True
    ).strip()
    receipts = []
    results = []
    for lane in contract["lanes"]:
        directory = artifact_root / f"integration-native-{lane}-{sha}-{attempt}"
        receipt = json.loads((directory / "result.json").read_text())
        if (
            receipt["lane"] != lane
            or receipt["source"]["sha"] != sha
            or receipt["source"]["tree"] != tree
        ):
            raise ValueError("native artifact belongs to another lane or source")
        if receipt["coverage"]["input_identity"] != contract["input_identity"]:
            raise ValueError("native artifact used another original-name contract")
        expected = [s for s in contract["ci_steps"] if s["lane"] == lane]
        if [(s["name"], s["command"]) for s in receipt["steps"]] != [
            (s["name"], s["command"]) for s in expected
        ]:
            raise ValueError("native artifact omitted or replaced a reviewed command")
        for path, digest in receipt["source"]["guarded_files"].items():
            if sha256((root / path).read_bytes()) != digest:
                raise ValueError(
                    "native artifact guarded input differs from this checkout"
                )
        for step in receipt["steps"]:
            data = (directory / (step["name"] + ".log")).read_bytes()
            named = (directory / (step["name"] + ".passed-tests.json")).read_bytes()
            if (
                sha256(data) != step["log_sha256"]
                or sha256(named) != step["passed_tests_sha256"]
            ):
                raise ValueError("native artifact log or PASS identities changed")
            records = parse_pass_records(data.decode("utf-8", errors="replace"))
            if records != json.loads(named):
                raise ValueError("PASS identities do not match the actual native log")
            verify_step_requirements(contract, lane, step, records)
            results.append({**step, "pass_records": records})
        receipts.append(receipt)
    report = check_requirements(contract, results)
    report["source"] = {"sha": sha, "tree": tree}
    report["all_native_commands_passed"] = all(
        receipt["status"] == "passed"
        and all(step["passed"] and step["exit"] == 0 for step in receipt["steps"])
        for receipt in receipts
    )
    report["complete_historical_required_names_verified"] = (
        report["verified"] and report["required"] == 1758
    )
    report["passed_gate"] = (
        report["complete_historical_required_names_verified"]
        and report["all_native_commands_passed"]
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["passed_gate"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: owned_rust_required.py ARTIFACT_ROOT REPORT_JSON")
    destination = Path(sys.argv[2])
    try:
        code = aggregate(Path(sys.argv[1]), destination)
    except Exception as error:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(
                {
                    "passed_gate": False,
                    "complete_historical_required_names_verified": False,
                    "error": {"type": type(error).__name__, "message": str(error)},
                },
                indent=2,
            )
            + "\n"
        )
        raise
    raise SystemExit(code)
