"""Six declared exact cases; the original reference does not call the streaming kernel."""
from fractions import Fraction as F
import time

PLAN = {"cases": 6, "checks": 59, "checks_by_case": [8, 10, 12, 6, 8, 15],
        "bits": 160, "actual_rows": 512, "actual_original_aggregations": 1,
        "actual_streaming_aggregations": 1, "model_calls": 0, "npz_decodes": 0,
        "rng_calls": 0, "maximum_exact_record_bits": 2097152,
        "maximum_output_json_bytes": 33554432, "timeout_seconds": 120,
        "memory_max_bytes": 536870912}
D = 1 << 160


def exact(value):
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > PLAN["maximum_exact_record_bits"]:
        raise ValueError("bounded_exact_output")
    return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator),
                numerator_bits=abs(value.numerator).bit_length(), denominator_bits=value.denominator.bit_length())


def reference(rows, lower):
    error = F(728, 5) * sum((row[1] for row in rows), F(0)) / len(rows)
    qbound = sum((q for row in rows for q in row[2]), F(0)) / len(rows)
    return dict(error=error, qbound=qbound, transferred=lower - error - qbound)


def ceiling_oracle(value):
    quotient, remainder = divmod(value.numerator, value.denominator)
    return quotient + int(remainder != 0)


def evidence(old, new):
    return {name: dict(original=exact(old[name]), conservative=exact(new[name]),
                       conservative_minus_original=exact(new[name] - old[name])) for name in old}


class Cases:
    def __init__(self):
        self.records, self.checks = [], 0

    def begin(self, name):
        row = dict(name=name, checks=[], complete=False)
        self.records.append(row)
        def check(label, ok):
            self.checks += 1
            row["checks"].append(dict(name=label, passed=bool(ok)))
            if not ok:
                raise AssertionError(name + ":" + label)
        return row, check

    @staticmethod
    def rejects(action):
        try:
            action()
        except (ValueError, TypeError, ZeroDivisionError):
            return True
        return False


def synthetic(kernel, cases):
    row, check = cases.begin("S1_grid_and_zero")
    data = ((0, F(0), (F(0), F(0))), (1, F(5, 1456), (F(1, 4), F(0))),
            (2, F(5, 728), (F(1), F(0))))
    a = kernel.aggregate(data, (0, 1, 2)); old = reference(data, F(1)); new = kernel.values(a, F(1))
    check("three_rows", a["count"] == 3)
    check("six_upward_divisions", a["upward_divisions"] == 6)
    check("error_integer", a["error_sum"] == 3 * D // 2)
    check("q_integer", a["q_sum"] == 5 * D // 4)
    check("exact_error", new["error"] == old["error"] == F(1, 2))
    check("exact_q", new["qbound"] == old["qbound"] == F(5, 12))
    check("exact_transferred", new["transferred"] == old["transferred"] == F(1, 12))
    check("zero_added_margin", new["error"] - old["error"] + new["qbound"] - old["qbound"] == 0)
    row.update(complete=True, values=evidence(old, new), summary=a)

    row, check = cases.begin("S2_nongrid")
    data2 = ((0, F(5, 2184), (F(1, 7), F(0))),)
    a = kernel.aggregate(data2, (0,)); old = reference(data2, F(1)); new = kernel.values(a, F(1))
    check("one_row", a["count"] == 1)
    check("two_upward_divisions", a["upward_divisions"] == 2)
    check("reference_error", old["error"] == F(1, 3))
    check("reference_q", old["qbound"] == F(1, 7))
    check("reference_transferred", old["transferred"] == F(11, 21))
    check("error_integer", a["error_sum"] == (D + 2) // 3)
    check("q_integer", a["q_sum"] == (D + 5) // 7)
    check("error_margin", new["error"] - old["error"] == F(2, 3 * D))
    check("q_margin", new["qbound"] - old["qbound"] == F(5, 7 * D))
    check("transferred_margin", new["transferred"] == F(11, 21) - F(29, 21 * D))
    row.update(complete=True, values=evidence(old, new), summary=a)

    row, check = cases.begin("S3_chunks_and_identity")
    cycle = data + data2
    data3 = tuple((i, cycle[i % 4][1], cycle[i % 4][2]) for i in range(512))
    expected = tuple(range(512)); edges = (0, 1, 128, 256, 511, 512)
    whole = kernel.aggregate(data3, expected)
    chunks = [kernel.aggregate(data3[a:b], expected[a:b]) for a, b in zip(edges, edges[1:])]
    joined = kernel.merge(chunks, expected); old = reference(data3, F(1)); new = kernel.values(whole, F(1))
    check("512_rows", whole["count"] == 512)
    check("1024_divisions", whole["upward_divisions"] == 1024)
    check("integer_merge_identity", joined == whole)
    check("all_unique_keys", whole["keys"] == expected)
    check("error_upper", 0 <= new["error"] - old["error"] < F(1, D))
    check("q_upper", 0 <= new["qbound"] - old["qbound"] < F(1, D))
    check("strict_transferred_bound", old["transferred"] - F(2, D) < new["transferred"] <= old["transferred"])
    check("reject_511_rows", cases.rejects(lambda: kernel.aggregate(data3[:-1], expected)))
    check("reject_duplicate_key", cases.rejects(lambda: kernel.aggregate(data3[:-1] + (data3[0],), expected)))
    check("reject_missing_endpoint", cases.rejects(lambda: kernel.aggregate(((0, F(0), (F(0),)),), (0,))))
    check("reject_overlapping_chunks", cases.rejects(lambda: kernel.merge(chunks + [chunks[-1]], expected)))
    check("reject_missing_chunk", cases.rejects(lambda: kernel.merge(chunks[:-1], expected)))
    row.update(complete=True, values=evidence(old, new), summary=whole, fixed_chunk_edges=edges)

    row, check = cases.begin("S4_conservative_rejection")
    data4 = ((0, F(5, 2184), (F(0), F(0))),); lower = F(1, 3) + F(1, 3 * D)
    old = reference(data4, lower); new = kernel.values(kernel.aggregate(data4, (0,)), lower)
    check("original_exact_margin", old["transferred"] == F(1, 3 * D))
    check("conservative_exact_margin", new["transferred"] == -F(1, 3 * D))
    check("original_accepts_transfer_gate", old["transferred"] > 0)
    check("conservative_rejects_transfer_gate", new["transferred"] <= 0)
    check("exact_difference", old["transferred"] - new["transferred"] == F(2, 3 * D))
    check("strict_general_bound", old["transferred"] - F(2, D) < new["transferred"] <= old["transferred"])
    row.update(complete=True, values=evidence(old, new), negative_result="conservative_false_rejection")

    row, check = cases.begin("S5_invalid_inputs")
    bad = [("negative_d", ((0, F(-1), (F(0), F(0))),)),
           ("negative_left_q", ((0, F(0), (F(-1), F(0))),)),
           ("negative_right_q", ((0, F(0), (F(0), F(-1))),)),
           ("nonrational_d", ((0, 0.0, (F(0), F(0))),)),
           ("nonrational_q", ((0, F(0), (0.0, F(0))),))]
    for name, bad_rows in bad:
        check(name, cases.rejects(lambda r=bad_rows: kernel.aggregate(r, (0,))))
    check("zero_denominator_at_input_parse", cases.rejects(lambda: F(1, 0)))
    check("unknown_row_domain", cases.rejects(lambda: kernel.aggregate((), None)))
    check("empty_row_domain", cases.rejects(lambda: kernel.aggregate((), ())))
    row.update(complete=True, rejected_inputs=[name for name, _ in bad] +
               ["zero_denominator", "unknown_row_domain", "empty_row_domain"])


def actual(kernel, cases, parsed_rows, lower, fixture):
    row, check = cases.begin("S6_actual_512_saved_rows")
    check("complete_ordered_keys", len(parsed_rows) == 512 and tuple(r[0] for r in parsed_rows) == tuple(range(512)))
    def read_reference(name):
        r = fixture[name]
        return F(int(r["numerator_hex"], 16), int(r["denominator_hex"], 16))
    check("same_saved_LB", lower == read_reference("lower"))
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    old = reference(parsed_rows, lower)
    old_time = dict(wall_ns=time.perf_counter_ns()-wall, cpu_ns=time.process_time_ns()-cpu)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    summary = kernel.aggregate(parsed_rows, tuple(range(512))); new = kernel.values(summary, lower)
    new_time = dict(wall_ns=time.perf_counter_ns()-wall, cpu_ns=time.process_time_ns()-cpu)
    check("original_error_fixture", old["error"] == read_reference("error"))
    check("original_q_fixture", old["qbound"] == read_reference("qbound"))
    check("original_transferred_fixture", old["transferred"] == read_reference("transferred"))
    check("512_new_rows", summary["count"] == 512)
    check("1024_new_divisions", summary["upward_divisions"] == 1024)
    check("error_upper", 0 <= new["error"] - old["error"] < F(1, D))
    check("q_upper", 0 <= new["qbound"] - old["qbound"] < F(1, D))
    check("strict_transferred_bound", old["transferred"] - F(2, D) < new["transferred"] <= old["transferred"])
    check("error_dyadic_denominator", (512 * D) % new["error"].denominator == 0)
    check("q_dyadic_denominator", (512 * D) % new["qbound"].denominator == 0)
    check("new_acceptance_implies_old", not (new["transferred"] > 0) or old["transferred"] > 0)
    max_error = max(F(728, 5) * r[1] for r in parsed_rows)
    max_q = max(sum(r[2], F(0)) for r in parsed_rows)
    check("numerator_error_bound", summary["error_sum"] <= 512 * ceiling_oracle(D * max_error))
    check("numerator_q_bound", summary["q_sum"] <= 512 * ceiling_oracle(D * max_q))
    row.update(complete=True, values=evidence(old, new), summary=summary,
               transfer_gate_original=old["transferred"] > 0, transfer_gate_conservative=new["transferred"] > 0,
               actual_original_aggregations=1, actual_streaming_aggregations=1,
               original_aggregation_time=old_time, streaming_aggregation_time=new_time,
               timing_scope="Same parsed rows, original first and streaming second once; excludes parsing, comparison, and output.")
