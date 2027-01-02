"""Materialize a proposal from frozen parent failure data and an external goal."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import sys
import time

from ... import compiler, numeric, repair
from .. import policy
from .boundary import Target, repair_model
from .evidence import canonical, digest, extract_failure

BASE_COMMIT = "ff7a0dc462821bdfc168728f29168cc189846fab"
CONTRACT_KEYS = {"schema", "base_commit", "parent_model_id", "parent_program_id",
    "parent_model_sha256", "point_sha256", "evidence_sha256", "trace_sha256", "target",
    "protection", "editable_domain", "max_changed_coordinates", "max_l1", "adoption",
    "failure_selector", "rationale"}


def read_json(raw):
    if type(raw) is not bytes or len(raw) > 1_048_576:
        raise ValueError("bounded JSON bytes required")
    return json.loads(raw, object_pairs_hook=numeric._unique_object)


def source_identity(root, lock):
    if lock["base_commit"] != BASE_COMMIT or type(lock["files"]) is not dict:
        raise ValueError("source-lock base or schema")
    mandatory = {
        str(Path(module.__file__).resolve().relative_to(root))
        for module in (compiler, numeric, repair, policy,
                       sys.modules[repair_model.__module__], sys.modules[extract_failure.__module__])}
    mandatory.add(str(Path(__file__).resolve().relative_to(root)))
    if not mandatory <= set(lock["files"]):
        raise ValueError("source lock omits a candidate/solver dependency")
    actual = {}
    for relative, record in lock["files"].items():
        path = Path(relative)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("source-lock path escapes its root")
        raw = (root / path).read_bytes()
        actual[relative] = dict(bytes=len(raw), sha256=digest(raw))
        if actual[relative] != record:
            raise ValueError("source bytes differ from frozen lock: " + relative)
    return actual


def construct(parent_raw, trace_raw, contract):
    if (type(contract) is not dict or set(contract) != CONTRACT_KEYS
            or contract["schema"] != "hepta.object-task.trace-repair.contract.v1"
            or contract["base_commit"] != BASE_COMMIT
            or contract["protection"] != "all_other_binary_state_event_pairs"
            or contract["editable_domain"] != "active_rule_update_and_output"
            or contract["adoption"] != "fresh_session_only"
            or type(contract["rationale"]) is not str or not 1 <= len(contract["rationale"]) <= 2000):
        raise ValueError("contract schema, scope or adoption rule")
    for key in ("parent_model_id", "parent_program_id", "parent_model_sha256", "point_sha256",
                "evidence_sha256", "trace_sha256"):
        if type(contract[key]) is not str or re.fullmatch("[0-9a-f]{64}", contract[key]) is None:
            raise ValueError("contract identity: " + key)
    parent = policy.Model.loads(parent_raw)
    if (digest(parent_raw) != contract["parent_model_sha256"]
            or parent.identity != contract["parent_model_id"]
            or parent.program.identity != contract["parent_program_id"]
            or digest(parent.point_bytes) != contract["point_sha256"]):
        raise ValueError("contract does not bind this parent/point head")
    selection = contract["failure_selector"]
    if type(selection) is not dict or set(selection) != {"context", "proposal_ordinal", "max_age_ns"}:
        raise ValueError("explicit failure selector required")
    evidence = extract_failure(trace_raw, parent,
        expected_trace_sha256=contract["trace_sha256"], **selection)
    if digest(canonical(evidence)) != contract["evidence_sha256"]:
        raise ValueError("failure projection identity changed")
    target = Target.from_dict(contract["target"])
    if evidence["input"] != dict(state=list(target.state), event=target.event):
        raise ValueError("target input is not the selected recorded failure")
    child, report = repair_model(parent, target,
        max_changed_coordinates=contract["max_changed_coordinates"], max_l1=contract["max_l1"])
    if parent.dumps() != parent_raw:
        raise AssertionError("parent bytes changed")
    return child.dumps(), evidence, report


def main(parent_path, trace_path, contract_path, lock_path, output):
    root = Path(__file__).resolve().parents[5]
    lock_raw, contract_raw = Path(lock_path).read_bytes(), Path(contract_path).read_bytes()
    lock, contract = read_json(lock_raw), read_json(contract_raw)
    source_before = source_identity(root, lock)
    parent_raw, trace_raw = Path(parent_path).read_bytes(), Path(trace_path).read_bytes()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    calls = dict(numeric_forward=0, constraint_solver=0, source_compiler=0,
                 authored_model=0, legacy_differentiation=0)
    code_names = {numeric.forward.__code__: "numeric_forward", repair.propose.__code__: "constraint_solver",
                  compiler.compile_program.__code__: "source_compiler",
                  policy.Model.authored.__func__.__code__: "authored_model",
                  policy.differentiate_recovery.__code__: "legacy_differentiation"}
    def count(frame, event, arg):
        if event == "call" and frame.f_code in code_names:
            calls[code_names[frame.f_code]] += 1
    def write(name, raw):
        with (output / name).open("xb") as stream:
            stream.write(raw)
    started, prior_profile = time.perf_counter(), sys.getprofile()
    write("INPUT_BINDING.json", canonical(dict(base_commit=BASE_COMMIT,
        source_lock_sha256=digest(lock_raw), contract_sha256=digest(contract_raw),
        parent_model_sha256=digest(parent_raw), trace_sha256=digest(trace_raw))))
    try:
        sys.setprofile(count)
        child, evidence, report = construct(parent_raw, trace_raw, contract)
        sys.setprofile(prior_profile)
        if calls["constraint_solver"] != 1 or any(calls[key] for key in (
                "source_compiler", "authored_model", "legacy_differentiation")):
            raise AssertionError("candidate path did not use only the declared repair solver")
        if source_identity(root, lock) != source_before or Path(parent_path).read_bytes() != parent_raw:
            raise AssertionError("source or parent changed during candidate construction")
        for name, raw in (("PARENT.model.json", parent_raw), ("CANDIDATE.model.json", child),
                          ("TARGET_CONTRACT.json", contract_raw), ("SOURCE_LOCK.json", lock_raw),
                          ("DEVELOPMENT_EVIDENCE.json", canonical(evidence)), ("EDIT_REPORT.json", canonical(report))):
            write(name, raw)
        result = dict(schema="hepta.object-task.trace-repair.build.v1", calls=calls,
            elapsed_seconds=time.perf_counter() - started, python=sys.version, platform=platform.platform(),
            source_unchanged=True, parent_unchanged=True, candidate_sha256=digest(child),
            changed_coordinates=report["changed_coordinate_count"], entrywise_l1=report["entrywise_l1"],
            holdout_runs=0, native_runs=0, application_runs=0, production_adoption=False)
        write("BUILD_RESULT.json", canonical(result))
        return result
    except BaseException as error:
        write("FAILURE.json", canonical(dict(error_type=type(error).__name__, message=str(error),
            calls=calls, elapsed_seconds=time.perf_counter() - started)))
        raise
    finally:
        sys.setprofile(prior_profile)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("parent", "trace", "contract", "source-lock", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    print(json.dumps(main(args.parent, args.trace, args.contract, args.source_lock, args.output), sort_keys=True))
