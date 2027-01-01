"""SOURCE_ONLY original saved-byte joins extracted verbatim; never the old run()."""
import hashlib
import struct
import types
from fractions import Fraction as Q
from bridge_native_io import need, pin, unique_json

MIB = 1048576
io = types.SimpleNamespace(need=need)
RECOVER_SOURCE = ("d26d75d0db3ec2f96a9c8c51ab9136889e4827d6cb671b3e20046fbcb52c7ba9", 18399)
ACCEPT_SOURCE = ("f25100c6f0d58f45d3977212320547a13d6e25fc81887af3bc379b39e7cf6b75", 8792)

def recover_copied_tree(data, index, owner):
    need(index["schema"] == "hepta.input-bank.q2.retained-storage.v1"
         and index["encoded_complete"] is True and index["close_attempted"] is True
         and not index["errors"] and index["deduplication_requires_actual_byte_equality"] is True,
         "original completed storage contract")
    raw_names = ["Q2_RAW%02d.bin" % n for n in range(4)]
    meta_names = ["Q2_META%02d.jsonpart" % n for n in range(2)]
    need(index["raw_slot_order"] == raw_names and index["metadata_slot_order"] == meta_names
         and set(index["files"]) == set(raw_names + meta_names), "original six storage slots")
    need(index["files"] == owner["saved_storage_join"]["files"],
         "original cloud metadata joins the original owner")
    original_root = "/content/hepta_jobs/48448c04-1d72-4e63-8bc6-76f9fe635c9c/work/"
    for name in raw_names + meta_names:
        recorded = index["files"][name]
        need(recorded["path"] == original_root + name
             and pin(data[name]) == {k: recorded[k] for k in ("bytes", "sha256")},
             "copied bytes equal original cloud identity")
    need(sum(len(data[n]) for n in raw_names) == index["raw_physical_bytes"], "raw total")
    offsets, rows = {name: 0 for name in raw_names}, {}
    for ident, row in enumerate(index["raw_rows"]):
        need(row["id"] == ident and row["status"] == "COMPLETE"
             and row["bytes_written"] == row["bytes"] <= 4*MIB, "complete raw row")
        pieces = []
        for segment in row["segments"]:
            name, offset, count = segment["file"], segment["offset"], segment["bytes"]
            need(name in offsets and type(offset) is int and type(count) is int and count > 0
                 and offset == offsets[name] and segment["bytes_written"] == count
                 and offset+count <= len(data[name]), "contiguous actual raw segment")
            pieces.append(data[name][offset:offset+count])
            offsets[name] += count
        raw = b"".join(pieces)
        need(pin(raw) == {k: row[k] for k in ("bytes", "sha256")}, "complete raw field")
        rows[ident] = raw
    need(all(offsets[name] == len(data[name]) for name in raw_names), "complete raw coverage")
    meta = b"".join(data[n] for n in meta_names)
    need(pin(meta) == {"bytes": index["metadata_bytes"], "sha256": index["metadata_sha256"]},
         "complete original metadata")
    counters = {"nodes": 0, "raw_references": 0, "reference_bytes": 0}
    def undo(item, depth=0):
        counters["nodes"] += 1
        need(depth <= 80 and counters["nodes"] <= 500000, "bounded tree")
        if type(item) is dict:
            if "__q2_raw__" in item:
                need(set(item) == {"__q2_raw__"} and type(item["__q2_raw__"]) is int
                     and item["__q2_raw__"] in rows, "exact raw reference")
                raw = rows[item["__q2_raw__"]]
                counters["raw_references"] += 1
                counters["reference_bytes"] += len(raw)
                return raw
            if "__q2_tuple__" in item:
                need(set(item) == {"__q2_tuple__"} and type(item["__q2_tuple__"]) is list,
                     "exact tuple reference")
                return tuple(undo(v, depth+1) for v in item["__q2_tuple__"])
            return {k: undo(v, depth+1) for k, v in item.items()}
        if type(item) is list:
            return [undo(v, depth+1) for v in item]
        return item
    tree = undo(unique_json(meta))
    need(counters["raw_references"] == index["raw_reference_count"]
         and counters["reference_bytes"] == index["raw_reference_bytes"], "all raw references")
    saved = owner["saved_storage_join"]
    need(len(rows) == saved["raw_fields"] and all(counters[k] == saved[k] for k in counters),
         "original owner structural counts")
    return tree, {"raw_fields": len(rows), **counters,
                  "remote_and_local_metadata_kept_separate": True}


def accept_saved_tree(tree, worker, expectations, binding):
    io.need(tree["schema"] == "hepta.input-bank.q2.actual-retained-tree.v1"
            and tree["qualification_return"] == worker["candidate_return"], "saved returned result join")
    retained = tree["retained"]
    io.need(retained.get("status") == "PASSED" and retained.get("current_case") is None
            and retained.get("first_error") is None
            and retained.get("complete_original_weight_values_equal") is True,
            "complete scientific retained status")
    io.need(worker["candidate_calls_started"] == worker["candidate_calls_returned"] == 1
            and worker["status"] == "PASS" and not worker["first_error"]
            and not worker["secondary_errors"] and worker["source_identity_equal"]
            and worker["input_identity_equal"] and not worker["environment_errors"],
            "complete worker without secondary failure")
    io.need(retained["method_calls"] == expectations["interface_calls"]
            and retained["hook_work"] == expectations["actual_hooks_if_full_menu_completes"]
            and retained["verification_work"] == {
                k: expectations["qualification_word_capture_scope"][k]
                for k in ("word_copy_calls", "word_copy_bytes", "word_hash_bytes", "parameter_snapshots")},
            "fixed actual calls, hooks, and qualification copy scope")
    io.need(all(retained[k] == 0 for k in
                ("target_or_quality_reads", "risk_calls", "H_calls", "backward_calls", "optimizer_steps"))
            and retained["new_training"] is False, "no undeclared scientific work")
    restore = retained["restore"]
    io.need(restore["status"] == "COMPLETE"
            and restore["tensors_validated"] == restore["tensors_copied"] == 48
            and restore["full_state_bytes"] == 3583104, "original full48 restore")
    values, identities = retained["restored_parameter_words"], retained["restored_parameter_identities"]
    io.need(set(values) == set(identities) == set(binding["tensor_identities"])
            and len(values) == 48 and identities == binding["tensor_identities"],
            "complete48 registry keys and parent identity")
    total = 0
    for name, raw in values.items():
        identity = identities[name]
        elements = 1
        for width in identity["shape"]:
            io.need(type(width) is int and width > 0, "positive original tensor dimensions")
            elements *= width
        io.need(type(raw) is bytes and len(raw) == 8*elements
                and hashlib.sha256(raw).hexdigest() == identity["sha256"]
                and identity["dtype"] == "torch.float64" and identity["device"] == "cpu",
                "saved actual full tensor bytes: " + name)
        total += len(raw)
    io.need(total == 3583104 and len(retained["parameter_after"]) == 8,
            "full original parameter retention")
    for index, row in enumerate(retained["parameter_after"]):
        io.need(row["case_id"] == "T"+str(index) and row["all_48_values_equal"] is True
                and row["versions_and_flags_equal"] is True and row["identities"] == identities
                and row["versions"] == retained["restored_parameter_versions"],
                "post-case complete actual equality record")
    io.need(retained["current_parameter_snapshot"] == {
        "status":"COMPLETE_EQUAL_RAW_DEDUPLICATED", "tensors_returned":48,
        "reference":"restored_parameter_words",
        "deduplication_only_after_actual_full_byte_comparison":True},
        "final parameter words deduplicated after actual full comparison")
    # Independent byte construction, not a model/decoder or a replay of bank12.
    fixture_words = {
        "image_grid": struct.pack("<784d", *((i % 257)/256 for i in range(784))),
        "speech_full": struct.pack("<4096d", *(-1. if i % 2 == 0 else 32767/32768 for i in range(4096))),
        "speech_33": struct.pack("<4096d", -0., *(((i % 31)-15)/16 for i in range(1,33)),
                                *([0.]*(4096-33)))}
    io.need(set(retained["fixtures"]) == set(fixture_words), "exact three synthetic fixtures")
    for name, raw in fixture_words.items():
        io.need(retained["fixtures"][name]["words"] == raw
                and retained["fixtures"][name]["sha256"] == hashlib.sha256(raw).hexdigest(),
                "actual original fixture words including signed zero")
    cases = retained["cases"]
    io.need(list(cases) == ["T"+str(i) for i in range(8)]
            and worker["journal_case_ids"] == list(cases), "all eight actual cases")
    state_prefixes = consumed = output_bytes = 0
    aggregate = {k: 0 for k in expectations["work_keys"]}
    initial = tuple(struct.pack("<32d", *([.5]*32)) for _ in range(4))
    for row, expected in zip(cases.values(), expectations["cases"]):
        case_id = expected["id"]
        io.need(row["case_id"] == case_id and not row["retention_errors"] and not row["cleanup_errors"]
                and row["hook_handles_removed"] == row["hook_handles_registered"] == 8,
                "complete actual hooks and failure retention")
        good_terminal = case_id in ("T0", "T1", "T2")
        io.need(row["status"] == ("PASSED_TERMINAL_FLOW" if good_terminal else "PASSED_EXPECTED_FAILURE"),
                "unchanged terminal/failure menu")
        evidence, steps = row["retained"], expected["expected_recurrent_calls"]
        report = evidence["report"]
        io.need(report["work_completed"] == expected["completed"]
                and report["work_started"] == expected["started"]
                and report["known_declared_subtotal"] == expected["known_declared_subtotal"],
                "all finite work/tariff entries")
        for name in aggregate:
            aggregate[name] += report["work_completed"][name]
        payload = fixture_words[row["fixture"]] + (bytes(128) if row["kind"] == "image" else b"")
        io.need(evidence["bank"] == payload, "actual bank equals original words and exact padding")
        blocks = [[x for x in row["hooks"] if x["kind"] == "block" and x["layer"] == layer]
                  for layer in (0, 1)]
        io.need(all(len(x) == steps for x in blocks), "saved body prefix length")
        successors = []
        for ordinal in range(steps):
            left, right = blocks[0][ordinal], blocks[1][ordinal]
            io.need(left["outcome"] == right["outcome"] == "RETURNED_RETAINED"
                    and left["input_words"] == payload[ordinal*256:(ordinal+1)*256],
                    "full-word real first-layer consumption")
            successor = tuple(left["returned_state_words"] + right["returned_state_words"])
            io.need(len(successor) == 4 and all(len(x) == 256 for x in successor),
                    "four actual returned state byte fields")
            successors.append(successor)
        history = (() if case_id == "T4" else
                   ((0, initial),)+tuple((i+1, state) for i,state in enumerate(successors)))
        io.need(evidence["state_history_entries"] == history
                and evidence["retained_fast_state_words_field"] == (successors[-1] if successors else initial),
                "every post-hook successor joins its actual cursor")
        reads = 0 if case_id in ("T4", "T5") else steps
        io.need(evidence["consumed_input_history_entries"] ==
                tuple((i, blocks[0][i]["input_words"]) for i in range(reads)),
                "complete successful consumed ordinal prefix")
        state_prefixes += len(history)
        consumed += reads
        if good_terminal:
            decoder = [x for x in row["hooks"] if x["kind"] == "decoder"]
            io.need(len(decoder) == 1 and decoder[0]["outcome"] == "RETURNED_RETAINED"
                    and decoder[0]["output_words"] == evidence["terminal_decoder_words"]
                    == row["returned_decoder_words"], "actual original decoder output byte join")
            output_bytes += len(row["returned_decoder_words"])
    io.need(aggregate == expectations["aggregate_completed"]
            and state_prefixes == 165 and consumed == 157 and output_bytes == 71808,
            "complete full-menu work and raw-prefix counts")
    return dict(schema="hepta.input-bank.q2.saved-byte-join.v1",
                complete_tensor_values=48, complete_tensor_bytes=total,
                post_case_full_comparison_records=8, saved_state_prefixes=state_prefixes,
                consumed_prefixes=consumed, terminal_output_bytes=output_bytes,
                cases=8, recurrent_calls=158, individual_blocks=316, decoder_calls=3,
                new_Torch_or_model_calls_in_this_owner=0,
                after_parameter_byte_equality_is_worker_observation_not_reexecuted=True,
                aggregate_stream_work=aggregate)



def accept_original_inputs(data, report):
    """Recheck portable copied bytes; do not import either old executable owner."""
    need(type(report) is dict and not report, "fresh saved-input admission journal")
    report.update(status="STARTED", saved_storage_join=None, saved_scientific_join=None,
                  old_science_replayed=False, old_norms_recomputed=False)
    index, owner, worker = [unique_json(data[name]) for name in (
        "Q2_EVIDENCE_INDEX.json", "Q2_OWNER_RESULT.json", "Q2_WORKER_RESULT.json")]
    need(owner["status"] == worker["status"] == "PASS" and owner["worker_result"] == worker,
         "original owner/worker exact-object join")
    tree, storage = recover_copied_tree(data, index, owner)
    report["saved_storage_join"] = storage
    expectations = unique_json(data["SOURCE_EXPECTATIONS.json"])
    binding = unique_json(data["SOURCE_ORIGINAL_CONTEXT_BINDING.json"])
    joined = accept_saved_tree(tree, worker, expectations, binding)
    need(joined == owner["saved_scientific_join"], "original saved-byte join")
    report.update(saved_scientific_join=joined, status="COMPLETE",
                  normal_collection_completed=False,
                  missing_remote_source_was_not_replaced=True,
                  local_metadata_not_substituted_for_cloud_metadata=True)
    return tree["retained"]


def decimal_integer(text):
    need(type(text) is str and 0 < len(text) <= 5000, "bounded original decimal integer")
    negative = text.startswith("-")
    digits = text[1:] if negative else text
    need(digits and all("0" <= c <= "9" for c in digits) and
         (digits == "0" or digits[0] != "0") and not (negative and digits == "0"),
         "canonical decimal integer spelling")
    result = 0
    for start in range(0, len(digits), 9):
        part = digits[start:start+9]
        result = result*(10**len(part))+int(part)
        need(result.bit_length() <= 16384, "decimal integer bit cap")
    return -result if negative else result


def rational_pair(value):
    need(type(value) is list and len(value) == 2 and
         all(type(v) is str and 0 < len(v) <= 5000 for v in value),
         "original decimal rational pair")
    n, d = decimal_integer(value[0]), decimal_integer(value[1])
    need(d > 0 and max(n.bit_length(), d.bit_length()) <= 16384, "bounded rational pair")
    result = Q(n, d)
    need(result.numerator == n and result.denominator == d,
         "canonical original rational encoding")
    return result


def saved_norms(raw, ordinal, binding, row):
    obj = unique_json(raw)
    radius = (Q(0), Q(1, 1 << 24), Q(1, 1 << 32), Q(1, 1 << 40))[ordinal]
    need(obj["status"] == "BOUNDS_COMPLETE" and obj["ordinal"] == ordinal
         and rational_pair(obj["radius"]) == radius, "original four unchanged norm cases")
    src = obj["norms"]
    need(src["schema"] == "hepta.hcsn.parameter-norm-contract.v1"
         and src["binding_sha256"] ==
         "dee88b52266072b23d4261387383f7e690428543dba227214b515f2b0727d778"
         and src["generation"] == binding["generation"]
         and src["scope"] == "MATHEMATICAL_REAL_LIFT_ONLY"
         and set(src["tensors"]) == set(binding["tensor_identities"]),
         "complete old norm generation and registry")
    out = dict(src, tensors={})
    row.update(status="STARTED", ordinal=ordinal, radius=radius, tensors=[])
    for name, item in src["tensors"].items():
        ident = binding["tensor_identities"][name]
        need(item["shape"] == ident["shape"] and item["word_sha256"] == ident["sha256"],
             "saved norm original word identity")
        new = dict(item)
        for field in ("center_norm", "radius_norm", "upper_norm"):
            new[field] = rational_pair(item[field])
        columns = item["shape"][1] if len(item["shape"]) == 2 else 1
        need(new["center_norm"] >= 0 and new["radius_norm"] == columns*radius and
             new["upper_norm"] == new["center_norm"]+new["radius_norm"],
             "saved norm radius and exact upper algebra")
        out["tensors"][name] = new
        row["tensors"].append(name)
    need(len(out["tensors"]) == 48, "all48 saved norm rows")
    row.update(status="COMPLETE", new_norm_extractions=0)
    return out



def hex_fraction(value):
    need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
         "original exact hex fraction tag")
    n, d = value["numerator_hex"], value["denominator_hex"]
    need(type(n) is str and type(d) is str and len(n) <= 4100 and len(d) <= 4100,
         "bounded exact hex fraction spelling")
    a, b = int(n, 16), int(d, 16)
    need(b > 0 and max(a.bit_length(), b.bit_length()) <= 16384 and
         hex(a) == n and hex(b) == d, "canonical exact hex integers")
    result = Q(a, b)
    need(result.numerator == a and result.denominator == b, "reduced exact hex fraction")
    return result


def saved_global_rows(raw, report):
    obj = unique_json(raw)
    need(obj["schema"] == "hepta.hcsn.trunk-fixed12.v1" and
         obj["status"] == "COMPLETE" and len(obj["cases"]) == 12 and
         obj["calls_started"] == obj["calls_returned"] == 12,
         "original complete12 GLOBAL trace and actual returned count")
    rows = {}
    report.update(status="STARTED", cases=[], interface_mapping="original explicit candidate return fields")
    for item in obj["cases"]:
        key = (item["radius_index"], item["fixture"])
        need(key not in rows and key[0] in (0, 1, 2, 3) and key[1] in ("T0", "T1", "T2"),
             "all original GLOBAL case identities exactly once")
        need(item["status"] == "COMPLETE" and item["candidate_journal"]["status"] == "COMPLETE"
             and item["candidate_invocation_attempted"] is True and item["candidate_returned"] is True
             and item["candidate_journal"]["result"] == item["result"],
             "saved GLOBAL complete result copies equal before exact decoding")
        row = dict(item)
        row["radius"] = hex_fraction(item["radius"])
        result = dict(item["result"])
        for field in ("uniform_radius", "output_error"):
            result[field] = hex_fraction(result[field])
        journal = dict(item["candidate_journal"])
        journal["result"] = result
        journal["steps"] = []
        for step in item["candidate_journal"]["steps"]:
            decoded = dict(step)
            decoded["layer1_input_error"] = hex_fraction(step["layer1_input_error"])
            journal["steps"].append(decoded)
        row.update(result=result, candidate_journal=journal)
        rows[key] = row
        report["cases"].append(dict(radius_index=key[0], fixture=key[1],
            original_candidate_invocation_attempted=item["candidate_invocation_attempted"],
            original_candidate_returned=item["candidate_returned"]))
    need(set(rows) == {(r, c) for r in range(4) for c in ("T0", "T1", "T2")},
         "unchanged complete GLOBAL matrix")
    report.update(status="COMPLETE", old_core_calls=0)
    return rows


def prior_acceptance(data, result_raw, lineage_raw, report):
    result, lineage = unique_json(result_raw), unique_json(lineage_raw)
    report.update(status="STARTED", native_result=pin(result_raw), lineage=pin(lineage_raw))
    need(result["schema"] == "hepta.q2.portable-saved-and-modulus-actual.v1"
         and result["status"] == "PASS" and result["predicates_attempted"] ==
         result["predicates_passed"] == 191173 and not result["source_after_errors"]
         and result["source_before"] == result["source_after"] ==
         dict(bytes=18399, sha256="d26d75d0db3ec2f96a9c8c51ab9136889e4827d6cb671b3e20046fbcb52c7ba9"),
         "original native saved-only acceptance")
    need(lineage["schema"] == "hepta.q2.portable-verification-lineage.v1"
         and lineage["native_successor"]["result"] == pin(result_raw)
         and lineage["native_successor"]["source_unchanged"] == result["source_before"]
         and lineage["original_local"]["result"] == dict(bytes=21149,
             sha256="160cf1174decfe8da9b0fdbb72d579f80f154748171c0f21566370f4a645de59")
         and lineage["original_local"]["not_reconstructed"] is True,
         "distinct original and native acceptance histories")
    need(result["original_normal_collection_complete"] is False
         and lineage["collection_status"]["normal_collection_complete"] is False
         and lineage["collection_status"]["total_original_artifacts_verified"] == 25
         and lineage["collection_status"]["expected"] == 26
         and lineage["collection_status"]["missing"] == "Q2_SUBMITTED_SOURCE.original.py",
         "normal collection is still incomplete; source cache not fabricated")
    report["norms"] = []
    need(len(result["norm_runs"]) == len(lineage["cross_interpreter_norms"]) == 4,
         "all four original radius artifacts")
    for index in range(4):
        name = "PARAMETER_BOUNDS_%02d.private.json" % index
        observed = pin(data[name])
        native = result["norm_runs"][index]["artifact"]
        old = lineage["cross_interpreter_norms"][index]
        need(observed == {k: native[k] for k in ("bytes", "sha256")} ==
             {k: old[k] for k in ("bytes", "sha256")} and old["ordinal"] == index
             and old["equal"] is True, "same fixed old norm bytes in both accepted histories")
        report["norms"].append(dict(ordinal=index, **observed))
    report.update(status="COMPLETE", old_norm_extractions=0, old_modulus_calls=0,
                  old_predicate_count_is_historical_not_new_execution=True)
