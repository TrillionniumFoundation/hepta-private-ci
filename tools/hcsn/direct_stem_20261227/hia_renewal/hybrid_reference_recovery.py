"""Recover the failed serial semantic object from its original immutable evidence."""
import argparse
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import time
import zipfile

from .native_renewal import durable_json, require
from .semantic_storage import encoded, read_trace, write_trace
from .state_router_native_support import source_package

OLD_SOURCE = "a2f3700444d108bf8695edfcc5173deef398cb1c"
ARCHIVE_SHA = "c495e1ce41cff877d5e0c4e21c4b13f1966a6847e6b04b8b5cb264243c4b9f66"
ARCHIVE_BYTES = 1769975
CASE = "registered-v1/runs/00_integer_reference_serial/"
EVENT_SHA = "c53f2a4422e31fb5616a3b98430ab5e846aa1ee37fe464296b23b1e4de516694"
STORAGE_CHANGED = {
    "tools/hcsn/direct_stem_20261227/hia_renewal/state_router_native_support.py",
    "tools/hcsn/direct_stem_20261227/hia_renewal/run_state_router_native_suite.py",
}


def archive_files(path):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size == ARCHIVE_BYTES, "original archive size or identity")
        data = handle.read(ARCHIVE_BYTES+1)
        after = os.fstat(handle.fileno())
        current = path.stat(follow_symlinks=False)
        identify = lambda item:(item.st_dev,item.st_ino,item.st_nlink,item.st_size,item.st_mtime_ns)
        require(identify(before) == identify(after) == identify(current), "original archive changed")
    require(len(data) == ARCHIVE_BYTES and hashlib.sha256(data).hexdigest() == ARCHIVE_SHA,
            "original archive SHA")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        require(len(entries) == 54 and len({item.filename for item in entries}) == 54
                and sum(item.file_size for item in entries) <= 64*1024*1024
                and all(not item.is_dir() and item.file_size <= 32*1024*1024 for item in entries),
                "frozen archive inventory bound")
        files = {item.filename:archive.read(item) for item in entries}
    require(len(files["MANIFEST.json"]) <= 1024*1024, "original inventory control bound")
    manifest = json.loads(files["MANIFEST.json"])
    require(set(files) == set(manifest["files"])|{"MANIFEST.json"}, "original member inventory")
    for name, item in manifest["files"].items():
        require(len(files[name]) == item["bytes"]
                and hashlib.sha256(files[name]).hexdigest() == item["sha256"], "original member bytes")
    return files


def json_control(files, name):
    require(len(files[name]) <= 1024*1024, "original control size")
    return json.loads(files[name])


def event_records(raw, expected):
    require(expected["durable_records"] == 3291 and expected["durable_bytes"] == len(raw) == 6092266
            and expected["durable_prefix_sha256"] == EVENT_SHA, "original failed event binding")
    digest, previous, count, size = hashlib.sha256(), "0"*64, 0, 0
    records = []
    stream = io.BytesIO(raw)
    while True:
        line = stream.readline(128*1024+1)
        if not line:
            break
        require(len(line) <= 128*1024 and count+1 <= expected["durable_records"]
                and size+len(line) <= expected["durable_bytes"], "frozen event read bound")
        record = json.loads(line)
        require(encoded(record) == line and record["sequence"] == count
                and record["previous_sha256"] == previous, "original canonical event chain")
        records.append(record)
        digest.update(line)
        previous = hashlib.sha256(line).hexdigest()
        count, size = count+1, size+len(line)
    require(count == 3291 and digest.hexdigest() == EVENT_SHA and previous == expected["last_sha256"],
            "complete original event readback")
    return records


def without_owner(snapshot):
    return {key:value for key,value in snapshot.items() if key != "owner_label"}


def project(records):
    entries = []
    for record in records:
        kind, data = record["kind"], record["data"]
        if kind == "aggregate_probe":
            value = dict(scheduler=data["scheduler"], unit=data["unit"], first=data["first"],
                second=data["second"], pending_parameters=data["pending"]["staged"]["parameters"],
                preserved=data["same_pending_object"], backend_invocations=0)
        elif kind == "version":
            value = data
        elif kind == "initial_owner":
            kind, value = "initial", dict(contract=data["contract"], snapshot=without_owner(data["snapshot"]))
        elif kind == "stage_returned":
            kind, value = "stage", dict(index=data["index"], verdict=data["verdict"], after=without_owner(data["after"]))
        elif kind == "prestate_tracking":
            value = data
        elif kind == "transition_returned":
            kind, value = "transition", dict(data)
            value["blocks"] = [dict(cell=b["cell"], worker=b["worker"],
                probability_word=b["probability"]["word"], mixed_state=b["mixed_state"], result=b["result"])
                for b in data["blocks"]]
        elif kind == "terminal_tracking":
            kind, value = "terminal", dict(snapshot=without_owner(data["snapshot"]), result=data["result"])
        else:
            continue
        entries.append(dict(kind=kind,data=value))
    return dict(schema="hepta.hcsn.state-router.semantic-trace.v1", entries=entries,
        excluded_metadata=["fresh owner label","host/process/path","all measured timing intervals"],
        raw_metadata_retained=True)

def recover_payload(bundle, current_root):
    files = archive_files(bundle)
    suite = json_control(files, "registered-v1/SUITE_FAILURE.json")
    failure = json_control(files, CASE+"FAILURE.json")
    manifest = json_control(files, "source/FROZEN_SOURCE.json")
    require(suite["source_commit"] == failure["source_commit"] == manifest["source_commit"] == OLD_SOURCE,
            "original scientific source identity")
    require(len(manifest["files"]) == 35, "original source inventory count")
    unchanged, storage = {}, {}
    for name, item in manifest["files"].items():
        old = files["source/"+name]
        require(len(old) == item["bytes"] and hashlib.sha256(old).hexdigest() == item["sha256"],
                "original source bytes: "+name)
        path = Path(current_root)/name
        with path.open("rb") as handle:
            current = handle.read(1024*1024+1)
        require(len(current) <= 1024*1024, "current source size")
        if name in STORAGE_CHANGED:
            storage[name] = dict(old_sha256=item["sha256"],
                                 current_sha256=hashlib.sha256(current).hexdigest())
        else:
            require(current == old, "scientific source changed: "+name)
            unchanged[name] = item
    require(set(storage) == STORAGE_CHANGED, "exact original storage-only changed file set")
    require(suite["passed"] is False and failure["passed"] is False and
            len(suite["processes"]) == len(suite["attempted_cases"]) == 1
            and suite["processes"][0]["returncode"] == 1
            and suite["unattempted_cases"] == [["integer_reference","atomic_batch",False],
                ["native","serial",False],["native","atomic_batch",False],["native","atomic_batch",True]],
            "original failed suite and unattempted case order")
    require(all(name not in files for name in ("registered-v1/SUITE.json",CASE+"QUALIFICATION.json",
                                               CASE+"SEMANTIC.json")),
            "original failed successful-publication files remain absent")
    require(failure["exception"]["message"] == "control exceeds one MiB; original failure remains non-success"
            and failure["retention_errors"] == [] and not failure["native_returns"]
            and not any(name.endswith("NATIVE_RETURNS.jsonl") for name in files),
            "original capacity failure and zero native calls")
    owner, observed = failure["actual_owner"], failure["observed"]
    require(owner["transition"] == 256 and owner["active"]["generation"] == 64
         and owner["staged"] is None and not owner["poisoned"], "actual completed state is preserved")
    require(observed["transition_attempts"] == observed["transitions_returned"] == 256
         and observed["integer_check_attempts"] == observed["integer_checks_returned"] == 256
         and observed["independently_checked_blocks"] == 256
         and failure["workers"][0]["completed_pair_scalar_calls"] == 512
         and failure["fixed_point"]["metrics"]["local_evaluations_in_returned_picard_outputs"] == 1024,
         "actual work denominators")
    records = event_records(files[CASE+"EVENTS.jsonl"], failure["events"])
    counts = Counter(record["kind"] for record in records)
    require(counts["fixed_point_picard_request"] == counts["fixed_point_picard_returned"] == 256
         and counts["fixed_point_residual_request"] == counts["fixed_point_residual_returned"] == 8
         and counts["version"] == 65 and counts["stage_returned"] == 64
         and counts["terminal_tracking"] == counts["failed"] == counts["terminal"] == 1,
         "retained factor and terminal counts")
    by_kind = {kind:[r["data"] for r in records if r["kind"] == kind] for kind in counts}
    require(records[-1]["kind"] == "terminal" and records[-1]["data"]["outcome"] == "failed",
         "journal records failure rather than success")
    initial = by_kind["initial_owner"][0]
    states, functions, updates = [initial["snapshot"]["state"]], [], [0]*4
    required = ("prestate_tracking","transition_request","worker_request","worker_returned",
                "transition_returned","independent_block_request","independent_block_returned",
                "independent_integer_request","independent_integer_returned","poststate_diagnostic")
    require(all(counts[name] == 256 for name in required), "one complete retained record per transition")
    for k, transition in enumerate(by_kind["transition_returned"]):
        cell = k % 4
        block = transition["blocks"][0]
        functions.append(transition["logical"])
        value_age = [min(k,(k+r)%3) for r in range(8)]
        feature_age = [min(k,(k+2*r+1)%3) for r in range(8)]
        parameter_age = min(k,(2*k+1)%3)
        require(transition["index"] == k and transition["updated_cells"] == [cell]
             and transition["parameter_transition"] == k-parameter_age
             and transition["executed"] == functions[k-parameter_age]
             and transition["prestate"] == states[k], "retained logical and state clock")
        require(transition["value_indices"] == [k-a for a in value_age]
             and transition["feature_indices"] == [k-a for a in feature_age]
             and transition["value_state"] == [states[k-value_age[r]][r] for r in range(8)]
             and transition["feature_state"] == [states[k-feature_age[r]][r] for r in range(8)],
             "retained separate old vectors")
        returned = by_kind["worker_returned"][k]["returned"]
        expected = by_kind["independent_integer_returned"][k]["result"]
        require(block["cell"] == cell and block["worker"] == 0 and block["result"] == returned == expected
             and transition["next_state"][2*cell:2*cell+2] == expected
             and all(transition["next_state"][r] == states[k][r] for r in range(8) if r//2 != cell),
             "retained backend, independent expected and atomic publication values")
        checked = by_kind["independent_block_returned"][k]
        require(all(checked["checks"].values()) and checked["exact_expected"] == expected
             and checked["mixed"] == block["mixed_state"]
             and checked["independent"]["probability"]["word"] == block["probability"]["word"]
             and Fraction(checked["physical_error_upper"]) <= Fraction(5,4*2**24),
             "retained independent gates")
        tracking = by_kind["prestate_tracking"][k]["tracking"]
        require(tracking["index"] == k and tracking["interval_readback_consistent"]
             and Fraction(tracking["error_upper"]) <= Fraction(tracking["theoretical_envelope"])+
                 2*Fraction(tracking["residual_radius"]), "retained finite interval gate")
        states.append(transition["next_state"])
        updates[cell] += 1
    terminal = by_kind["terminal_tracking"][0]
    require(updates == [64]*4 and terminal["snapshot"]["state"] == states[-1] == owner["state"]
         and terminal["snapshot"]["transition"] == 256 and terminal["result"]["terminal_target_pass"]
         and Fraction(terminal["result"]["error_upper"]) <= Fraction(1,16)
         and Fraction(terminal["result"]["theoretical_envelope"]) <= Fraction(1,16),
         "recorded terminal observations; original run still failed publication")
    for endpoint in by_kind["fixed_point_endpoint"]:
        name = endpoint["name"]
        requests = [x for x in by_kind["fixed_point_picard_request"] if x["endpoint"] == name]
        returned = [x for x in by_kind["fixed_point_picard_returned"] if x["endpoint"] == name]
        require(len(requests) == len(returned) == 128, "fixed Picard denominator")
        state = [2**23]*8
        for iteration, (request, result) in enumerate(zip(requests, returned)):
            require(request["iteration"] == result["iteration"] == iteration and request["state"] == state
                 and result["result"]["local_integer_evaluations"] == 4, "fixed Picard request/return chain")
            state = [word for pair in result["result"]["words"] for word in pair]
        box = next(x for x in by_kind["fixed_point_enclosure"] if x["endpoint"] == name)
        require(box["center_words"] == state and box["steps"] == 128
             and Fraction(box["radius"]) <= Fraction(1,65536), "retained fixed-point enclosure")
    payload = project(records)
    raw = encoded(payload)
    meta = json_control(files, "postrun-audit/RECONSTRUCTED_SEMANTIC_META.json")
    require(len(raw) == meta["uncompressed_bytes"] == 1111113
            and len(payload["entries"]) == meta["entries"] == 644
            and hashlib.sha256(raw).hexdigest() == meta["uncompressed_sha256"],
            "every recovered semantic value matches original projection identity")
    with gzip.GzipFile(fileobj=io.BytesIO(files["postrun-audit/RECONSTRUCTED_SEMANTIC.json.gz"])) as handle:
        diagnostic = handle.read(len(raw)+1)
    require(raw == diagnostic and payload == json.loads(diagnostic),
            "whole original diagnostic and independently recovered semantic object agree")
    plan = json_control(files, CASE+"PLAN.json")
    summary = dict(original_source_commit=OLD_SOURCE, original_archive_sha256=ARCHIVE_SHA,
        original_event_sha256=EVENT_SHA, original_owner_label=plan["actual_owner_label"],
        original_suite_passed=False, original_case_passed=False, original_native_calls=0,
        original_fixed_point_host_local_evaluations=1024,
        original_reference_backend_host_local_evaluations=256,
        original_independent_expected_host_local_evaluations=256,
        original_host_local_evaluations_in_counted_functions=1536,
        original_semantic_entries=len(payload["entries"]), original_semantic_bytes=len(raw),
        original_semantic_sha256=hashlib.sha256(raw).hexdigest(), original_event_kind_counts=dict(counts),
        unchanged_original_source_files=unchanged, changed_storage_source_files=storage,
        actual_original_terminal_state=owner["state"], recorded_original_terminal=terminal["result"],
        original_failure_rewritten=False, posthoc_storage_recovery=True,
        new_Cell_evaluations=0, new_exponential_evaluations=0, native_FFI_calls=0)
    return payload, summary


def recover(output, bundle, commit):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[4]
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    sources = source_package(root, commit)
    payload, summary = recover_payload(bundle, root)
    publication = write_trace(output, payload)
    recovered, _ = read_trace(output/"SEMANTIC.json")
    require(recovered == payload, "all recovered semantic values retained")
    require(source_package(root, commit) == sources, "recovery source changed")
    report = dict(schema="hepta.hcsn.state-router.posthoc-reference-recovery.v1",
        storage_recovered=True, recovered_passing_qualification=False,
        recovery_source_commit=commit, sources=sources, semantic_trace=publication, **summary,
        complete_recovery_wall_ns=time.perf_counter_ns()-started,
        recovery_process_cpu_ns=time.process_time_ns()-cpu)
    durable_json(output/"RECOVERY.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--failed-bundle", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    result = recover(args.output, args.failed_bundle, args.source_commit)
    print(json.dumps(dict(storage_recovered=result["storage_recovered"],
        original_suite_passed=False, recovered_passing_qualification=False,
        original_semantic_entries=result["original_semantic_entries"],
        original_semantic_sha256=result["original_semantic_sha256"],
        new_Cell_evaluations=0, native_FFI_calls=0), sort_keys=True))
