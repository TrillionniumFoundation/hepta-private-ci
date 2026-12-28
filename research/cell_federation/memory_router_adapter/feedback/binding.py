"""Bind the finite feedback caller, prior originals, and actual compiled API."""
import io
from pathlib import Path
import sys
import zipfile

from . import fixtures, gain
from ..io_bound import MAX_BINARY, MAX_CONTROL, read_bounded
from ..records import decoded, digest, require
from ..run_model_controls import frozen_inputs

OLD_SOURCE_SHA = "9eeaafc786fb2236c81fb3f83d0cca6589bc544b7a389ecbdf794b40434426e6"
QUERY_RESULT_SHA = "2ec9dcaaa1ad7fbcb915d592e69c1093c62bbc5946153720f8e68d0e004db13f"
QUERY_ARCHIVE_SHA = "43bc7ca21da0ee67d27ab4ed8c5f1eed0bddfb7e086a5409cf05cd5ce14828e6"
QUERY_ARCHIVE_BYTES = 7181757
QUERY_ARCHIVE = "research/cell_federation/memory_router_adapter/evidence/query-epochs-v1/EVIDENCE.zip"
FORBIDDEN_IMPORTS = ("torch", "tools.hcsn.direct_stem_20261227.upstream",
                     "risk_budget_ledger", "sequential_utility")


def load_manifest(path, expected):
    raw = read_bounded(Path(path), MAX_CONTROL)
    require(digest(raw) == expected, "feedback_source_manifest_digest")
    value = decoded(raw)
    require(value["schema"] == "hepta.memory-feedback.sources.v1"
            and 88 < len(value["sources"]) <= 160
            and value["dynamic_loads_for_review"] == []
            and tuple(value["forbidden_runtime_import_roots"]) == FORBIDDEN_IMPORTS,
            "feedback_frozen_source_scope")
    names = set()
    for item in value["sources"]:
        relative = Path(item["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and item["path"] not in names, "unique_relative_frozen_source")
        names.add(item["path"])
    return value


def previous_query(repository, manifest):
    path = repository/QUERY_ARCHIVE
    raw = read_bounded(path, MAX_BINARY)
    require(len(raw) == QUERY_ARCHIVE_BYTES and digest(raw) == QUERY_ARCHIVE_SHA,
            "original_query_archive_unchanged")
    mapping = decoded(read_bounded(Path(__file__).with_name("SOURCE_MAP_V1.json"), 65536))
    binding = mapping["original_local_profile"]
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())) == 1441,
                "original_query_archive_inventory")
        def member(name):
            info = archive.getinfo(name)
            require(not info.is_dir() and 0 <= info.file_size <= MAX_CONTROL,
                    "bounded_original_query_member")
            content = archive.read(name)
            require(len(content) == info.file_size, "complete_original_query_member")
            return content
        old_raw = member("frozen-plan-v2/SOURCES.json")
        result_raw = member("actual-run/cases/RESULT.json")
        case_raw = member("actual-run/cases/Q01.json")
        stream_raw = member("actual-run/cases/Q01/EVENTS.jsonl")
    require(digest(old_raw) == OLD_SOURCE_SHA, "original_88_source_manifest")
    old = decoded(old_raw)
    require(old["source_commit"] == "1578300197a706fdb576fb3265b805c89af70e90"
            and len(old["sources"]) == 88, "original_query_source_scope")
    current = {item["path"]:item for item in manifest["sources"]}
    require(all(current.get(item["path"]) == item for item in old["sources"]),
            "no_original_query_source_change")
    result = decoded(result_raw)
    require(digest(result_raw) == QUERY_RESULT_SHA and result["status"] == "passed"
            and len(result["cases"]) == 9 and not result["not_attempted"]
            and all(row["passed"] for row in result["cases"])
            and result["original_first_suite_status"] == "failed",
            "prior_query_result_and_prior_failure_status_preserved")
    require(len(case_raw) == binding["case_result"]["bytes"]
            and digest(case_raw) == binding["case_result"]["sha256"],
            "original_q01_case_bytes")
    require(len(stream_raw) == binding["stream"]["bytes"]
            and digest(stream_raw) == binding["stream"]["sha256"], "original_q01_stream_bytes")
    lines = stream_raw.splitlines(keepends=True)
    require(len(lines) == binding["stream"]["records"], "original_q01_stream_records")
    rows = []
    for item, expected in zip(binding["retained_requests"], gain.LOCAL_COEFFICIENTS, strict=True):
        sequence = item["original_event_sequence"]
        record = decoded(lines[sequence], 65536)
        require(record["sequence"] == sequence and record["event"] == "host_pair_request"
                and record["data"]["coefficients"] == item["coefficients"]
                and tuple(item["coefficients"]) == expected,
                "actual_retained_local_coefficients")
        rows.append(dict(sequence=sequence, coefficients=expected))
    return dict(archive_sha256=QUERY_ARCHIVE_SHA, archive_bytes=len(raw),
        old_source_manifest_sha256=OLD_SOURCE_SHA, prior_query_result_sha256=QUERY_RESULT_SHA,
        prior_query_status="passed", original_first_suite_status="failed",
        retained_coefficients=rows, archive_readback_only=True,
        new_memory_or_cell_evaluations=0)


def frozen(repository, manifest, compiled_build):
    require(sys.flags.optimize == 0, "feedback_assertion_guards_must_be_enabled")
    plan = fixtures.protocol()
    require(plan["proof_binding"]["commit"] == "14ab87540bd9979d4dd034c1bdb0c30ae9f29d1b",
            "feedback_reviewed_proof_identity")
    original = previous_query(repository, manifest)
    current = frozen_inputs(repository, manifest, Path(compiled_build))
    return dict(core=current, original_query=original,
                protocol_sha256=fixtures.PROTOCOL_SHA256,
                unchanged_inner_query_profile=True, new_live_feedback_owner=False)


def loaded_sources(repository, manifest):
    require(not any(name == root or name.startswith(root+".")
        for name in tuple(sys.modules) for root in FORBIDDEN_IMPORTS),
        "feedback_forbidden_or_unregistered_runtime_import")
    expected = {item["path"]:item for item in manifest["sources"]}
    loaded = {}
    for name, module in tuple(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if filename is None:
            continue
        path = Path(filename).absolute()
        try:
            relative = str(path.relative_to(repository))
        except ValueError:
            relative = None
        if relative is not None:
            require(relative in expected, "feedback_project_import_not_frozen:"+relative)
            raw = read_bounded(path, MAX_CONTROL)
            require(len(raw) == expected[relative]["bytes"]
                    and digest(raw) == expected[relative]["sha256"],
                    "feedback_loaded_source_changed")
            loaded[name] = dict(path=str(path), sha256=digest(raw))
        elif name.startswith(("research.cell_federation.", "tools.hcsn.")):
            raise ValueError("feedback_project_import_outside_repository:"+name)
    return loaded
