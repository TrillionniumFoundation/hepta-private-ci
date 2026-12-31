"""Exact portable staging and the original metadata-only freezer."""
import json
import os
from pathlib import Path
import sys
import time

import completion_supervisor as supervisor
from actions_io import bounded_read, identity

OUTPUTS = ("SOURCE_FREEZE_V2.json", "SOURCE_LOCATIONS_V2.json",
           "AUTHOR_STATIC_REVIEW_V2.json", "QUALIFICATION_CANDIDATE_V2.json")


def stage_snapshot(root, declaration, require_fresh):
    rows, total = {}, 0
    for row in declaration["files"]:
        name = row["relative_path"]
        if (type(name) is not str or not name or len(name) > 240
                or not name.isascii() or name.startswith("/")
                or any(part in ("", ".", "..") for part in name.split("/"))
                or name in rows or name in OUTPUTS):
            raise ValueError("PORTABLE_STAGE_PATH")
        path = root / name
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root):
            raise ValueError("PORTABLE_STAGE_ESCAPE")
        actual = identity(path)
        if actual != {key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("PORTABLE_STAGE_IDENTITY:" + name)
        rows[name] = actual
        total += actual["bytes"]
    if len(rows) != 43 or total > 8388608:
        raise ValueError("EXACT_43_SOURCE_STAGE")
    actual, entries = set(), 0
    for path in root.rglob("*"):
        entries += 1
        if entries > 180 or path.is_symlink():
            raise ValueError("PORTABLE_STAGE_TREE")
        if path.is_file():
            actual.add(path.relative_to(root).as_posix())
        elif not path.is_dir():
            raise ValueError("PORTABLE_STAGE_SPECIAL_FILE")
    generated = actual & set(OUTPUTS)
    if actual - set(rows) != generated or (require_fresh and generated):
        raise ValueError("FRESH_PORTABLE_METADATA_STAGE")
    return {"files": [{"relative_path": name, **rows[name]} for name in sorted(rows)],
            "source_files": len(rows), "source_bytes": total}


def copy_original(source, destination):
    raw = bounded_read(source)
    if destination.exists():
        if bounded_read(destination) != raw:
            raise ValueError("METADATA_COPY_CHANGED")
        return identity(destination)
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    primary = tb = None
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            if count <= 0:
                raise OSError("METADATA_SHORT_COPY")
            view = view[count:]
        os.fsync(fd)
    except BaseException as error:
        primary, tb = error, error.__traceback__
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                primary, tb = error, error.__traceback__
    if primary is not None:
        raise primary.with_traceback(tb)
    if bounded_read(destination) != raw:
        raise ValueError("METADATA_COPY_IDENTITY")
    return identity(destination)


def collect_metadata(root, output, state):
    target = output / "metadata"
    if target.is_symlink():
        raise ValueError("METADATA_OUTPUT_SYMLINK")
    if not target.exists():
        target.mkdir(mode=0o700)
    copied = []
    for name in OUTPUTS:
        original = root / name
        if not original.exists():
            continue
        actual = copy_original(original, target / name)
        copied.append({"path": "metadata/" + name, "original_relative_path": name, **actual})
        state["retained_outputs"] = copied
    return copied


def prepare_metadata(run, root, output, stage_before, state, check_clock, job_deadline):
    check_clock()
    if job_deadline - time.monotonic() < 84:
        raise TimeoutError("INSUFFICIENT_BUDGET_BEFORE_METADATA")
    here = Path(__file__).resolve(strict=True).parent
    declaration = run["metadata_stage"]
    if (declaration.get("schema") != "hepta.belief28.original-freezer-stage.v2"
            or declaration.get("generated_output_names") != list(OUTPUTS)
            or declaration.get("maximum_freezer_invocations") != 1):
        raise ValueError("EXACT_ORIGINAL_METADATA_STAGE")
    command = {
        "schema": "hepta.completion-supervisor-command.v1",
        "argv": [sys.executable, "-I", "-B", str(here / "actions_child.py"),
                 "--mode", "metadata", "--entry", str(root / "freeze_qualification.py"),
                 "--draft-sha256", declaration["draft"]["sha256"],
                 "--root-review-sha256", declaration["root_review"]["sha256"]],
        "stdout": str(output / "metadata.stdout.log"),
        "stderr": str(output / "metadata.stderr.log"), "deadline_seconds": 10.0,
    }
    state.update(role="metadata_only_zero_scientific_calls", command=command,
                 launch_attempted=True, process_created=None,
                 scientific_calls=0, combined_tree_started_monotonic=time.monotonic())
    result = supervisor.supervise(command)
    state["supervision"] = result
    state["seconds_including_cleanup"] = (
        time.monotonic() - state["combined_tree_started_monotonic"])
    leader = result.get("scientific_leader_pid")
    if type(leader) is int and leader > 0:
        state["process_created"] = True
    state["complete_tree_quiescent"] = result.get("complete_tree_quiescent") is True
    if not state["complete_tree_quiescent"]:
        raise RuntimeError("METADATA_TREE_NOT_QUIESCENT")
    collect_metadata(root, output, state)
    if (result.get("passed") is not True or result.get("scientific_exit_code") != 0
            or state["seconds_including_cleanup"] > 15):
        raise RuntimeError("ORIGINAL_METADATA_FREEZER_FAILED")
    after = stage_snapshot(root, declaration, False)
    if after != stage_before:
        raise ValueError("SOURCE_STAGE_CHANGED_DURING_METADATA")
    if len(state.get("retained_outputs", [])) != 4:
        raise ValueError("FOUR_ORIGINAL_METADATA_OUTPUTS_REQUIRED")
    if identity(root / "SOURCE_FREEZE_V2.json") != run["science"]["freeze"]:
        raise ValueError("ACTUAL_FREEZE_DIFFERS_FROM_PREDECLARED_BYTES")
    author = json.loads(bounded_read(root / "AUTHOR_STATIC_REVIEW_V2.json"))
    required = {"source_files": 43, "ast_files": 25, "update_call_sites": 1,
                "candidate_imports": 0, "fixture_constructions": 0,
                "update_calls": 0, "integer_reference_evaluations": 0}
    if author.get("status") != "PASS_AUTHOR_AST_IDENTITY_ONLY" or any(
            author.get(key) != expected for key, expected in required.items()):
        raise ValueError("ORIGINAL_AUTHOR_METADATA_GATES")
    locations = json.loads(bounded_read(root / "SOURCE_LOCATIONS_V2.json"))
    if (locations.get("schema") != "hepta.source-locations.v2"
            or locations.get("source_root") != "." or locations.get("all_paths_relative") is not True):
        raise ValueError("ORIGINAL_PORTABLE_LOCATIONS")
    candidate = json.loads(bounded_read(root / "QUALIFICATION_CANDIDATE_V2.json"))
    if (candidate.get("schema") != "hepta.exact-finite-belief.qualification-candidate.v2"
            or candidate.get("status") != "SOURCE_ONLY_NOT_EXECUTED"
            or candidate.get("actual_update_calls") != 0
            or candidate.get("fixed_cases") != 28 or candidate.get("future_update_calls") != 28
            or candidate.get("future_integer_reference_cases") != 8):
        raise ValueError("ORIGINAL_AUTHOR_CANDIDATE")
    for key, name in (("freeze", OUTPUTS[0]), ("locations", OUTPUTS[1]),
                      ("author_static_review", OUTPUTS[2])):
        if candidate[key] != {"relative_path": name, **identity(root / name)}:
            raise ValueError("ORIGINAL_AUTHOR_CANDIDATE_LINK")
    state["generated_originals_before_science"] = {name: identity(root / name) for name in OUTPUTS}
    state["passed"] = True
    state["science_authorization_from_metadata"] = False
    check_clock()
    return state
