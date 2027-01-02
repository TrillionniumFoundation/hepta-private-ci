"""Direct editing, materialization and complete finite-controller qualification."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import sys
import time

from .compiler import compile_program
from .evaluation import domain_panel, trajectory_panel, write_json
from .numeric import Weights, forward
from .repair import Obligation, RepairRejected, merge_disjoint, propose, protected_columns_equal
from .scenarios import (RULE_IDS, feedback_rows, negative_feedback_rows,
                        priority_probe_source, protected_columns, source_program)
from .symbolic_reference import step_reference


def _obligations(rows):
    return tuple(Obligation(row.state, row.event, row.next_state, row.output, row.name) for row in rows)


def _source_identity(include_native):
    root = Path(__file__).parent
    paths = [path for path in sorted(root.glob("*"))
             if path.is_file() and path.suffix in (".py", ".md")]
    if include_native:
        paths.append(root / "object_tasks/hia_integer.py")
    result = {}
    for path in paths:
        raw = path.read_bytes()
        result[path.relative_to(root).as_posix()] = dict(
            bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    return result


def construct_variants(output, check):
    source = source_program("parent")
    compilation = compile_program(source)
    parent = compilation.weights
    feedback = feedback_rows()
    masks = tuple((RULE_IDS.index(task + "_cancel"),) for task in ("A", "B"))
    children = tuple(propose(parent, _obligations((row,)), mask) for row, mask in zip(feedback, masks))
    merged = merge_disjoint(parent, children)
    sequential = propose(children[0].candidate, _obligations((feedback[1],)), masks[1])
    reverse = propose(children[1].candidate, _obligations((feedback[0],)), masks[0])
    variants = dict(parent=parent, child_a=children[0].candidate,
                    child_b=children[1].candidate, merged=merged)
    check("disjoint_merge_order", merge_disjoint(parent, children[::-1]) == merged)
    check("sequential_generations_equal_merge", sequential.candidate == merged == reverse.candidate)
    check("parent_unchanged", parent == compile_program(source).weights)
    check("each_child_changes_one_coefficient", all(len(x.changed_parameters) == 1 for x in children))
    write_json(output / "PARENT_PROGRAM.json", source)
    write_json(output / "SOURCE_MAP.json", compilation.source_map())
    write_json(output / "FEEDBACK.json", [row.to_dict() for row in feedback])
    write_json(output / "EDIT_PROPOSALS.json", dict(children=[x.report() for x in children],
        sequential=sequential.report(), reverse=reverse.report(), merged_sha256=merged.identity))
    for name, weights in variants.items():
        check(name + "_compiled_spec", weights == compile_program(source_program(name)).weights)
        check(name + "_protected_columns", protected_columns_equal(parent, weights, protected_columns(name)))
        path = output / (name + ".weights.json")
        path.write_bytes(weights.canonical_bytes())
        variants[name] = Weights.from_bytes(path.read_bytes())
        check(name + "_materialized_roundtrip", variants[name] == weights)
    rejected = {}
    for name, rows in negative_feedback_rows().items():
        try:
            propose(parent, _obligations(rows), masks[0])
        except RepairRejected as error:
            rejected[name] = str(error)
        check("reject_" + name, name in rejected)
    for name, invalid in (("overlapping_children", (children[0], children[0])),
                          ("wrong_parent", (sequential,))):
        try:
            merge_disjoint(parent, invalid)
        except RepairRejected as error:
            rejected[name] = str(error)
        check("reject_" + name, name in rejected)
    write_json(output / "EXPECTED_REJECTIONS.json", rejected)
    priority = compile_program(priority_probe_source()).weights
    check("priority_specific_wins_overlap", forward(priority, (1,), 0).output == (1, 0))
    fallback = forward(priority, (0,), 0)
    check("priority_fallback_changes_next_state", (fallback.state, fallback.output) == ((1,), (0, 1)))
    return variants


def main(output, source_commit, native_builds=None, construct_only=False):
    if re.fullmatch(r"[0-9a-f]{40}", source_commit) is None:
        raise ValueError("full source commit identity required")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started, clock = datetime.now(timezone.utc).isoformat(), time.perf_counter()
    calls = {"numeric_forward_entries": 0, "symbolic_step_entries": 0,
             "native_forward_attempts": 0, "native_forward_completed": 0}
    checks, failures = {}, []
    def check(name, condition):
        checks[name] = bool(condition)
        if not condition:
            failures.append(name)
    def count(frame, event, arg):
        if event == "call":
            if frame.f_code is forward.__code__:
                calls["numeric_forward_entries"] += 1
            elif frame.f_code is step_reference.__code__:
                calls["symbolic_step_entries"] += 1
    sources = _source_identity(native_builds is not None)
    write_json(output / "SOURCE_IDENTITY.json", dict(source_commit=source_commit, files=sources))
    write_json(output / "EXECUTION_START.json", dict(started_utc=started, python=sys.version,
        platform=platform.platform(), source_commit=source_commit,
        native_builds=native_builds, construct_only=construct_only))
    native = None
    sys.setprofile(count)
    try:
        variants = construct_variants(output, check)
        if native_builds is not None:
            from .object_tasks.hia_integer import NativeIntegerCell
            directories = json.loads(Path(native_builds).read_text())
            if (type(directories) is not dict or set(directories) != set(variants)
                    or any(type(path) is not str or not path for path in directories.values())):
                raise ValueError("native build map must cover all four variants")
            native = {name: NativeIntegerCell(Path(directory)) for name, directory in directories.items()}
        exhaustive, partitions, cold = None, None, None
        if not construct_only:
            exhaustive, _ = domain_panel(variants, output, check, native, calls)
            partitions, _ = trajectory_panel(variants, output, check, native, calls)
            from .cold_validation import cold_validate
            cold = cold_validate(variants, output, check, native_builds)
        post_sources = _source_identity(native_builds is not None)
        check("source_stable_during_execution", sources == post_sources)
        write_json(output / "SOURCE_IDENTITY_AFTER.json", dict(source_commit=source_commit, files=post_sources))
        report = dict(started_utc=started, finished_utc=datetime.now(timezone.utc).isoformat(),
            wall_seconds=time.perf_counter() - clock, source_commit=source_commit,
            checks=checks, failed_checks=failures, calls=calls, exhaustive=exhaustive,
            partitions=partitions, cold=cold, gradients=0, optimizer_steps=0, gpu_calls=0,
            parameter_count=variants["parent"].parameter_count, construct_only=construct_only,
            native_calls=None if native is None else {name: cell.calls for name, cell in native.items()},
            claims=dict(finite_program_panel_passed=not construct_only and not failures,
                        raw_modality_understanding=False, real_external_actions=False,
                        general_foundation=False, all_rsi_closed=False))
        write_json(output / "QUALIFICATION.json", report)
        write_json(output / "ADOPTION.json", dict(parent_sha256=variants["parent"].identity,
            candidate_sha256=variants["merged"].identity, eligible=not failures and not construct_only,
            cold_process_passed=cold is not None and cold.get("mismatch_rows") == 0,
            scope="declared finite controller semantics, composition panel and independent cold replay",
            production_generation_adopted=False, actual_effect_authority=False))
        return report
    except BaseException as error:
        write_json(output / "FAILURE.json", dict(type=type(error).__name__, message=str(error),
            calls=calls, checks=checks, failed_checks=failures,
            native_calls=None if native is None else {name: cell.calls for name, cell in native.items()}))
        raise
    finally:
        sys.setprofile(None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--native-builds")
    parser.add_argument("--construct-only", action="store_true")
    args = parser.parse_args()
    result = main(args.output, args.source_commit, args.native_builds, args.construct_only)
    print(json.dumps({key: result[key] for key in ("failed_checks", "calls", "partitions", "wall_seconds")}))
    raise SystemExit(bool(result["failed_checks"]))
