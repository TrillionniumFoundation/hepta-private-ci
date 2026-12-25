"""Fixed visible-input admission for the published conditional Q32 law; no I/O."""
import hashlib
import json
import struct
from fractions import Fraction
from saved_internal_law import need, bounded
from saved_law_catalog import identity

ROOT_DEN = 1 << 32
COUNTS = ((ROOT_DEN, 0), (3527918890, 767048406))
FEATURE_PIN = (31736, "9eb180178edc000d92eeac359163cddc219b8a6e77ba0dabba47b318f9877124")
Q32_PIN = (80492, "bdf387fe330a4ec900fe41d4b7c4182902442c10c9c15df9cc9462bc6edfab4b")
P_X_PIN = (551936, "ff8bd719bd46968da8e8c581d79913d8d8475c9bfcca241b41ea595952333eee")
C_X_PIN = (262144, "be644545fc4492c3c8f59e9826a6e6145c95635cab32bd345702ef33be25efcd")
FIVE = ("saved_exp_moment", "negative_quality", "pixel",
        "normalized_linear_MAC", "raw_linear_MAC")


def exact_pair(value):
    need(type(value) is list and len(value) == 2
         and all(type(v) is str and 0 < len(v) <= 1300 for v in value),
         "frozen_rational_pair")
    return bounded(Fraction(int(value[0]), int(value[1])))


def visible_bits(raw, count):
    need(type(count) is int and 1 <= count <= 1078
         and type(raw) is bytes and len(raw) == count * 128 * 4,
         "visible_f32_C_payload")
    result = []
    for row in range(count):
        word = struct.unpack_from("<I", raw, (row * 128 + 64) * 4)[0]
        need(word in (0, 0x3f800000), "visible_column_is_exact_binary_bit")
        result.append(0 if word == 0 else 1)
    return tuple(result)


def fixed_bytes(raw, expected, record):
    need(type(raw) is bytes and len(raw) == expected[0], "fixed_input_bytes")
    need(record["hash_bytes_reserved"] + len(raw) <= 926308, "fixed_hash_byte_cap")
    record["hash_bytes_reserved"] += len(raw)
    actual = hashlib.sha256(raw).hexdigest()
    record["hash_bytes_completed"] += len(raw)
    record["hashes_completed"] += 1
    need(actual == expected[1], "complete_fixed_input_SHA")


def admit(train_ids, constraint_ids, feature_raw, q32_raw, p_x, c_x, record):
    ids = identity(train_ids, 1078, "P1078")
    cids = identity(constraint_ids, 512, "C512")
    for raw, expected in ((feature_raw, FEATURE_PIN), (q32_raw, Q32_PIN),
                          (p_x, P_X_PIN), (c_x, C_X_PIN)):
        fixed_bytes(raw, expected, record)
    feature, actual = json.loads(feature_raw), json.loads(q32_raw)
    need(feature["schema"] == "hepta.visibility-bit.partition.v1"
         and feature["status"] == "complete"
         and tuple(feature["P_ids"]) == ids and tuple(feature["C_ids"]) == cids,
         "fixed_feature_and_true_ID_order")
    need(feature["feature"] == dict(ID_used_as_feature=False, column_zero_based=64,
         selection_time="before complete policy", source="original request x",
         states=[0, 1], target_label_decoded=False), "selection_before_policy_on_visible_x")
    lookup = {value: i for i, value in enumerate(ids)}
    need(all(value in lookup for value in cids), "C_is_true_P_subset")
    indices = tuple(lookup[value] for value in cids)
    states = {}
    for name, raw, count, expected_counts in (("P", p_x, 1078, [303, 775]),
                                             ("C", c_x, 512, [134, 378])):
        array = feature["arrays"][name]["x"]
        need(array["dtype"] == "<f4" and array["shape"] == [count, 128]
             and array["fortran_order"] is False
             and array["canonical_C"] == array["payload"], "fixed_visible_layout")
        states[name] = visible_bits(raw, count)
        record["visible_words_checked"] += count
        partition = feature["partitions"][name]
        need(list(states[name]) == partition["bits"] and partition["counts"] == expected_counts
             and [states[name].count(v) for v in (0, 1)] == expected_counts
             and partition["words_u32_hex"] ==
                 ["00000000" if v == 0 else "3f800000" for v in states[name]],
             "observed_words_match_frozen_feature")
    pp, cc = memoryview(p_x), memoryview(c_x)
    for j, i in enumerate(indices):
        need(cc[j * 512:(j + 1) * 512] == pp[i * 512:(i + 1) * 512]
             and states["C"][j] == states["P"][i], "complete_visible_C_to_P_row_join")
        record["C_rows_joined"] += 1
    need(actual["schema"] == "hepta.visibility32.qualification-and-fixed-table.v1"
         and actual["passed"] is True and actual["first_error"] is None
         and actual["actual_status"] == "exact_saved_two_state_Q32_feasible",
         "published_conditional_Q32_result")
    certified = actual["actual"]
    need(certified["passed"] is True and certified["first_error"] is None
         and certified["schema"] == "hepta.visibility-conditional12.q32-fixed-pair.v1"
         and certified["inputs"]["feature"] == dict(bytes=FEATURE_PIN[0], sha256=FEATURE_PIN[1]),
         "same_feature_in_actual_Q32")
    need(certified["root_law"]["complete_policy_only"] is True
         and certified["root_law"]["uniform_conditional_on_input_required"] is True
         and certified["root_law"]["ticket_generation_here"] is False, "complete_conditional_root_law")
    rounded = certified["progress"]["rounded"]
    expected = [["0", str(ROOT_DEN), "0", "0", "0", "0", "0"],
                ["0", "3527918890", "767048406", "0", "0", "0", "0"]]
    need(rounded["weights_numerators"] == expected
         and rounded["weights_denominator"] == str(ROOT_DEN)
         and rounded["primal_verified"] is True
         and rounded["all_four_metrics_and_raw_MAC_feasible"] is True,
         "fixed_two_state_whole_policy_counts")
    return ids, cids, indices, states["P"], rounded
