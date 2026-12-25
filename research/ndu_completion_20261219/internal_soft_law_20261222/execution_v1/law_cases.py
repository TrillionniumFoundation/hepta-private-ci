"""Fourteen fixed law-only examples. Written for later authorized execution; no model."""
import struct
from fractions import Fraction
import saved_internal_law as s
from saved_law_catalog import finite_catalog

NAMES = (
    "deterministic_stop", "half_root", "deterministic_TI", "deterministic_IT",
    "deterministic_I", "positive_subnormal_keeps_one_cell",
    "incorrect_terminal_quality_rejected", "used_text_action_rejected",
    "nonfinite_node_rejected", "missing_member_rejected", "overlong_member_rejected",
    "second_row_rejected_before_node_work", "complete_same_catalog_is_not_physical",
    "constraint_ID_outside_P_rejected",
)


def pack(values):
    return struct.pack("<" + str(len(values)) + "d", *values)


def fixture():
    data = {}
    for name, (count, width) in s.NODE_SHAPES.items():
        data[name] = [v for _ in range(count) for v in [1.0] + [0.0] * (width - 1)]
    data["leaf_mass"] = [1.0] + [0.0] * 319
    data["leaf_pixel"] = [0.25] * 320
    data["leaf_quality"] = [0.0] * 320
    for k in range(320):
        token = k if k < 10 else (k - 210 if 210 <= k < 220 else k % 10)
        data["leaf_quality"][k] = 0.75 if token == 0 else 0.0
    # These are synthetic opaque saved words. No claim that exp matches quality/cost.
    data["leaf_exp"], data["leaf_argument"] = [1.0] * 320, [0.0] * 320
    data["table_metrics"], data["table_raw_MAC"] = [1.0, -0.75, 0.25, 6080.0 / 18000.0], [6080.0]
    return data


def encoded(data):
    return {name: pack(values) for name, values in data.items()}


def shift(data, index):
    data["leaf_mass"] = [0.0] * 320
    data["leaf_mass"][index] = 1.0
    cost = float(s.COSTS[index])
    data["table_raw_MAC"] = [cost]; data["table_metrics"][3] = cost / 18000.0


def check_row(payload, expected_cost, expected_quality, tickets):
    work = s.new_work(1)
    row = s.saved_row(payload, 0, work)
    assert row["qplus"] == (Fraction(1), -expected_quality, Fraction(1, 4), Fraction(expected_cost))
    assert row["expected_internal_tickets"] == tickets
    assert row["physical_status"].startswith("unresolved:")
    assert work["rows_attempted"] == work["rows_completed"] == 1
    assert work["node_calls"] == work["compiler_calls"] == 141 and work["node_weights"] == 570
    assert work["compiler_ratio_conversions"] == work["compiler_integer_divisions"] == 570
    assert work["words"] == 2175 and work["leaf_paths"] == 320
    assert work["integer_law_products"] == 1250 and work["integer_law_additions"] == 320
    assert work["grid_projections"] == 1600 and work["first_error"] is None
    return row, work


def expect_error(payload, code):
    work = s.new_work(1)
    try:
        s.saved_row(payload, 0, work)
    except ValueError as error:
        assert str(error) == code
        assert work["rows_completed"] == 0 and work["first_error"]["message"] == code
        return dict(expected_rejection=code, work=work)
    raise AssertionError("expected rejection was not raised")


def run_cases():
    reports = []
    data = fixture()
    row, work = check_row(encoded(data), 6080, Fraction(3, 4), 2)
    reports.append(dict(name=NAMES[0], work=work))
    data = fixture(); data["p0"][:2] = [0.5, 0.5]; data["leaf_mass"][:2] = [0.5, 0.5]
    data["table_metrics"][1] = -0.375
    _, work = check_row(encoded(data), 6080, Fraction(3, 8), 2)
    reports.append(dict(name=NAMES[1], work=work))
    data = fixture(); data["a0"][:3] = [0.0, 1.0, 0.0]
    data["at"][:3] = [0.0, 0.0, 1.0]; shift(data, 110)
    _, work = check_row(encoded(data), 14496, Fraction(3, 4), 4)
    reports.append(dict(name=NAMES[2], work=work))
    data = fixture(); data["a0"][:3] = [0.0, 0.0, 1.0]
    data["ai"][:3] = [0.0, 1.0, 0.0]; shift(data, 220)
    _, work = check_row(encoded(data), 14496, Fraction(3, 4), 4)
    reports.append(dict(name=NAMES[3], work=work))
    data = fixture(); data["a0"][:3] = [0.0, 0.0, 1.0]; shift(data, 210)
    _, work = check_row(encoded(data), 11296, Fraction(3, 4), 3)
    reports.append(dict(name=NAMES[4], work=work))
    data = fixture(); data["p0"][1] = float.fromhex("0x0.0000000000001p-1022")
    data["leaf_mass"][1] = data["p0"][1]
    _, work = check_row(encoded(data), 6080, Fraction(3 * (s.law.Q - 1), 4 * s.law.Q), 2)
    reports.append(dict(name=NAMES[5], work=work))
    data = fixture(); data["leaf_quality"][1] = 0.125
    reports.append(dict(name=NAMES[6], **expect_error(encoded(data), "incorrect_token_has_zero_quality")))
    data = fixture(); data["at"][:3] = [0.0, 1.0, 0.0]
    reports.append(dict(name=NAMES[7], **expect_error(encoded(data), "used_action_zero")))
    data = fixture(); data["p0"][0] = float("nan")
    reports.append(dict(name=NAMES[8], **expect_error(encoded(data), "finite_payload:p0")))
    payload = encoded(fixture()); del payload["leaf_argument"]
    reports.append(dict(name=NAMES[9], **expect_error(payload, "complete_snapshot_fields")))
    payload = encoded(fixture()); payload["p0"] += b"\0" * 8
    reports.append(dict(name=NAMES[10], **expect_error(payload, "exact_f64le_payload:p0")))
    work = s.new_work(1); s.saved_row(encoded(fixture()), 0, work)
    before = dict(work)
    try:
        s.saved_row(encoded(fixture()), 0, work)
    except ValueError as error:
        assert str(error) == "row_limit" and work == before
    else:
        raise AssertionError("second row admitted")
    reports.append(dict(name=NAMES[11], expected_rejection="row_limit", work=work))
    ids, cids = tuple(range(1078)), tuple(range(512))
    rows = {name: [row] * 1078 for name in ("initial_baseline", "mean600", "full_root600")}
    report = finite_catalog(ids, cids, rows)
    assert report["all_saved_word_rows_nonpositive"] and report["maximum_saved_exp_moment_ratio"] == 1
    assert not report["physical_accepted"] and report["certified_CE_interval"] is None
    assert len(report["C512_vertices"]) == 512 and all(all(v == 0 for v in item)
                                                    for item in report["C512_vertices"])
    reports.append(dict(name=NAMES[12], registered_work=report["registered_work"]))
    try:
        finite_catalog(ids, tuple(range(511)) + (10000,), rows)
    except ValueError as error:
        assert str(error) == "C_is_true_P_subset"
    else:
        raise AssertionError("unknown C ID admitted")
    reports.append(dict(name=NAMES[13], expected_rejection="C_is_true_P_subset"))
    assert tuple(item["name"] for item in reports) == NAMES
    return dict(schema="hepta.saved-internal-law.synthetic-cases.v1", passed=True,
                names=NAMES, reports=reports, model_calls=0, exp_calls=0, log_calls=0)
