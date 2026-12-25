"""Byte-only preservation of one already-failed provider run; no scientific execution."""
import argparse
import hashlib
import io
import json
import lzma
import math
import os
from pathlib import Path
import re
import resource
import shutil
import stat
import sys
import tarfile
import time

START = time.monotonic_ns()
CPU_START = time.process_time_ns()


def need(ok, code):
    if not ok:
        raise ValueError(code)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True) + "\n").encode("ascii")


def identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data,
                        usedforsecurity=False).hexdigest()


class Bytes:
    def __init__(self):
        self.counts, self.identities, self.written = {}, {}, {}
        self.total_written = 0
        self.root, self.caps = None, None

    def check(self, final=False):
        if self.caps is not None:
            need(time.monotonic_ns() - START < self.caps["cooperative_seconds"] * 10**9,
                 "byte_job_wall_cap")
            base = self.root if self.root.exists() else self.root.parent
            need(shutil.disk_usage(base).free >= self.caps["keep_free_bytes"], "keep_free_space")
            if final:
                seen, total = set(), 0
                for path in self.root.rglob("*"):
                    info = path.lstat()
                    need(not stat.S_ISLNK(info.st_mode), "owned_output_symlink")
                    if stat.S_ISREG(info.st_mode):
                        need(info.st_nlink == 1 and info.st_size <= self.caps["single_file_bytes"],
                             "owned_regular_single_link")
                        total += info.st_size
                        seen.add(path.relative_to(self.root).as_posix())
                    else:
                        need(stat.S_ISDIR(info.st_mode), "owned_output_type")
                need(seen == set(self.written) and total == self.total_written
                     and total <= self.caps["total_output_bytes"], "final_owned_output_sweep")

    def read(self, path, expected=None, cap=65536, role="metadata"):
        self.check()
        path = Path(path)
        need(path.is_absolute() and path.resolve(strict=True) == path, "real_regular_input")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(stream.fileno())
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap, "bounded_input")
            data = stream.read(cap + 1)
            self.counts[role] = self.counts.get(role, 0) + len(data)
            need(len(data) == before.st_size and identity(os.fstat(stream.fileno())) == identity(before),
                 "complete_stable_input")
        need(identity(path.lstat()) == identity(before), "stable_input_path")
        previous = self.identities.setdefault(str(path), identity(before))
        need(previous == identity(before), "original_identity_unchanged")
        if expected is not None:
            need(pin(data) == expected, "complete_input_SHA")
        return data

    def write(self, name, data):
        self.check()
        need(type(name) is str and re.fullmatch("[A-Za-z0-9_./-]+", name)
             and not name.startswith("/") and all(x not in ("", ".", "..") for x in name.split("/")),
             "owned_relative_name")
        need(len(data) <= self.caps["single_file_bytes"] and
             self.total_written + len(data) <= self.caps["total_output_bytes"], "owned_output_cap")
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        actual = self.read(target, pin(data), len(data), "written_readback")
        need(actual == data, "written_bytes_equal")
        row = {**pin(data), "git_blob": blob(data)}
        self.written[name] = row
        self.total_written += len(data)
        return row


def admit_source(state, root, expected):
    raw = state.read(root / "SOURCE_FREEZE.json")
    need(hashlib.sha256(raw).hexdigest() == expected, "source_freeze_SHA")
    freeze = json.loads(raw)
    need(freeze["schema"] == "hepta.ba1f.byte-pack-source.freeze.v1", "source_freeze_schema")
    actual = set()
    for base, dirs, names in os.walk(root, followlinks=False):
        for name in dirs:
            need(not Path(base, name).is_symlink(), "source_directory_link")
        for name in names:
            actual.add(Path(base, name).relative_to(root).as_posix())
    need(actual == set(freeze["files"]) | {"SOURCE_FREEZE.json"}, "complete_frozen_source_inventory")
    for name, expected_pin in freeze["files"].items():
        need(not name.startswith("/") and all(x not in ("", ".", "..") for x in name.split("/")),
             "source_relative_name")
        state.read(root / name, expected_pin, 65536, "source")
    return freeze


def public_control(state, path, expected_sha, expected_job):
    raw = state.read(path, cap=32768, role="public_control")
    need(hashlib.sha256(raw).hexdigest() == expected_sha, "actual_public_control_SHA")
    value = json.loads(raw)
    need(type(value) is dict and value.get("provider_job_id") == expected_job,
         "actual_public_control_provider")
    need("scientific_success" not in value or value["scientific_success"] is False,
         "public_control_preserves_scientific_failure")
    forbidden = re.compile(r"credential|authorization|cookie|bearer|session|endpoint|secret|ledger|api.?key", re.I)
    def walk(item):
        if type(item) is dict:
            for key, child in item.items():
                need(not forbidden.search(key) and key not in
                     ("args", "argv", "command", "env", "request", "stdin", "text", "bytes_hex", "data_base64"),
                     "public_projection_only")
                walk(child)
        elif type(item) is list:
            for child in item:
                walk(child)
        elif type(item) is str:
            need(len(item) <= 1024 and "://" not in item and ".private" not in item
                 and not forbidden.search(item), "public_control_scalar")
        else:
            need(item is None or type(item) in (bool, int, float), "public_JSON_scalar")
            need(type(item) is not float or math.isfinite(item), "finite_public_number")
    walk(value)
    return raw

def original_inventory(root, expected):
    actual = set()
    for base, directories, names in os.walk(root, followlinks=False):
        for name in directories:
            need(not Path(base, name).is_symlink(), "original_directory_link")
        for name in names:
            path = Path(base, name)
            need(stat.S_ISREG(path.lstat().st_mode) and not path.is_symlink(), "original_regular_file")
            actual.add(path.relative_to(root).as_posix())
        need(len(actual) <= 326, "original_count_bound")
    need(actual == set(expected), "all_326_originals_exact_inventory")


def bounded_xz(state, raw, caps):
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=caps["lzma_memory_bytes"])
    chunks, position, total = [], 0, 0
    while not decoder.eof:
        state.check()
        if decoder.needs_input:
            need(position < len(raw), "complete_XZ_input")
            data = raw[position:position + 65536]
            position += len(data)
        else:
            data = b""
        block = decoder.decompress(data, max_length=65536)
        need(block or data or decoder.eof, "XZ_progress")
        total += len(block)
        need(total <= caps["tar_expanded_bytes"], "bounded_expanded_TAR")
        chunks.append(block)
    need(position == len(raw) and decoder.unused_data == b"", "one_complete_XZ_stream")
    state.counts["decompressed_TAR_bytes"] = total
    return b"".join(chunks)


def verify_members(state, raw, binding):
    tape = bounded_xz(state, raw, binding["caps"])
    root, expected = Path(binding["expanded_root"]), binding["originals"]
    original_inventory(root, expected)
    seen, checks, last_end, total = set(), [], 0, 0
    with tarfile.open(fileobj=io.BytesIO(tape), mode="r:") as archive:
        for member in archive:
            state.check()
            name = member.name
            need(len(seen) < 326 and name in expected and name not in seen, "exact_unique_archive_member")
            need(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE) and
                 not member.sparse and not member.linkname, "plain_regular_archive_member")
            need(member.size == expected[name]["bytes"] and
                 member.size <= binding["caps"]["original_member_bytes"], "member_size_bound")
            with archive.extractfile(member) as stream:
                data = stream.read(member.size + 1)
            state.counts["archive_member_bytes"] = state.counts.get("archive_member_bytes", 0) + len(data)
            original = state.read(root / name, expected[name],
                                  binding["caps"]["original_member_bytes"], "originals")
            need(data == original and pin(data) == expected[name], "entire_member_original_byte_equality")
            checks.append({"index": len(checks), "path": name, **pin(data), "byte_equal": True})
            seen.add(name)
            total += len(data)
            last_end = max(last_end, member.offset_data + ((member.size + 511) // 512) * 512)
    need(seen == set(expected) and len(checks) == 326 and total == 26587735,
         "all_original_members_complete")
    need(len(tape) - last_end >= 1024 and not any(tape[last_end:]), "complete_zero_TAR_trailer")
    original_inventory(root, expected)
    return checks

def public_fetch(fetch):
    need(fetch["passed"] is True and fetch["new_cloud_execution"] is False,
         "retained_artifacts_only")
    rows = []
    for row in fetch["records"]:
        need(row["artifact"] in ("ndu_full_bootstrap.json", "ndu_full_summary.json",
                                "ndu_full_evidence.tar.xz") and row["passed"] is True
             and row["returncode"] == 0, "actual_fetch_record")
        rows.append({key: row[key] for key in
                     ("artifact", "identity", "passed", "returncode", "stdout_bytes",
                      "stderr_bytes", "wall_seconds")})
    need(len(rows) == 3 and len({r["artifact"] for r in rows}) == 3, "three_retained_artifacts")
    return {"schema": "hepta.ba1f.retained-fetch.public.v1", "provider_job_id": fetch["job_id"],
            "records": rows, "private_arguments_and_raw_streams_omitted": True,
            "new_cloud_execution": False}


def publication_groups(state):
    groups, group, lines = [], [], 0
    future = ["public/PUBLICATION_PLAN.json", "public/MANIFEST.json"]
    names = sorted([n for n in state.written if n.startswith("public/")] + future)
    for name in names:
        if name in future:
            added = 1
        else:
            data = state.read(state.root / name, cap=1 << 24, role="publication_inventory")
            binary = b"\0" in data[:8000]
            added = 0 if binary else data.count(b"\n") + int(bool(data) and not data.endswith(b"\n"))
        need(added < 450, "standalone_public_file_line_bound")
        if group and lines + added >= 450:
            groups.append({"files": group, "planned_added_lines": lines})
            group, lines = [], 0
        group.append(name.removeprefix("public/"))
        lines += added
    if group:
        groups.append({"files": group, "planned_added_lines": lines})
    return {"schema": "hepta.ba1f.closed-publication-plan.v1", "groups": groups,
            "line_count_rule": "NUL in first 8000 bytes is only a plan; root must enforce actual git numstat <500.",
            "complete_originals": 326, "complete_archive_parts": 20,
            "source_only_preparation_did_not_run_Git": True}


def scalar_summary(outer, science, summary):
    closure = science["loaded_closure"]
    need(outer["passed"] is False and science["passed"] is False and summary["passed"] is False
         and outer["science"]["actual_wait_exit"] == 1
         and science["failure"] == "provider_cuda_root_owned_nonwritable_directory",
         "preserve_exact_scientific_failure")
    return {"schema": "hepta.ba1f.saved-failure.scalar.v1",
            "scientific_success": False, "four_modality_completion_claimed": False,
            "original_science_child_exit": 1, "original_science_child_ECHILD": outer["science"]["descendants"],
            "failure": science["failure"], "failure_type": science["failure_type"],
            "failure_stage": "official_reference_gate",
            "reference_file_bytes_comparison_reached": False,
            "comparison_scope": "Inference from saved traceback: read_fixed(REFERENCE) directory rejection precedes returned reference bytes.",
            "original_science_fields": {key: science[key] for key in
                ("worker_elapsed_seconds", "optimizer_updates", "weight_files_written",
                 "pre_ready_calls", "worker_cleanup_errors", "four_modality_completion_claimed")},
            "actual_requests": summary["actual_requests"],
            "actual_backbone_forwards": summary["actual_backbone_forwards"],
            "parent_wait_seconds": outer["science"]["elapsed_seconds"],
            "outer_before_archive_seconds": outer["elapsed_before_archive_seconds"],
            "outer_including_archive_seconds": summary["elapsed_including_archive_seconds"],
            "nested_wall_times_not_additive": True,
            "loaded_closure": {key: closure[key] for key in
                ("actually_observed_files", "all_known_files_unchanged",
                 "device_contents_verified", "wire_bytes")},
            "loaded_closure_saved_HTTP_attempts": len(closure["http_requests"]),
            "new_model_calls_by_packager": 0, "new_cloud_executions_by_packager": 0}

def main(state):
    need(__debug__ and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode, "require_I_S_B_without_O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--public-control", required=True)
    parser.add_argument("--public-control-sha256", required=True)
    args = parser.parse_args()
    need(re.fullmatch("[0-9a-f]{64}", args.source_freeze_sha256) and
         re.fullmatch("[0-9a-f]{64}", args.public_control_sha256), "root_bound_SHA256")
    source = Path(__file__).absolute().parent
    admit_source(state, source, args.source_freeze_sha256)
    binding = json.loads(state.read(source / "INPUT_BINDINGS.json"))
    state.root, state.caps = Path(binding["output_root"]), binding["caps"]
    need(state.root.parent.resolve(strict=True) == state.root.parent and
         not state.root.exists() and not state.root.is_symlink(), "create_only_output")
    need(shutil.disk_usage(state.root.parent).free >= state.caps["start_free_bytes"],
         "start_free_space")
    resource.setrlimit(resource.RLIMIT_FSIZE,
                       (state.caps["single_file_bytes"], state.caps["single_file_bytes"]))
    control = public_control(state, args.public_control, args.public_control_sha256,
                             binding["provider_job_id"])
    source_root = Path(binding["source_root"])
    metadata, metadata_raw = {}, {}
    for name, expected in binding["controls"].items():
        raw = state.read(source_root / name, expected)
        metadata_raw[name], metadata[name] = raw, json.loads(raw)
    extraction = metadata["EXTRACT_RESULT.json"]
    need(extraction["passed"] is True and extraction["all_member_bytes_readback"] is True
         and extraction["original_members"] == 326 and extraction["expanded_bytes"] == 26587735
         and extraction["files"] == binding["originals"], "fixed_extraction_identity")
    need(metadata["FETCH_RESULT.json"]["job_id"] == binding["provider_job_id"], "retained_fetch_job")
    expected_archive = {k: binding["original_archive"][k] for k in ("bytes", "sha256")}
    need(extraction["original_archive"] == expected_archive, "fixed_original_archive")
    for name in binding["originals"]:
        need(name.startswith("evidence/") and all(x not in ("", ".", "..") for x in name.split("/"))
             and ".private" not in name and "/ledger/" not in name, "fixed_public_member_whitelist")
    archive = state.read(binding["original_archive"]["path"], expected_archive,
                         1 << 23, "original_archive")
    state.root.mkdir(mode=0o700)
    checks = verify_members(state, archive, binding)
    state.write("FULL_PROVIDER_EVIDENCE.tar.xz", archive)
    parts = []
    for index, offset in enumerate(range(0, len(archive), binding["part_bytes"])):
        name = "parts/part_%05d.bin" % index
        part = archive[offset:offset + binding["part_bytes"]]
        row = state.write("public/" + name, part)
        parts.append({"index": index, "path": name, **row})
    need(len(parts) == 20 and parts[-1]["bytes"] == 47172, "fixed_complete_parts")
    reassembly = hashlib.sha256()
    reassembled = 0
    for row in parts:
        data = state.read(state.root / "public" / row["path"],
                          {k: row[k] for k in ("bytes", "sha256")}, binding["part_bytes"],
                          "part_reassembly")
        need(blob(data) == row["git_blob"], "actual_part_Git_blob")
        reassembly.update(data)
        reassembled += len(data)
    need(reassembled == expected_archive["bytes"] and reassembly.hexdigest() == expected_archive["sha256"],
         "entire_original_archive_reassembled")
    state.write("public/PARTS_MANIFEST.json", encode({"schema": "hepta.ba1f.original-archive-parts.v1",
                "archive": expected_archive, "original_count": 326, "expanded_bytes": 26587735,
                "part_bytes": 196608, "parts": parts, "full_reassembly_verified": True}))
    state.write("public/ORIGINALS_MANIFEST.json", encode(binding["originals"]))
    state.write("public/MEMBER_CHECKS.jsonl", b"".join(encode(x) for x in checks))
    core = {}
    for target, original in binding["core"].items():
        data = state.read(Path(binding["expanded_root"]) / original,
                          binding["originals"][original], 1 << 23, "core")
        state.write("public/core/" + target, data)
        core[target] = {"source": "extracted_v1", "original": original, **binding["originals"][original]}
    for name in ("ndu_full_bootstrap.json", "ndu_full_summary.json", "EXTRACT_RESULT.json"):
        state.write("public/core/" + name, metadata_raw[name])
        core[name] = {"source": "retained_artifacts", "original": name, **binding["controls"][name]}
    state.write("public/CORE_MANIFEST.json", encode(core))
    state.write("public/FETCH_PUBLIC.json", encode(public_fetch(metadata["FETCH_RESULT.json"])))
    state.write("public/ACTUAL_CONTROL_PUBLIC.json", control)
    outer = json.loads(state.read(Path(binding["expanded_root"]) / "evidence/RESULT.json",
                       binding["originals"]["evidence/RESULT.json"], 1 << 20, "scalar"))
    science = json.loads(state.read(Path(binding["expanded_root"]) / "evidence/science/RESULT.json",
                         binding["originals"]["evidence/science/RESULT.json"], 1 << 20, "scalar"))
    summary = metadata["ndu_full_summary.json"]
    for value in (outer, science, summary):
        need(value["source_publication"] == binding["source_publication"] and
             value["source_freeze_sha256"] == binding["scientific_source_freeze"], "original_source_identity")
    state.write("public/SCALAR_RESULT.json", encode(scalar_summary(outer, science, summary)))
    state.write("public/REPORT_ZH.md", state.read(source / "REPORT_ZH.md"))
    original_inventory(Path(binding["expanded_root"]), binding["originals"])
    for name, expected in binding["originals"].items():
        state.read(Path(binding["expanded_root"]) / name, expected,
                   state.caps["original_member_bytes"], "originals_final")
    for name, expected in binding["controls"].items():
        state.read(source_root / name, expected)
    state.read(binding["original_archive"]["path"], expected_archive, 1 << 23, "original_archive_final")
    public_control(state, args.public_control, args.public_control_sha256, binding["provider_job_id"])
    admit_source(state, source, args.source_freeze_sha256)
    plan = publication_groups(state)
    state.write("public/PUBLICATION_PLAN.json", encode(plan))
    public_pins = {name.removeprefix("public/"): value for name, value in state.written.items()
                   if name.startswith("public/")}
    state.write("public/MANIFEST.json", encode(public_pins))
    for name, expected in list(state.written.items()):
        state.read(state.root / name, {k: expected[k] for k in ("bytes", "sha256")},
                   state.caps["single_file_bytes"], "final_output_readback")
    actual = {str(p.relative_to(state.root)) for p in state.root.rglob("*") if p.is_file()}
    need(actual == set(state.written), "complete_owned_output_inventory")
    state.check(final=True)
    public_final = {name.removeprefix("public/"): value for name, value in state.written.items()
                    if name.startswith("public/")}
    need(set(x for g in plan["groups"] for x in g["files"]) == set(public_final),
         "closed_publication_plan_inventory")
    result = {"schema": "hepta.ba1f.complete-evidence.byte-package.v1", "complete": True,
              "scientific_success": False, "originals": 326, "expanded_bytes": 26587735,
              "original_archive": expected_archive, "archive_recompressed": False,
              "archive_parts": 20, "all_members_full_byte_equal": True,
              "full_part_reassembly_verified": True, "public_files": len(public_final),
              "public_bytes": sum(v["bytes"] for v in public_final.values()),
              "public_manifest": state.written["public/MANIFEST.json"],
              "root_public_control": {"bytes": len(control), "sha256": args.public_control_sha256},
              "source_freeze_sha256": args.source_freeze_sha256, "logical_IO": state.counts.copy(),
              "CPU_ns_before_final_result": time.process_time_ns() - CPU_START,
              "wall_ns_before_final_result": time.monotonic_ns() - START,
              "new_model_calls": 0, "new_cloud_executions": 0, "new_Git_process_runs": 0,
              "requires_outer_actual_H_complete_exit_0": True,
              "full_archive_copy_outside_public_not_a_second_Git_payload": True}
    result_pin = state.write("RESULT.json", encode(result))
    state.check(final=True)
    print(json.dumps({"complete": True, "scientific_success": False, "result": result_pin,
                      "public_files": result["public_files"], "public_bytes": result["public_bytes"]},
                     sort_keys=True), flush=True)
    state.check(final=True)
    return 0


if __name__ == "__main__":
    state = Bytes()
    try:
        raise SystemExit(main(state))
    except Exception as error:
        failure = {"complete": False, "failure_type": type(error).__name__, "failure": str(error),
                   "partial_output_retained": True, "logical_IO": state.counts,
                   "CPU_ns": time.process_time_ns() - CPU_START,
                   "wall_ns": time.monotonic_ns() - START,
                   "new_model_calls": 0, "new_cloud_executions": 0, "new_Git_process_runs": 0}
        if state.root is not None and state.root.is_dir():
            try:
                state.write("FAILURE.json", encode(failure))
            except Exception:
                pass
        print(json.dumps(failure, sort_keys=True), flush=True)
        raise SystemExit(1)
