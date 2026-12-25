"""One after-only exact audit of the fixed saved ASSEMBLY rows.

This program reads saved scalars, never reconstructs features or a matrix dot.
The exact private input/output paths and pins are supplied by the frozen argv.
"""
import resource
import signal
import time

resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
CPU_START, WALL_START = time.process_time(), time.monotonic()


def timed_stop(signum, frame):
    raise TimeoutError("fixed after-only budget")


signal.signal(signal.SIGALRM, timed_stop)
signal.signal(signal.SIGXCPU, timed_stop)
signal.alarm(15)

from fractions import Fraction
from pathlib import Path
import base64
import hashlib
import io
import json
import os
import re
import stat
import struct
import sys
import zipfile
import zlib

ROWS, PAGES = 18251, 286
FIELDS = {
    "row", "source_identity", "original_rhs_exact", "fixed_Q_dot_exact",
    "C_exact", "old_future_Q_RN32_reserve_not_reused",
    "sidecar_RN32_reserve_exact", "C_F64_conversion_reserve_exact",
    "ideal_head_reference_RN64_reserve_exact", "actual_Actor_bridge_inferred",
    "proposal_rhs_exact", "outward_proposal_RHS_F64_LE", "strict"
}
RATIONAL_TEXT = re.compile(r"(?:0|-?[1-9][0-9]*(?:/[1-9][0-9]*)?)\Z")
CATEGORIES = (
    "raw_weak_impossible", "raw_strict_equality_impossible", "raw_feasible",
    "guarded_real_weak_impossible", "guarded_real_strict_equality",
    "guarded_LP_weak_impossible", "guarded_LP_strict_equality",
    "reserve_only_weak_impossible", "reserve_only_strict_equality",
    "outward_only_strict_equality"
)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def budget():
    need(time.process_time() - CPU_START <= 5.5, "cooperative CPU5.5s")
    need(time.monotonic() - WALL_START <= 12, "cooperative wall12s")


def read_pinned(item, private=True):
    path = Path(item["path"])
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical input")
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == item["bytes"] and before.st_size <= 8388608,
             "fixed bounded regular input")
        if private:
            need(before.st_uid == os.geteuid() and not before.st_mode & 0o077,
                 "owned private input")
        version = ":".join(str(getattr(before, k)) for k in
                           ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"))
        if "version" in item:
            need(version == item["version"], "fixed input version")
        pieces, left = [], before.st_size
        while left:
            chunk = os.read(fd, min(65536, left))
            need(bool(chunk), "complete input read")
            pieces.append(chunk)
            left -= len(chunk)
        need(not os.read(fd, 1), "input did not grow")
        after = os.fstat(fd)
        need(all(getattr(before, k) == getattr(after, k) for k in
                 ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")),
             "stable input identity")
        raw = b"".join(pieces)
        need(sha(raw) == item["sha256"], "complete input SHA")
        return raw
    finally:
        os.close(fd)


def write_new(path, raw):
    need(len(raw) <= 4194304 and path.parent.resolve(strict=True) == path.parent,
         "bounded own output")
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb", buffering=0) as out:
        write_all(out.fileno(), raw)
        os.fsync(out.fileno())
    return {"name": path.name, "bytes": len(raw), "sha256": sha(raw)}


def write_all(fd, raw):
    view = memoryview(raw)
    while view:
        written = os.write(fd, view)
        need(written > 0, "complete own output write")
        view = view[written:]


def proc_identity():
    with open("/proc/self/stat", "rb") as source:
        raw = source.read(8193)
    need(len(raw) <= 8192, "bounded proc identity")
    return {"pid": os.getpid(),
            "start_ticks": raw.rsplit(b")", 1)[1].split()[19].decode("ascii")}


def saved_fraction(text, counts):
    need(type(text) is str and len(text) <= 4096 and RATIONAL_TEXT.fullmatch(text),
         "bounded saved fraction text")
    value = Fraction(text)
    counts["saved_fraction_fields_parsed"] += 1
    need(str(value) == text and abs(value.numerator).bit_length() <= 16384
         and value.denominator.bit_length() <= 16384, "canonical saved fraction")
    return value


def f64_exact(word, counts):
    sign, exponent, mantissa = word >> 63, (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(0 <= word < 1 << 64 and exponent != 2047, "finite saved F64 word")
    power = -1074 if exponent == 0 else exponent - 1023 - 52
    if exponent:
        mantissa |= 1 << 52
    if sign:
        mantissa = -mantissa
    counts["saved_F64_words_decoded"] += 1
    return Fraction(mantissa << power) if power >= 0 else Fraction(mantissa, 1 << -power)


def sign(value):
    return 1 if value > 0 else -1 if value < 0 else 0


def fraction_hex(value):
    return {"numerator_hex": hex(value.numerator),
            "denominator_hex": hex(value.denominator)}


def bounded_page(wrapper, name):
    need(wrapper["schema"] == "exact-raw-bytes-base64-v1"
         and wrapper["raw"]["name"] == name and wrapper["raw"]["complete"] is True,
         "original raw ASSEMBLY wrapper")
    packed = base64.b64decode(wrapper["base64"], validate=True)
    need(len(packed) == wrapper["raw"]["bytes"] <= 1048576
         and sha(packed) == wrapper["raw"]["sha256"], "original compressed page")
    decoder = zlib.decompressobj(31)
    raw = decoder.decompress(packed, 1048577)
    need(len(raw) <= 1048576 and decoder.eof and not decoder.unused_data
         and not decoder.unconsumed_tail, "bounded single gzip member")
    return raw


def original_stream(spec, counts):
    archive_raw = read_pinned(spec["archive"])
    audit = json.loads(read_pinned(spec["collection_audit"]))
    need(audit["all32_artifacts_and441_frames_complete"] is True
         and audit["raw_artifact_bytes"] == 10314424
         and audit["archive"]["bytes"] == len(archive_raw)
         and audit["archive"]["sha256"] == sha(archive_raw), "completed actual byte audit")
    expected = {x["name"]: x for x in audit["archive_members"]}
    need(len(expected) == len(audit["archive_members"]) == 42, "exact42 archive identities")
    z = zipfile.ZipFile(io.BytesIO(archive_raw))
    infos = z.infolist()
    need(len(infos) == 42 and len({x.filename for x in infos}) == 42
         and set(z.namelist()) == set(expected)
         and all(not x.is_dir() and 0 <= x.file_size <= 4194304 for x in infos)
         and sum(x.file_size for x in infos) <= 12582912, "bounded original ZIP only")
    kept = {}
    prefix = "science/" + spec["original_scientific_key"] + "/"
    for name in sorted(expected):
        budget()
        raw = z.read(name)
        item = expected[name]
        need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "original member bytes")
        if name.startswith(prefix) or name == "parent/COMPLETION.json":
            kept[name] = raw
        counts["archive_members_verified"] += 1
    z.close()
    parent = json.loads(kept["parent/COMPLETION.json"])
    need(parent["scientific_completed"] is True and not parent["timed_out"]
         and not parent["interrupted"], "actual successful A carrier")
    result = json.loads(kept[prefix + "RESULT.json"])
    need(result["completed"] is True and result["cloud_provider_used"] is False
         and result["colab_receipt_claimed"] is False, "actual configured-host A")
    index_raw = kept[prefix + "EVIDENCE_INDEX.json"]
    need(sha(index_raw) == spec["original_index_sha256"], "fixed complete index")
    index = json.loads(index_raw)
    need(index["completed_records"] == index["record_attempts"] == 441
         and not index["poisoned"] and len(index["parts"]) == 28, "all original records")
    parts = []
    for i, item in enumerate(index["parts"]):
        need(item["name"] == "EVIDENCE_PART_%02d.bin" % i and item["readback_complete"],
             "original part order")
        raw = kept[prefix + item["name"]]
        need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "part identity")
        parts.append(raw)
    stream = b"".join(parts)
    need(len(stream) == index["stream_actual_prefix_bytes"] == 10131424
         and sha(stream) == index["stream_actual_prefix_sha256"], "original whole stream")
    pages, cursor, names = {}, 0, set()
    for ordinal, rec in enumerate(index["records"]):
        need(rec["ordinal"] == ordinal and rec["offset"] == cursor and rec["completed"],
             "contiguous original frame")
        magic, number, nlen, blen, digest, zeros = struct.unpack_from("<8sIIQ32s8s", stream, cursor)
        need(magic == b"HTAPF002" and number == ordinal and zeros == b"\0"*8
             and 1 <= nlen <= 120 and blen <= 2097152, "original bounded frame")
        name = stream[cursor+64:cursor+64+nlen].decode("ascii")
        body = stream[cursor+64+nlen:cursor+64+nlen+blen]
        need(name == rec["name"] and name == Path(name).name and name not in names
             and len(body) == blen == rec["bytes"] and sha(body) == digest.hex() == rec["sha256"]
             and rec["frame_bytes_written"] == 64+nlen+blen, "original frame bytes")
        names.add(name)
        if name.startswith("ASSEMBLY_"):
            pages[name] = body
        elif name == "A_SCIENTIFIC_RESULT.json":
            a = json.loads(body)
            need(a["candidate_created"] is False and a["candidate_count"] == 0
                 and a["B_seed"] is None and a["phase_B_model_or_DP_calls"] == 0
                 and a["scientific_result"]["status"] == "NO_FINITE_SOLE_ENDPOINT",
                 "after-only original no-candidate result")
            counts["original_A_no_candidate_bound"] = True
        cursor += 64+nlen+blen
        counts["original_frames_verified"] += 1
    need(cursor == len(stream) and counts["original_A_no_candidate_bound"]
         and set(pages) == {"ASSEMBLY_%04d.json.gz" % i for i in range(PAGES)},
         "all286 saved ASSEMBLY pages only")
    return pages


def inspect_zero(row, counts):
    rhs = saved_fraction(row["original_rhs_exact"], counts)
    fixed = saved_fraction(row["fixed_Q_dot_exact"], counts)
    old = saved_fraction(row["old_future_Q_RN32_reserve_not_reused"], counts)
    e32 = saved_fraction(row["sidecar_RN32_reserve_exact"], counts)
    ec = saved_fraction(row["C_F64_conversion_reserve_exact"], counts)
    e64 = saved_fraction(row["ideal_head_reference_RN64_reserve_exact"], counts)
    proposal = saved_fraction(row["proposal_rhs_exact"], counts)
    need(e32 == 0 and ec == 0 and e64 >= 0 and old >= 0,
         "zero C has zero sidecar and coefficient-conversion reserves")
    gap = rhs-fixed
    reserve = e32+ec+e64
    counts["gap_subtractions"] += 1
    counts["reserve_additions"] += 2
    reconstructed = gap+reserve
    counts["rhs_reassembly_additions"] += 1
    need(proposal == reconstructed, "saved original RHS and reserve decomposition")
    word_text = row["outward_proposal_RHS_F64_LE"]
    need(type(word_text) is str and len(word_text) == 16, "saved outward F64 extent")
    raw_word = bytes.fromhex(word_text)
    need(raw_word.hex() == word_text, "canonical saved outward F64 bytes")
    word = struct.unpack("<Q", raw_word)[0]
    upper = f64_exact(word, counts)
    previous_word = (1 << 63)+1 if word & ((1 << 63)-1) == 0 else (
        word+1 if word >> 63 else word-1)
    previous = f64_exact(previous_word, counts)
    need(previous < proposal <= upper, "saved least outward F64 is exact")
    strict = row["strict"]
    gs, rs, us = sign(gap), sign(proposal), sign(upper)
    raw_feasible = gs < 0 or (gs == 0 and not strict)
    truths = {
        "raw_weak_impossible": gs > 0,
        "raw_strict_equality_impossible": gs == 0 and strict,
        "raw_feasible": raw_feasible,
        "guarded_real_weak_impossible": rs > 0,
        "guarded_real_strict_equality": rs == 0 and strict,
        "guarded_LP_weak_impossible": us > 0,
        "guarded_LP_strict_equality": us == 0 and strict,
        "reserve_only_weak_impossible": raw_feasible and rs > 0,
        "reserve_only_strict_equality": raw_feasible and rs == 0 and strict,
        "outward_only_strict_equality": raw_feasible and rs < 0 and us == 0 and strict
    }
    witness_values = {
        "gap_exact": fraction_hex(gap), "added_reserve_exact": fraction_hex(reserve),
        "proposal_rhs_exact_reassembled": fraction_hex(reconstructed),
        "saved_outward_F64_exact": fraction_hex(upper),
        "previous_F64_exact": fraction_hex(previous),
        "old_future_Q_reserve_used": False
    }
    return [row["row"], True, gs, rs, us, strict,
            [name for name in CATEGORIES if truths[name]]], truths, witness_values


def run(spec):
    need(spec["schema"] == "fkeep-zero-C-saved-row-audit-v90"
         and set(spec) == {"schema", "archive", "collection_audit", "interpreter",
                          "original_scientific_key", "original_index_sha256",
                          "original_producer_source", "worker_source_sha256", "output"},
         "fixed request schema")
    os.umask(0o077)
    need(Path("/proc/self/exe").resolve(strict=True) == Path(spec["interpreter"]["path"]),
         "actual interpreter mapping")
    read_pinned(spec["interpreter"], private=False)
    available = os.sched_getaffinity(0)
    need(bool(available), "configured CPU available")
    os.sched_setaffinity(0, {min(available)})
    need(len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS, 0) >= 15,
         "one CPU and declared nice")
    out = Path(spec["output"])
    need(out.is_absolute() and out.parent.resolve(strict=True) == out.parent,
         "canonical existing output parent")
    out.mkdir(mode=0o700, exist_ok=False)
    identity = proc_identity()
    intent = {
        "schema": "fkeep-zero-C-after-only-intent-v90", "spec": spec,
        "process": identity, "actual_executable": str(Path("/proc/self/exe").resolve()),
        "python_version": sys.version, "source_binding": "frozen normal process stdin request",
        "limits": {"CPU": [6, 7], "AS": 268435456, "FSIZE": 4194304,
                   "NOFILE": 64, "CORE": 0, "alarm_seconds": 15,
                   "cooperative_CPU_seconds": 5.5, "cooperative_wall_seconds": 12},
        "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "no_new_feature_dot_model_solver": True
    }
    write_new(out/"INTENT.json", canonical(intent))
    counts = {
        "archive_members_verified": 0, "original_frames_verified": 0,
        "original_A_no_candidate_bound": False, "ASSEMBLY_pages_completed": 0,
        "rows_completed": 0, "strict_rows_seen": 0, "C_text_fields_checked": 0,
        "C_zero_rows": 0, "C_nonzero_rows": 0, "decompressed_page_bytes": 0,
        "saved_fraction_fields_parsed": 0, "saved_F64_words_decoded": 0,
        "gap_subtractions": 0, "reserve_additions": 0, "rhs_reassembly_additions": 0
    }
    totals = {name: 0 for name in CATEGORIES}
    witnesses, produced, error, completed = {}, [], None, False
    row_fd = progress_fd = None
    row_hasher, progress_hasher = hashlib.sha256(), hashlib.sha256()
    row_bytes = progress_bytes = 0
    try:
        row_fd = os.open(str(out/"ROW_CLASSIFICATION.private.jsonl"),
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        progress_fd = os.open(str(out/"PROGRESS.private.jsonl"),
                              os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        pages = original_stream(spec, counts)
        for p in range(PAGES):
            budget()
            name = "ASSEMBLY_%04d.json.gz" % p
            raw = bounded_page(json.loads(pages[name]), name)
            counts["decompressed_page_bytes"] += len(raw)
            need(counts["decompressed_page_bytes"] <= 67108864, "aggregate saved page cap")
            rows = json.loads(raw)
            need(type(rows) is list and len(rows) == min(64, ROWS-64*p),
                 "original64 row page boundaries")
            lines = []
            for row in rows:
                i = counts["rows_completed"]
                need(type(row) is dict and set(row) == FIELDS and row["row"] == i
                     and type(row["strict"]) is bool
                     and row["actual_Actor_bridge_inferred"] is False
                     and type(row["source_identity"]) is list and len(row["source_identity"]) == 6
                     and row["source_identity"][0] == (i if i < 13165 else i-13165),
                     "saved original row identity and schema")
                need(i >= 13165 or row["strict"] is False, "old-row weak direction")
                c = row["C_exact"]
                need(type(c) is list and len(c) == 8, "eight original coefficients")
                for text in c:
                    need(type(text) is str and len(text) <= 4096
                         and RATIONAL_TEXT.fullmatch(text), "canonical nonzero-or-zero C text")
                    counts["C_text_fields_checked"] += 1
                if all(text == "0" for text in c):
                    counts["C_zero_rows"] += 1
                    line, truths, derived = inspect_zero(row, counts)
                    for category in CATEGORIES:
                        if truths[category]:
                            totals[category] += 1
                            if category not in witnesses:
                                witnesses[category] = {
                                    "selection": "smallest original row; no search or reranking",
                                    "saved_row": row, "derived_exact_values": derived,
                                    "source_frame": name, "source_frame_sha256": sha(pages[name])
                                }
                else:
                    counts["C_nonzero_rows"] += 1
                    line = [i, False]
                lines.append(canonical(line))
                counts["rows_completed"] += 1
                counts["strict_rows_seen"] += int(row["strict"])
            page_lines = b"".join(lines)
            need(row_bytes+len(page_lines) <= 4194304, "classification output cap")
            write_all(row_fd, page_lines)
            row_hasher.update(page_lines)
            row_bytes += len(page_lines)
            counts["ASSEMBLY_pages_completed"] += 1
            progress = canonical({"completed_page": p, "counts": dict(counts),
                                  "classification_bytes": row_bytes,
                                  "classification_prefix_sha256": row_hasher.hexdigest()})
            need(progress_bytes+len(progress) <= 1048576, "progress output cap")
            write_all(progress_fd, progress)
            progress_hasher.update(progress)
            progress_bytes += len(progress)
        budget()
        need(counts["rows_completed"] == ROWS and counts["strict_rows_seen"] == 2506
             and counts["C_text_fields_checked"] == 8*ROWS
             and counts["C_zero_rows"]+counts["C_nonzero_rows"] == ROWS
             and counts["saved_fraction_fields_parsed"] == 7*counts["C_zero_rows"]
             and counts["saved_F64_words_decoded"] == 2*counts["C_zero_rows"],
             "complete finite row and scalar counts")
        need(sum(totals[name] for name in
                 ("raw_weak_impossible", "raw_strict_equality_impossible", "raw_feasible"))
             == counts["C_zero_rows"], "exhaustive original-row classification")
        produced.append(write_new(out/"FIRST_WITNESSES.private.json", canonical(witnesses)))
        completed = True
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:500]}
    finally:
        for fd in (row_fd, progress_fd):
            if fd is not None:
                os.fsync(fd)
                os.close(fd)
    if row_fd is not None:
        produced.append({"name": "ROW_CLASSIFICATION.private.jsonl",
                         "bytes": row_bytes, "sha256": row_hasher.hexdigest()})
    if progress_fd is not None:
        produced.append({"name": "PROGRESS.private.jsonl",
                         "bytes": progress_bytes, "sha256": progress_hasher.hexdigest()})
    for item in produced:
        read_pinned({"path": str(out/item["name"]), "bytes": item["bytes"],
                     "sha256": item["sha256"]})
    try:
        budget()
    except BaseException as exc:
        completed = False
        error = {"type": type(exc).__name__, "message": str(exc)[:500]}
    result = {
        "schema": "fkeep-zero-C-after-only-result-v90", "completed": completed,
        "error": error, "process": identity, "counts": counts, "zero_C_counts": totals,
        "proofs": {
            "saved_fixed_R3_comparison_contract_impossible":
                completed and bool(totals["raw_weak_impossible"] or totals["raw_strict_equality_impossible"]),
            "constructed_guarded_LP_impossible":
                completed and bool(totals["guarded_LP_weak_impossible"]),
            "constructed_guarded_positive_tau_impossible":
                completed and bool(totals["guarded_LP_weak_impossible"] or totals["guarded_LP_strict_equality"]),
            "h_bound_needed_for_zero_row_argument": False,
            "all_nonzero_rows_feasible_inferred": False,
            "actual_Actor_or_quality_impossibility_inferred": False,
            "variable_old_Q_or_body_families_excluded": False
        },
        "original_A_result_unchanged": True, "new_feature_dot_model_solver_calls": 0,
        "new_coefficients_or_candidates": 0, "phase_B_calls": 0,
        "outputs": produced, "cpu_seconds": time.process_time()-CPU_START,
        "wall_seconds": time.monotonic()-WALL_START,
        "max_rss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "durability": "unbuffered page writes; fsync on normal/handled exit, not per arithmetic operation"
    }
    result_pin = write_new(out/"RESULT.json", canonical(result))
    signal.alarm(0)
    print(json.dumps({"completed": completed, "result": result_pin,
                      "counts": counts, "proofs": result["proofs"]}, sort_keys=True))
    if not completed:
        raise SystemExit(2)


if __name__ == "__main__":
    need(len(sys.argv) == 2 and len(sys.argv[1]) <= 16384, "one frozen bounded argv spec")
    run(json.loads(sys.argv[1]))
