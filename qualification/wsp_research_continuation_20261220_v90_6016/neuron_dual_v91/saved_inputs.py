"""Read the completed A packet and C0 identities; no numerical imports or dots."""
from pathlib import Path
import base64
import hashlib
import io
import json
import struct
import zipfile
import zlib
from local_carrier_common import read_regular


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_item(item):
    raw = read_regular(Path(item["path"]), 8 << 20, True)
    need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "frozen complete input")
    return raw


def load(spec, budget, count):
    archive_raw = read_item(spec["archive"])
    audit = json.loads(read_item(spec["collection_audit"]))
    need(audit["all32_artifacts_and441_frames_complete"] is True
         and audit["archive"]["bytes"] == len(archive_raw)
         and audit["archive"]["sha256"] == sha(archive_raw)
         and audit["raw_artifact_bytes"] == 10314424, "completed actual A archive")
    expected = {x["name"]: x for x in audit["archive_members"]}
    need(len(expected) == len(audit["archive_members"]) == 42, "42 unique original members")
    archive = zipfile.ZipFile(io.BytesIO(archive_raw))
    infos = archive.infolist()
    need(len(infos) == 42 and len({x.filename for x in infos}) == 42
         and set(archive.namelist()) == set(expected)
         and all(not x.is_dir() and 0 <= x.file_size <= 4 << 20 for x in infos)
         and sum(x.file_size for x in infos) <= 12 << 20, "bounded hash-bound memory ZIP")
    files = {}
    for name, item in sorted(expected.items()):
        budget("saved_A_archive_member", len(files))
        raw = archive.read(name)
        need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "original archive member")
        files[name] = raw
    archive.close()
    prefix = "science/"+spec["original_scientific_key"]+"/"
    result = json.loads(files[prefix+"RESULT.json"])
    parent = json.loads(files["parent/COMPLETION.json"])
    need(result["completed"] is True and result["runtime_after_verified"] is True
         and parent["scientific_completed"] is True and not parent["timed_out"]
         and not parent["interrupted"], "same complete original A")
    index_raw = files[prefix+"EVIDENCE_INDEX.json"]
    need(sha(index_raw) == spec["original_index_sha256"], "original complete index")
    index = json.loads(index_raw)
    need(index["completed_records"] == index["record_attempts"] == 441
         and not index["poisoned"] and len(index["parts"]) == 28, "complete original records")
    parts = []
    for i, item in enumerate(index["parts"]):
        need(item["name"] == "EVIDENCE_PART_%02d.bin" % i and item["readback_complete"],
             "original part order")
        raw = files[prefix+item["name"]]
        need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "complete original part")
        parts.append(raw)
    stream = b"".join(parts)
    need(len(stream) == index["stream_actual_prefix_bytes"] == 10131424
         and sha(stream) == index["stream_actual_prefix_sha256"], "same original whole stream")
    logical, references, cursor = {}, {}, 0
    for ordinal, rec in enumerate(index["records"]):
        need(rec["ordinal"] == ordinal and rec["offset"] == cursor and rec["completed"],
             "contiguous saved frame")
        magic, number, nlen, blen, digest, zeros = struct.unpack_from("<8sIIQ32s8s", stream, cursor)
        need(magic == b"HTAPF002" and number == ordinal and zeros == b"\0"*8
             and 1 <= nlen <= 120 and blen <= 2 << 20, "bounded saved header")
        name = stream[cursor+64:cursor+64+nlen].decode("ascii")
        raw = stream[cursor+64+nlen:cursor+64+nlen+blen]
        need(name == rec["name"] and name == Path(name).name and name not in logical
             and len(raw) == blen == rec["bytes"] and sha(raw) == digest.hex() == rec["sha256"]
             and rec["frame_bytes_written"] == 64+nlen+blen, "exact saved frame")
        logical[name] = raw
        references[name] = {"name": name, "ordinal": ordinal, "bytes": len(raw), "sha256": sha(raw)}
        cursor += 64+nlen+blen
    need(cursor == len(stream), "no skipped original bytes")
    a = json.loads(logical["A_SCIENTIFIC_RESULT.json"])
    need(a["candidate_count"] == 0 and a["candidate_created"] is False and a["B_seed"] is None
         and a["scientific_result"]["status"] == "NO_FINITE_SOLE_ENDPOINT", "same negative A outcome")
    runtime = json.loads(logical["RUNTIME_AFTER.json"])
    a_intent = json.loads(logical["INTENT.json"])
    need(a_intent["runtime_before"] == runtime, "completed A runtime closure")
    c0 = json.loads(read_item(spec["C0_result"]))
    c0_intent = json.loads(read_item(spec["C0_intent"]))
    classes_raw = read_item(spec["C0_classes"])
    classes = [json.loads(line) for line in classes_raw.splitlines()]
    need(c0["completed"] is True and c0["counts"]["rows_completed"] == 18251
         and c0["counts"]["C_zero_rows"] == c0["zero_C_counts"]["raw_feasible"] == 3517
         and c0["counts"]["C_nonzero_rows"] == 14734
         and not c0["proofs"]["constructed_guarded_positive_tau_impossible"]
         and not c0["proofs"]["constructed_guarded_LP_impossible"], "completed C0 negative diagnosis")
    need(c0_intent["process"] == c0["process"]
         and c0_intent["spec"]["archive"]["sha256"] == spec["archive"]["sha256"]
         and c0_intent["spec"]["original_index_sha256"] == spec["original_index_sha256"],
         "C0 bound to this exact A archive")
    c0_pin = next(x for x in c0["outputs"] if x["name"] == "ROW_CLASSIFICATION.private.jsonl")
    need(len(classes_raw) == c0_pin["bytes"] and sha(classes_raw) == c0_pin["sha256"],
         "C0 exact complete classification")
    need(len(classes) == 18251 and [x[0] for x in classes] == list(range(18251))
         and all(type(x[1]) is bool and
                 (len(x) == 7 and x[6] == ["raw_feasible"] if x[1] else len(x) == 2)
                 for x in classes), "complete structural C0 row labels")
    nonzero = tuple(x[0] for x in classes if not x[1])
    need(len(nonzero) == 14734, "fixed nonzero comparison axis")
    count["saved_archive_members_verified"] = 42
    count["saved_A_frames_verified"] = 441
    count["C0_labels_read"] = 18251
    count["support_pages_decoded"] = 0
    count["support_page_JSON_rows_read"] = 0
    count["support_page_decompressed_bytes"] = 0

    def original_raw(name):
        need(name in logical, "retained raw member exists")
        wrapper = json.loads(logical[name])
        need(wrapper["schema"] == "exact-raw-bytes-base64-v1"
             and wrapper["raw"]["name"] == name and wrapper["raw"]["complete"] is True,
             "original retained byte wrapper")
        raw = base64.b64decode(wrapper["base64"], validate=True)
        need(len(raw) == wrapper["raw"]["bytes"] <= 1 << 20
             and sha(raw) == wrapper["raw"]["sha256"], "original embedded byte extent and SHA")
        return raw

    problem = json.loads(logical["FKEEP_ACTUAL_PROBLEM.json"])
    need(problem["rows"] == 18251 and problem["columns"] == 9 and problem["parameters"] == 8
         and problem["original_total_constraints"] == 18545
         and problem["original_box_rows_inherited_and_not_duplicated"] == 294
         and problem["old_Q_RN32_reserve_reused"] is False
         and problem["fixed_original_Q_F64_bytes"] is True
         and problem["coefficient_rescaling"] is False
         and problem["bounds"] == [[-1.0, 1.0]]*8+[[0.0, 1.0]],
         "same guarded fixed-parent eight-slot problem")
    A_parts, b_parts, cursor = [], [], 0
    need(len(problem["matrix_pages"]) == 72, "all72 original matrix pages")
    for page in problem["matrix_pages"]:
        first, last = page["first"], page["last"]
        need(first == cursor and last == min(first+256, 18251), "same original matrix row order")
        for role, destination, shape in (("A", A_parts, [last-first, 9]),
                                         ("b", b_parts, [last-first])):
            item = page[role]
            need(item["dtype"] == "<f8" and item["shape"] == shape, "original matrix dtype/shape")
            parts = []
            for ref in item["parts"]:
                raw = original_raw(ref["name"])
                need(len(raw) == ref["bytes"] and sha(raw) == ref["sha256"],
                     "same original numeric array piece")
                parts.append(raw)
            raw = b"".join(parts)
            need(len(raw) == item["bytes"] == (last-first)*(72 if role == "A" else 8),
                 "complete original numeric array")
            destination.append(raw)
        cursor = last
    A_raw, b_raw = b"".join(A_parts), b"".join(b_parts)
    need(cursor == 18251 and len(A_raw) == 1314072 and len(b_raw) == 146008,
         "all saved numeric matrix bytes without recomputation")
    count["saved_primal_matrix_bytes"] = len(A_raw)+len(b_raw)
    cache = {}

    def support_row(i):
        need(type(i) is int and 0 <= i < 18251, "bounded original support row")
        page = i//64
        name = "ASSEMBLY_%04d.json.gz" % page
        if page not in cache:
            need(len(cache) < 32, "at most32 actual support pages")
            packed = original_raw(name)
            decoder = zlib.decompressobj(31)
            raw = decoder.decompress(packed, (1 << 20)+1)
            need(len(raw) <= 1 << 20 and decoder.eof and not decoder.unused_data
                 and not decoder.unconsumed_tail, "bounded original support gzip page")
            rows = json.loads(raw)
            need(type(rows) is list and len(rows) == min(64, 18251-64*page)
                 and [r["row"] for r in rows] == list(range(64*page, min(64*(page+1), 18251))),
                 "original support page axis")
            count["support_pages_decoded"] += 1
            count["support_page_JSON_rows_read"] += len(rows)
            count["support_page_decompressed_bytes"] += len(raw)
            need(count["support_page_decompressed_bytes"] <= 32 << 20,
                 "finite selected original page extent")
            cache[page] = rows
        return cache[page][i % 64], references[name]

    return {
        "A_raw": A_raw, "b_raw": b_raw, "nonzero_indices": nonzero,
        "support_row": support_row, "runtime_expected": runtime,
        "numpy_version": a_intent["numpy_version"], "scipy_version": a_intent["scipy_version"],
        "original_A_runtime_reference": references["RUNTIME_AFTER.json"],
        "original_A_problem_reference": references["FKEEP_ACTUAL_PROBLEM.json"],
        "input_pins": {k: spec[k] for k in
                      ("archive", "collection_audit", "C0_result", "C0_intent", "C0_classes")},
        "model_feature_parent_response_recalculation": False
    }
