"""Whole-source, actual compiled binary and unchanged predecessor bindings."""
import io
from pathlib import Path
import sys
import zipfile

from .binding import previous_query
from ..epoch_control_binding import loaded_sources as loaded_with_risk
from ..io_bound import MAX_BINARY, MAX_CONTROL, read_bounded
from ..records import decoded, digest, require
from ..run_model_controls import frozen_inputs

PROTOCOL_SHA = "c26400470e34f3c33281574c631dec8b24413a973dd690750824dd6495695e84"
RISK_INPUT_SHA = "b4283772da2e5edf99be09960b37da69f8a37e714715e5af6d561620a74621c0"
KERNEL_MANIFEST_SHA = "ec49b3d9c4b559344e6487a85ce3bb7753ef858d551958877d4b8bf7fb8217bd"
KERNEL_ARCHIVE_SHA = "e56a4860396eeecd734c4a9182ba8fa6e0c9e507fdf28cf2a26db690ec3ef425"
KERNEL_RESULT_SHA = "c29f1464c4e0536209d831c606b87617a21e9d46f9ce8483f1be3772997cd5f3"
RISK_PINS = (
    ("risk_budget_ledger.py", "de29fcd583cce4622fb073267f74531c766c5ab6d40ee850b950df7dd98de566"),
    ("sequential_utility.py", "9c0999b172030505562fb9d05f81bedd511e35970d2e7f4f6fdd40ce13a9d573"),
)


def plan():
    raw = read_bounded(Path(__file__).with_name("OWNER_PROTOCOL_V1.json"), 65536)
    require(digest(raw) == PROTOCOL_SHA, "live_feedback_frozen_four_case_protocol")
    value = decoded(raw)
    require(value["schema"] == "hepta.memory-feedback.live-owner-protocol.v1"
            and [case["id"] for case in value["cases"]] == ["L01", "L02", "L03", "L04"],
            "live_feedback_exact_case_order")
    return value


def risk_input():
    raw = read_bounded(Path(__file__).with_name("OWNER_RISK_INPUT_V1.json"), 65536)
    require(digest(raw) == RISK_INPUT_SHA, "live_feedback_actual_existing_risk_input")
    return decoded(raw)


def load_manifest(path, expected):
    raw = read_bounded(Path(path), MAX_CONTROL)
    require(digest(raw) == expected, "live_feedback_source_manifest_digest")
    value = decoded(raw)
    require(value["schema"] == "hepta.memory-feedback.live-owner-source.v1"
            and 119 < len(value["sources"]) <= 160
            and value["dynamic_loads_for_review"] == []
            and value["forbidden_runtime_import_roots"] == [
                "torch", "tools.hcsn.direct_stem_20261227.upstream"],
            "live_feedback_complete_finite_source_closure")
    names = set()
    for item in value["sources"]:
        relative = Path(item["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and item["path"] not in names, "live_feedback_unique_relative_source")
        names.add(item["path"])
    prior = read_bounded(Path(value["original_source_manifest"]), MAX_CONTROL)
    require(digest(prior) == KERNEL_MANIFEST_SHA, "live_feedback_original_102_manifest")
    original = decoded(prior)
    current = {item["path"]:item for item in value["sources"]}
    require(len(original["sources"]) == 102 and all(
        current.get(item["path"]) == item for item in original["sources"]),
        "live_feedback_no_original_102_source_changed")
    return value


def kernel_original(repository):
    path = repository/"research/cell_federation/memory_router_adapter/evidence/feedback-kernel-v1/EVIDENCE.zip"
    raw = read_bounded(path, MAX_BINARY)
    require(len(raw) == 11033001 and digest(raw) == KERNEL_ARCHIVE_SHA,
            "live_feedback_original_kernel_archive_bytes")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())) == 227,
                "live_feedback_original_kernel_inventory")
        item = archive.getinfo("actual-run/cases/RESULT.json")
        require(not item.is_dir() and item.file_size == 190053, "live_feedback_original_kernel_result_size")
        result_raw = archive.read(item)
    require(digest(result_raw) == KERNEL_RESULT_SHA, "live_feedback_original_kernel_result_digest")
    result = decoded(result_raw)
    require(result["status"] == "passed" and len(result["cases"]) == 8
            and not result["not_attempted"] and not result["errors"]
            and result["live_feedback_owner_present"] is False,
            "live_feedback_kernel_not_reclassified_as_live_owner")
    return dict(archive=str(path), archive_sha256=KERNEL_ARCHIVE_SHA,
        result_sha256=KERNEL_RESULT_SHA, original_kernel_status="passed",
        original_kernel_live_owner=False, new_model_or_control_replays=0)


def frozen(repository, manifest, compiled_build, risk_source):
    require(sys.flags.optimize == 0, "live_feedback_guards_require_optimize_zero")
    core = frozen_inputs(repository, manifest, Path(compiled_build))
    original = kernel_original(repository)
    query = previous_query(repository, manifest)
    root = Path(risk_source)
    require(root.is_absolute() and str(root) == manifest["risk_source_directory"],
            "live_feedback_exact_risk_import_root")
    require(len(manifest["risk_sources"]) == 2, "live_feedback_two_pinned_risk_modules")
    sources = []
    for item, (name, expected) in zip(manifest["risk_sources"], RISK_PINS, strict=True):
        path = root/name
        raw = read_bounded(path, 65536)
        require(Path(item["path"]).name == name and item["sha256"] == expected
                and len(raw) == item["bytes"] and digest(raw) == expected,
                "live_feedback_actual_risk_source_bytes")
        sources.append(dict(path=str(path), sha256=expected, bytes=len(raw)))
    risk = risk_input()
    actual = read_bounded(Path(risk["path"]), MAX_BINARY)
    require(len(actual) == risk["bytes"] and digest(actual) == risk["sha256_before"],
            "live_feedback_existing_risk_database_changed")
    return dict(core=core, original_kernel=original, original_query=query,
        protocol_sha256=PROTOCOL_SHA, risk_sources=sources,
        existing_risk_file=dict(path=risk["path"], bytes=len(actual), sha256=digest(actual)),
        risk_input_sha256=RISK_INPUT_SHA, new_statistical_reservations=0)


def loaded_sources(repository, manifest, risk_source):
    return loaded_with_risk(repository, manifest, risk_source)
