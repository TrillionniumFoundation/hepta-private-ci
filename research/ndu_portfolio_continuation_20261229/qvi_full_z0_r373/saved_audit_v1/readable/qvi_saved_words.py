"""Exact saved-u64 relations. This module never executes QVI or floating arithmetic."""
import hashlib
import struct

TICKS = (80, 80, 80, 80, 16, 16)
IDS = ("dev_0000_a", "dev_1494_a", "dev_0000_b", "dev_1494_b",
       "teacher_input_0", "teacher_input_1")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def words(raw):
    need(len(raw) % 8 == 0, "whole u64 words")
    return tuple(v[0] for v in struct.iter_unpack("<Q", raw))


def parse_inputs(raw):
    need(len(raw) == 14112 and raw[:8] == b"HEADIN01", "input original shape")
    need(struct.unpack_from(">6I", raw, 8) == TICKS, "input original lengths")
    result, pos = [], 32
    for n in TICKS:
        result.append(words(raw[pos:pos + n * 40]))
        pos += n * 40
    need(pos == len(raw), "input byte accounting")
    return result


def parse_group(raw, index):
    n, mode = TICKS[index % 6], index // 6
    cuts = sorted(set((0, 1, 7, 8, 9, n // 2, n - 1, n)))
    layout = [(1, None), (10, 0), (11, n), (12, n), (13, None)]
    for j, cut in enumerate(cuts):
        layout.extend(((100 + 2 * j, cut), (101 + 2 * j, cut)))
    layout.extend(((200, n), (201, None)))
    records, descriptions, pos = {}, [], 0
    for tag, cursor in layout:
        need(pos + 16 <= len(raw), "record header")
        observed, count = struct.unpack_from("<QQ", raw, pos)
        start, pos = pos, pos + 16
        trace = (n if cursor is None else cursor) if mode else 0
        expected = 429 + 448 * trace if cursor is None else 591 + 5 * n + 448 * trace
        need(observed == tag and count == expected, "frozen record ordering and dimensions")
        end = pos + count * 8
        need(end <= len(raw), "complete record body")
        row = words(raw[pos:end])
        if cursor is None:
            need(row[428] == trace, "output trace length word")
            float_parts = (row[:428], row[429:])
        else:
            need(row[:10] == (1, cursor, cursor, cursor, n, n - cursor,
                             int(cursor == n), 0, mode, n), "inspection integer header")
            trace_index = 590 + 5 * n
            need(row[trace_index] == trace, "inspection trace length word")
            float_parts = (row[10:trace_index], row[trace_index + 1:])
        finite_count = 0
        for part in float_parts:
            for word in part:
                need(((word >> 52) & 2047) != 2047, "nonfinite saved float word")
                finite_count += 1
        records[tag] = row
        descriptions.append({"tag": tag, "cursor": cursor, "words": count,
                             "offset": start, "record_bytes": end - start,
                             "finite_float_words_checked": finite_count,
                             "record_sha256": hashlib.sha256(raw[start:end]).hexdigest()})
        pos = end
    need(pos == len(raw), "no extra or missing record bytes")
    return records, cuts, descriptions


class Relations:
    def __init__(self):
        self.rows = []
        self.words = {"direct_original_relation": 0, "additional_binding_relation": 0,
                      "additional_cross_path_relation": 0, "additional_trace_relation": 0}
        self.failures = 0

    def same(self, name, left, right, kind, provenance):
        need(kind in self.words, "relation classification")
        row = {"name": name, "kind": kind, "provenance": provenance,
               "left_words": len(left), "right_words": len(right),
               "mismatch_count": 0, "first_mismatches": []}
        for index, (a, b) in enumerate(zip(left, right)):
            self.words[kind] += 1
            if a != b:
                row["mismatch_count"] += 1
                if len(row["first_mismatches"]) < 16:
                    row["first_mismatches"].append({"index": index, "left_hex": "%016x" % a,
                                                    "right_hex": "%016x" % b})
        row["ok"] = len(left) == len(right) and row["mismatch_count"] == 0
        self.failures += int(not row["ok"])
        self.rows.append(row)


def audit(groups, inputs, model, progress=None):
    need(len(groups) == 12, "twelve raw groups")
    need(len(model) == 1526 and model[:8] == b"HCSNQ001", "bound model shape")
    parameters = words(model[198:])
    need(len(parameters) == 166, "all serialized model parameter words")
    case_words = parse_inputs(inputs)
    for word in parameters + tuple(w for row in case_words for w in row):
        need(((word >> 52) & 2047) != 2047, "finite original parameter/input")
    parsed, reports, checks, unavailable = [], [], Relations(), []
    total_records, total_bytes = 0, 0
    progress = {} if progress is None else progress
    progress.update({"complete": False, "groups": reports, "relations": checks.rows,
                     "word_counts": checks.words, "unreplayed_temporal_checks": unavailable})
    for index, raw in enumerate(groups):
        progress["current_group_started"] = index
        record, cuts, descriptions = parse_group(raw, index)
        parsed.append(record)
        n, mode = TICKS[index % 6], index // 6
        total_records += len(record)
        total_bytes += len(raw)
        prefix, state_start, trace_index = "g%02d:" % index, 176 + 5 * n, 590 + 5 * n
        cache = lambda row: row[176:176 + 5 * n]
        same = lambda name, a, b, kind, why: checks.same(prefix + name, a, b, kind, why)
        direct, extra = "direct_original_relation", "additional_binding_relation"
        same("whole_owned_cache", cache(record[10]), case_words[index % 6], direct,
             "saved whole initial cache versus original input words")
        same("whole_completed_guards", record[11], record[12], direct,
             "whole inspection saved before and after completed guards")
        same("reference_whole_output", record[1], record[13], direct, "saved complete Output words")
        same("split_owned_cache", cache(record[100]), case_words[index % 6], direct,
             "saved cut-zero cache versus original input words")
        for label in ("initial guards leave state", "early copy leaves source state"):
            unavailable.append({"group": index, "original_label": label,
                                "original_words": 591 + 5 * n, "replayed": False,
                                "reason": "original transient before/after snapshots were not separately persisted"})
        same("whole_initial_vs_split_cut_zero", record[10], record[100],
             "additional_cross_path_relation",
             "two saved path endpoints; does not replay either unavailable temporal guard")
        for j, cut in enumerate(cuts):
            same("checkpoint_resume_%d" % cut, record[100 + 2 * j], record[101 + 2 * j],
                 direct, "two complete snapshots saved around this actual checkpoint/resume")
        same("split_completed_guards", record[101 + 2 * (len(cuts) - 1)], record[200], direct,
             "last resumed complete state versus saved state after completed guards")
        same("reference_split_output", record[1], record[201], direct, "saved complete Output words")
        same("whole_split_output", record[13], record[201], direct, "saved complete Output words")
        for tag, row in record.items():
            if tag in (1, 13, 201):
                continue
            same("model_binding_%d" % tag, row[10:176], parameters, extra,
                 "every saved inspection keeps all 166 original model words")
            same("cache_binding_%d" % tag, cache(row), case_words[index % 6], extra,
                 "every saved inspection keeps the full original owned input cache")
            cursor = row[1]
            if mode:
                same("reference_trace_prefix_%d" % tag, row[trace_index + 1:],
                     record[1][429:429 + cursor * 448], "additional_trace_relation",
                     "all retained state/observation/drive/target/velocity/event words in the saved prefix")
                if cursor:
                    at = 429 + (cursor - 1) * 448
                    same("reference_step_state_%d" % tag, row[state_start:state_start + 400],
                         record[1][at:at + 400], "additional_trace_relation",
                         "complete 400-word current state against the corresponding saved reference step")
        for final_tag, output_tag in ((12, 13), (200, 201)):
            final, output = record[final_tag], record[output_tag]
            same("final_state_to_output_%d" % final_tag, final[state_start:state_start + 400],
                 output[:400], "additional_trace_relation", "finish preserves the full saved state")
            same("final_events_diagnostics_%d" % final_tag,
                 final[state_start + 404:state_start + 414], output[418:428],
                 "additional_trace_relation", "finish preserves event accumulators and both diagnostics")
            same("final_trace_to_output_%d" % final_tag, final[trace_index + 1:], output[429:],
                 "additional_trace_relation", "finish preserves the full retained trace")
        reports.append({"index": index, "case_id": IDS[index % 6], "mode": mode, "n": n,
                        "records": descriptions, "bytes": len(raw),
                        "sha256": hashlib.sha256(raw).hexdigest()})
    for j in range(6):
        checks.same("omit_retain_core_%d" % j, parsed[j][1][:428], parsed[j + 6][1][:428],
                    "direct_original_relation", "all saved reference core Output words")
    need((total_records, total_bytes) == (268, 16577568), "complete raw menu")
    need(checks.words["direct_original_relation"] == 1368552, "direct comparison accounting")
    need(checks.words["additional_binding_relation"] == 108272, "complete model/cache binding words")
    need(checks.words["additional_cross_path_relation"] == 10612, "separate cross-path accounting")
    need(checks.words["additional_trace_relation"] == 1740688, "complete saved trace relationships")
    need(len(checks.rows) == 944, "all fixed saved relations")
    finite_checked = sum(row["finite_float_words_checked"] for group in reports for row in group["records"])
    need(finite_checked == 2069072, "every persisted float word classified")
    missing = sum(row["original_words"] for row in unavailable)
    need(len(unavailable) == 24 and missing == 21224, "unavailable temporal evidence accounting")
    need(checks.words["direct_original_relation"] + missing == 1389776,
         "original reported comparison accounting")
    need(sum(row["kind"] == "direct_original_relation" for row in checks.rows) == 182,
         "direct saved relation count")
    need(sum(row["kind"] == "additional_binding_relation" for row in checks.rows) == 464,
         "additional binding relation count")
    progress.update({"complete": True, "groups": reports, "relations": checks.rows, "word_counts": checks.words,
            "relation_count": len(checks.rows), "failures": checks.failures,
            "unreplayed_temporal_checks": unavailable,
            "original_reported_word_comparisons": 1389776,
            "independently_replayed_original_word_comparisons": 1368552,
            "unreplayed_original_word_comparisons": 21224,
            "raw_record_count": total_records, "raw_bytes": total_bytes,
            "persisted_finite_float_words_checked": finite_checked,
            "new_model_native_root_oracle_calls": 0,
            "scope": "exact saved words and bindings; no numerical dynamics or negative-begin re-execution"})
    return progress
