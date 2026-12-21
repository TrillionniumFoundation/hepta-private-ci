"""Independent signed-kappa endpoint and represented-model data checks.

Only finite saved bytes and exact rational data are consumed. This module does
not import or call the producer, neural model, codec, optimizer, native VJP or
root solver. A represented-model check does not prove its neural linearization.
"""
from array import array
from fractions import Fraction as F
import hashlib
import math
import struct
import sys

CHECKS = 0
P = 827123
ROW_BYTES = 3308492
DIRECTION_BYTES = 6616984
SHAPES = (
    ("adapter_w", (4, 4, 768)), ("adapter_b", (4, 4)),
    ("flow1_w", (32, 44)), ("flow1_b", (32,)),
    ("flow2_w", (16, 32)), ("flow2_b", (16,)),
    ("policy_w", (5, 22)), ("policy_b", (5,)),
    ("head0_w", (16448, 16)), ("head0_b", (16448,)),
    ("head1_w", (3072, 16)), ("head1_b", (3072,)),
    ("head2_w", (16000, 16)), ("head2_b", (16000,)),
    ("head3_w", (12288, 16)), ("head3_b", (12288,)),
)
PROTECTED = ((0, 12288, "adapter_w"), (12288, 12304, "adapter_b"),
             (14387, 277555, "head0_w"), (277555, 294003, "head0_b"))
PROTECTED_NAMES = tuple(row[2] for row in PROTECTED)
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
LAMBDAS = (1.0, 0.5, 0.25)
WORK = {"protected_endpoint_words": 0, "free_endpoint_RNE_words": 0,
        "all_endpoint_words": 0, "unique_matrix_words": 0, "scientific_model_rows": 0,
        "exact_coordinate_scale_checks": 0, "row_norm_square_terms": 0,
        "row_divisor_comparisons": 0, "exact_row_word_checks": 0,
        "model_primal_weak_dual_products": 0, "cleanup_directed_words": 0,
        "solver_steps_bound_without_replay": 0, "anchor_parameter_words": 0,
        "filter_reference_rows": 0}


class DataMismatch(ValueError):
    pass


def need(ok, reason):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise DataMismatch(reason)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def pair(value):
    value = F(value)
    return [str(value.numerator), str(value.denominator)]

def fraction(value):
    need(type(value) in (list, tuple) and len(value) == 2, "rational pair")
    need(all(type(x) is str and 1 <= len(x) <= 4096 for x in value), "bounded decimal rational components")
    return F(int(value[0]), int(value[1]))

def tick(callback, phase, count):
    if callback is not None:
        callback(phase, count)

def layout():
    result, offset = [], 0
    for name, shape in SHAPES:
        size = 4 * math.prod(shape)
        result.append({"name": name, "shape": list(shape), "offset": offset, "bytes": size})
        offset += size
    need(offset == ROW_BYTES, "original full sixteen-block layout")
    return result

def words(kind, raw):
    result = array(kind)
    result.frombytes(raw)
    need(result.itemsize == {"f": 4, "I": 4, "d": 8, "Q": 8}[kind], "word width")
    if sys.byteorder != "little":
        result.byteswap()
    return result

def doubles_raw(values):
    result = array("d", values)
    need(result.itemsize == 8, "binary64 width")
    if sys.byteorder != "little":
        result.byteswap()
    return result.tobytes()

def f32_units(word):
    exponent, mantissa = (word >> 23) & 255, word & 0x7fffff
    need(exponent != 255, "finite F32")
    value = mantissa if exponent == 0 else (0x800000 | mantissa) << (exponent - 1)
    return -value if word >> 31 else value

def rne_shift(value, shift):
    if shift <= 0:
        return value << -shift
    quotient, remainder = divmod(value, 1 << shift)
    half = 1 << (shift - 1)
    return quotient + int(remainder > half or (remainder == half and quotient & 1))

def rne_f32(value):
    need(math.isfinite(value), "finite pre-RNE value")
    numerator, denominator = value.as_integer_ratio()
    power = denominator.bit_length() - 1
    sign = (struct.unpack("<Q", struct.pack("<d", value))[0] >> 63) << 31
    integer = abs(numerator)
    if not integer:
        return sign
    shift = max(power - 149, integer.bit_length() - 24)
    significand = rne_shift(integer, shift)
    if not significand:
        return sign
    if significand == 1 << 24:
        significand >>= 1
        shift += 1
    if significand < 1 << 23:
        need(shift == power - 149, "F32 subnormal quantum")
        return sign | significand
    exponent = shift - power + 150
    need(1 <= exponent < 255, "finite F32 exponent")
    return sign | (exponent << 23) | (significand - (1 << 23))

def f32_value(word):
    exponent, significand = (word >> 23) & 255, word & 0x7fffff
    need(exponent != 255, "finite F32 conversion")
    if exponent:
        significand |= 1 << 23
    value = math.ldexp(float(significand), exponent - 150 if exponent else -149)
    return -value if word >> 31 else value

def verify_endpoint(index, baseline, baseline_sha, direction_raw, candidate, candidate_sha, budget=None):
    need(type(index) is int and 0 <= index < 3, "fixed lambda index")
    need(type(baseline) is bytes and len(baseline) == ROW_BYTES and digest(baseline) == baseline_sha,
         "full original baseline binding")
    need(type(candidate) is bytes and len(candidate) == ROW_BYTES and digest(candidate) == candidate_sha,
         "full frozen endpoint binding")
    need(type(direction_raw) is bytes and len(direction_raw) == DIRECTION_BYTES, "whole saved F64 direction")
    before_words, after_words = words("I", baseline), words("I", candidate)
    direction = words("d", direction_raw)
    layout_rows = layout()
    by_name = {row["name"]: row for row in layout_rows}
    for left, right, name in PROTECTED:
        need(by_name[name]["offset"] == 4 * left and by_name[name]["bytes"] == 4 * (right - left),
             "protected ranges are the original four complete parameter blocks")
    step = LAMBDAS[index]
    blocks, protected = [], []
    changed = nonzero = clipped = squared = largest = 0
    for block in layout_rows:
        fixed = block["name"] in PROTECTED_NAMES
        start, stop = block["offset"] // 4, (block["offset"] + block["bytes"]) // 4
        row_changed = row_nonzero = row_clipped = row_squared = row_largest = 0
        for i in range(start, stop):
            before_value = f32_value(before_words[i])
            need(abs(before_value) <= 4 and math.isfinite(direction[i]), "finite original box4/direction")
            if fixed:
                need(direction[i] == 0.0 and after_words[i] == before_words[i],
                     "protected word is original bytes, including sign of zero; no add-zero")
                was_clipped = False
                WORK["protected_endpoint_words"] += 1
            else:
                product = step * direction[i]
                updated = before_value + product
                need(math.isfinite(product) and math.isfinite(updated), "two distinct finite F64 operations")
                was_clipped = updated > 4.0 or updated < -4.0
                bounded = 4.0 if updated > 4.0 else -4.0 if updated < -4.0 else updated
                need(rne_f32(bounded) == after_words[i], "independent software F32 nearest-even free word")
                WORK["free_endpoint_RNE_words"] += 1
            after_value = f32_value(after_words[i])
            need(abs(after_value) <= 4, "actual full checkpoint box4")
            difference = f32_units(after_words[i]) - f32_units(before_words[i])
            row_changed += int(after_words[i] != before_words[i])
            row_nonzero += int(difference != 0)
            row_clipped += int(was_clipped)
            row_squared += difference * difference
            row_largest = max(row_largest, abs(difference))
            WORK["all_endpoint_words"] += 1
            if i % 16384 == 0:
                tick(budget, "endpoint_words", index * P + i)
        changed += row_changed
        nonzero += row_nonzero
        clipped += row_clipped
        squared += row_squared
        largest = max(largest, row_largest)
        blocks.append({**block, "changed_bit_words": row_changed, "nonzero_numeric_edits": row_nonzero,
                       "clipped_before_RNE_words": row_clipped, "protected_original_bytes": fixed,
                       "edit_l2_squared": pair(F(row_squared, 1 << 298)),
                       "edit_linf": pair(F(row_largest, 1 << 149))})
        if fixed:
            raw = baseline[4 * start:4 * stop]
            need(candidate[4 * start:4 * stop] == raw, "whole protected block byte equality")
            protected.append({"name": block["name"], "offset_words": start, "parameter_words": stop - start,
                              "bytes": len(raw), "sha256": digest(raw), "original_bytes_preserved": True})
    actual_squared = F(squared, 1 << 298)
    return {"schema": "phase-I-signed-kappa-endpoint-bytes.v1", "normal": True, "index": index,
            "lambda_f64_hex": struct.pack("<d", step).hex(), "baseline_sha256": baseline_sha,
            "direction_sha256": digest(direction_raw), "checkpoint_sha256": candidate_sha,
            "verified_parameter_words": P, "protected_words_checked": 291920, "free_RNE_words_checked": 535203,
            "changed_bit_words": changed, "nonzero_numeric_edits": nonzero, "clipped_before_RNE_words": clipped,
            "edit_l2_squared": pair(actual_squared), "actual_L2_at_most_one_eighth": actual_squared <= F(1, 64),
            "protected_parameter_blocks_byte_identical": True,
            "edit_linf": pair(F(largest, 1 << 149)), "blocks": blocks, "protected_blocks": protected,
            "actual_quality_or_NDU_verified_here": False}


def canonical_partition(records):
    need(type(records) in (list, tuple) and 1 <= len(records) <= 8, "complete public root classes")
    roots, all_contexts = [], []
    for record in records:
        contexts = record["contexts"]
        need(type(contexts) in (list, tuple) and contexts and all(type(c) is int and 0 <= c < 8 for c in contexts)
             and len(set(contexts)) == len(contexts), "public root context membership")
        groups, covered = [], []
        for members in record["group_members"]:
            need(type(members) in (list, tuple) and members, "nonempty public child group")
            checked = []
            for member in members:
                need(type(member) in (tuple, list) and len(member) == 2
                     and type(member[0]) is int and type(member[1]) is int
                     and member[0] in contexts and 1 <= member[1] <= 72, "canonical physical continuation leaf")
                checked.append(tuple(member))
            need(len(set(checked)) == len(checked), "unique physical group membership")
            groups.append(tuple(sorted(checked)))
            covered.extend(checked)
        need(len(covered) == len(set(covered)) and
             set(covered) == {(context, leaf) for context in contexts for leaf in range(1, 73)},
             "all continuation leaves preserved, root STOP remains outside child groups")
        roots.append((tuple(sorted(contexts)), tuple(sorted(groups))))
        all_contexts.extend(contexts)
    need(len(all_contexts) == 8 and set(all_contexts) == set(range(8)), "every original context exactly once")
    return tuple(sorted(roots))

def checked_counts(value):
    need(type(value) in (list, tuple) and len(value) == 8, "all eight count trees")
    result = []
    for context in value:
        need(type(context) in (list, tuple) and len(context) == 9, "all nine actual nodes")
        nodes = []
        for row in context:
            need(type(row) in (list, tuple) and len(row) == 5
                 and all(type(n) is int and 0 <= n <= 16 for n in row) and sum(row) == 16,
                 "complete five-action Hamilton count row")
            nodes.append(tuple(row))
        result.append(tuple(nodes))
    return tuple(result)

def checked_hex_words(value, count):
    need(type(value) is str and len(value) == 16 * count, "full canonical F64 hex")
    raw = bytes.fromhex(value)
    need(raw.hex() == value, "canonical lowercase F64 hex")
    result = words("d", raw)
    need(all(math.isfinite(x) for x in result), "finite saved F64 words")
    return raw, result

def verify_coefficient_cleanup(report, last_solver_iterate_hex):
    """Recheck only finite stored arithmetic; do not run Hildreth or optimize."""
    _, last = checked_hex_words(last_solver_iterate_hex, 97)
    before_raw, before = checked_hex_words(report["before_f64_hex"], 96)
    need(before_raw == doubles_raw(last[:96]), "cleanup receives the actual final solver iterate")
    clipped = [max(0.0, x) for x in before]
    need(doubles_raw(clipped).hex() == report["clipped_nonnegative_f64_hex"], "exact nonnegative cleanup")
    exact = [F.from_float(x) for x in clipped]
    total = sum(exact, F(0))
    divisor = max(F(1), total)
    need(pair(total) == report["exact_nonnegative_sum"]
         and pair(divisor) == report["normalization_divisor"], "exact scalar normalization")
    parts_raw, parts = checked_hex_words(report["after_nonnegative_parts_f64_hex"], 96)
    proofs = report["downward_conversion_proofs"]
    need(len(proofs) == 96, "all directed-conversion witnesses")
    for index, (source, represented, witness) in enumerate(zip(exact, parts, proofs)):
        target = source / divisor
        expected = float(target)
        if F.from_float(expected) > target:
            expected = math.nextafter(expected, 0.0)
        successor = math.nextafter(expected, math.inf)
        need(struct.pack("<d", represented) == struct.pack("<d", expected)
             and witness == {"index": index, "target": pair(target),
                             "represented": pair(F.from_float(expected)),
                             "next_up": pair(F.from_float(successor))}, "exact downward F64 conversion")
        need(F.from_float(represented) <= target <= F.from_float(successor), "directed endpoint enclosure")
    part_total = sum((F.from_float(x) for x in parts), F(0))
    need(part_total <= 1, "exact nonnegative part simplex")
    coefficients = [parts[k] - parts[k + 48] for k in range(48)]
    coefficient_raw = doubles_raw(coefficients)
    need(coefficient_raw.hex() == report["coefficients_f64_hex"], "actual F64 coefficient subtraction")
    l1 = sum((abs(F.from_float(x)) for x in coefficients), F(0))
    need(l1 <= 1 and pair(l1) == report["exact_coefficient_l1"], "exact represented coefficient L1")
    return coefficient_raw, {"normal": True, "exact_part_sum": pair(part_total),
                             "exact_coefficient_l1": pair(l1), "coefficient_sha256": digest(coefficient_raw),
                             "solver_replayed": False, "model_or_actual_feasibility_claimed": False}

def classify_actual_endpoint(index, checkpoint_sha, baseline_rows, original_floors, actual_rows,
                             law_available, structural_complete, original_domain_valid, text_bytes_equal,
                             all_actions_supported, original_counts, current_counts,
                             original_partition, current_partition, acceptance_rule):
    """Original-kappa arithmetic on independently reconstructed actual data."""
    need(type(index) is int and 0 <= index < 3 and len(baseline_rows) == len(actual_rows) == 96,
         "one complete fixed endpoint and all original96 coordinates")
    need(len(original_floors) == 8 and all(len(row) == 4 for row in original_floors), "original32 floors")
    need(type(law_available) is dict and set(law_available) == set(LAWS)
         and all(type(x) is bool for x in law_available.values()), "explicit whole-law availability")
    need(all(type(x) is bool for x in
             (structural_complete, original_domain_valid, text_bytes_equal, all_actions_supported)),
         "independent actual physical/domain/text/action flags")
    need(acceptance_rule == "original-kappa-exact-filter-with-cell-changes-reported-v1",
         "predeclared original-kappa finite filter")
    cell_exit = checked_counts(current_counts) != checked_counts(original_counts)
    partition_changed = canonical_partition(current_partition) != canonical_partition(original_partition)
    rows, kappa_failed, nonreg_failed = [], [], []
    maximum = total = initial_maximum = initial_total = F(0)
    all_available = all(law_available.values())
    for law_index, law in enumerate(LAWS):
        for context in range(8):
            for mode in range(4):
                offset = 32 * law_index + 4 * context + mode
                old, actual = baseline_rows[offset], actual_rows[offset]
                need((old["law"], old["context"], old["modality"]) ==
                     (actual["law"], actual["context"], actual["modality"]) == (law, context, mode),
                     "unchanged original quality coordinate")
                q0, kappa = fraction(old["expected"]), fraction(original_floors[context][mode])
                need(0 <= q0 <= 1 and 0 <= kappa <= 1, "original quality/floor domain")
                initial = max(F(0), kappa - q0)
                initial_maximum, initial_total = max(initial_maximum, initial), initial_total + initial
                item = {"law": law, "context": context, "modality": mode, "baseline_quality": pair(q0),
                        "original_kappa": pair(kappa), "quality_target": pair(kappa),
                        "available": law_available[law]}
                if not law_available[law]:
                    need(actual["expected"] is None, "unavailable quality is retained, not invented")
                    item.update(actual_quality=None, original_kappa_pass=False,
                                baseline_nonregression_pass=False)
                    kappa_failed.append([law, context, mode])
                    nonreg_failed.append([law, context, mode])
                else:
                    value = fraction(actual["expected"])
                    need(0 <= value <= 1, "actual byte-quality range")
                    deficit = max(F(0), kappa - value)
                    maximum, total = max(maximum, deficit), total + deficit
                    kappa_ok, nonreg_ok = value >= kappa, value >= q0
                    item.update(actual_quality=pair(value), original_kappa_margin=pair(value - kappa),
                                baseline_nonregression_margin=pair(value - q0), deficit=pair(deficit),
                                original_kappa_pass=kappa_ok, baseline_nonregression_pass=nonreg_ok)
                    if not kappa_ok:
                        kappa_failed.append([law, context, mode])
                    if not nonreg_ok:
                        nonreg_failed.append([law, context, mode])
                rows.append(item)
    need(initial_maximum > 0, "original common three-law anchor is infeasible; no Slater assumption")
    h_bound = F(15, 16) * initial_maximum
    s_bound = initial_total - initial_maximum / 16
    h_not_increased = all_available and maximum <= initial_maximum
    h_reduced = all_available and maximum <= h_bound
    s_reduced = all_available and total <= s_bound
    filter_pass = h_not_increased and (h_reduced or s_reduced)
    descent = all_available and (maximum, total) < (initial_maximum, initial_total)
    need(not filter_pass or descent, "positive H0 makes the fixed filter strictly descending")
    physical = (structural_complete and original_domain_valid and text_bytes_equal
                and all_actions_supported and all_available)
    original_quality_pass = all_available and not kappa_failed
    return {"schema": "phase-I-original-kappa-actual-endpoint-gates.v1", "index": index,
            "checkpoint_sha256": checkpoint_sha, "rows": rows,
            "all_original_96_quality_gates_pass": original_quality_pass,
            "original_quality_failed_coordinates": kappa_failed,
            "all_96_baseline_nonregression_diagnostic": all_available and not nonreg_failed,
            "baseline_nonregression_failed_coordinates": nonreg_failed,
            "original_structural_complete": structural_complete, "original_domain_valid": original_domain_valid,
            "text_target_bytes_equal": text_bytes_equal, "all_actions_supported": all_actions_supported,
            "law_available": law_available, "algorithm_guards": {"CELL_EXIT": cell_exit,
            "PARTITION_CHANGED": partition_changed}, "acceptance_rule": acceptance_rule,
            "fixed_local_model_regime_unchanged": not cell_exit and not partition_changed,
            "cell_changes_are_reported_not_silent_scientific_rejections": True,
            "quality_max_deficit": pair(maximum) if all_available else None,
            "quality_total_deficit": pair(total) if all_available else None,
            "initial_quality_max_deficit": pair(initial_maximum),
            "initial_quality_total_deficit": pair(initial_total),
            "filter_H_bound": pair(h_bound), "filter_S_bound": pair(s_bound),
            "filter_H_not_increased": h_not_increased, "filter_H_fraction_reduction": h_reduced,
            "filter_S_absolute_reduction": s_reduced, "fixed_exact_filter_pass": filter_pass,
            "strict_actual_lexicographic_residual_descent": descent,
            "eligible_filter_progress_before_parameter_gates": physical and filter_pass,
            "original_problem_gates_pass_before_parameter_gates": physical and original_quality_pass,
            "baseline_nonregression_is_diagnostic_only": True,
            "proxy_model_flags_not_used_for_actual_filter": True,
            "physical_quality_values_independently_recomputed_here": False,
            "heldout_or_NDU_used_for_restoration_selection": False}


def choose_restoration(classifications, byte_receipts):
    need(len(classifications) == len(byte_receipts) == 3, "all three fixed endpoints retained")
    eligible = []
    binding = (byte_receipts[0]["baseline_sha256"], byte_receipts[0]["direction_sha256"])
    initial = (classifications[0]["initial_quality_max_deficit"], classifications[0]["initial_quality_total_deficit"])
    for index, (record, words_record) in enumerate(zip(classifications, byte_receipts)):
        need(record["index"] == words_record["index"] == index and words_record["normal"] is True
             and record["checkpoint_sha256"] == words_record["checkpoint_sha256"], "same actual candidate")
        need((words_record["baseline_sha256"], words_record["direction_sha256"]) == binding
             and (record["initial_quality_max_deficit"], record["initial_quality_total_deficit"]) == initial,
             "one original training anchor and one whole saved direction")
        norm, protected = (words_record[key] for key in
                           ("actual_L2_at_most_one_eighth", "protected_parameter_blocks_byte_identical"))
        need(type(norm) is type(protected) is bool, "separate exact parameter gates")
        if record["eligible_filter_progress_before_parameter_gates"] and norm and protected:
            eligible.append((fraction(record["quality_max_deficit"]), fraction(record["quality_total_deficit"]),
                             fraction(words_record["edit_l2_squared"]), index))
    selected = min(eligible)[3] if eligible else None
    feasible = (selected is not None and
                classifications[selected]["original_problem_gates_pass_before_parameter_gates"])
    return {"schema": "phase-I-original-kappa-filter-selection.v1",
            "accepted_progress_index": selected,
            "common_feasible_checkpoint_sha256": classifications[selected]["checkpoint_sha256"] if feasible else None,
            "candidate_checkpoint_sha256": [row["checkpoint_sha256"] for row in classifications],
            "selection_order": ["exact H", "exact S", "exact actual F32 L2 squared", "lambda index"],
            "selection_used_NDU": False, "selection_used_heldout": False,
            "selection_used_extra_nonregression": False, "selection_used_proxy_model_pass": False,
            "fallback_baseline_declared_feasible": False, "deployment_accepted": False}


def power_two(exponent):
    need(type(exponent) is int and -1074 <= exponent <= 1023, "bounded represented dyadic exponent")
    return F(1 << exponent) if exponent >= 0 else F(1, 1 << -exponent)


def hex_f64(values):
    return doubles_raw(values).hex()


def scalar_word(text):
    _raw, values = checked_hex_words(text, 1)
    return values[0]


def protected_layout_record():
    rows = {row["name"]: row for row in layout()}
    for left, right, name in PROTECTED:
        need(rows[name]["offset"] == 4 * left and rows[name]["bytes"] == 4 * (right - left),
             "exact protected block layout")
    return {"protected_names": list(PROTECTED_NAMES),
            "protected_ranges_words": [[left, right, name] for left, right, name in PROTECTED],
            "protected_words": 291920, "free_words": 535203,
            "projection_before_column_scaling": True, "actual_checkpoint_protected_bytes_must_be_copied": True}


def verify_signed_model(proposal, baseline_rows, original_floors, budget=None):
    """Reconstruct the represented model from saved A; do not recompute G^T B."""
    need(proposal["schema"] == "bounded-text-safe-signed-kappa-restoration-proposal.norm2d-observed.v1"
         and proposal["norm_implementation"] == "five-lane-int64-scatter-dim1"
         and proposal["phase_observations_owned_by_driver"] is True
         and proposal["text_protection"] == protected_layout_record()
         and proposal["basis_projection_rescaling_and_coordinate_change_are_distinct"] is True
         and proposal["scientific_gate_evaluation_here"] is False
         and proposal["neural_or_local_global_optimality_claimed"] is False
         and proposal["one_round_only"] is True and proposal["endpoint_lambda"] == ["1", "1/2", "1/4"],
         "complete fixed signed-kappa proposal identity")
    basis, model, solver = (proposal[key] for key in ("basis", "model", "solver"))
    need(basis["rows"] == 48 and basis["parameter_words"] == P
         and basis["chunk_words"] == 4096 and basis["blocks"] == 202 and basis["last_block_words"] == 3827
         and basis["new_VJP_calls"] == 0 and basis["stream_sha256_verified_files"] == 48
         and basis["text_mask_applied_before_new_scale_and_all_contractions"] is True
         and basis["contains_projection_of_prior_nominal_family_only"] is True
         and basis["contains_prior_unprojected_family_claimed"] is False
         and basis["F32_word_image_inclusion_claimed"] is False, "declared masked-matrix scope")
    _unique_raw, unique_flat = checked_hex_words(basis["unique_coefficient_matrix_f64_hex"], 2304)
    unique = [list(unique_flat[48 * j:48 * (j + 1)]) for j in range(48)]
    exact_matrix = [[F.from_float(x) for x in row] for row in unique]
    WORK["unique_matrix_words"] += 2304
    need(len(baseline_rows) == 96 and len(original_floors) == 8
         and all(len(row) == 4 for row in original_floors), "full independent anchor and original floors")
    records, indices, deficits, upper_deficits, represented, screened = [], [], [], [], [], []
    need(len(model["scientific_quality_rows"]) == 96, "complete scientific model row table")
    for law_index, law in enumerate(LAWS):
        for context in range(8):
            for mode in range(4):
                ordinal = law_index * 32 + 4 * context + mode
                old = baseline_rows[ordinal]
                need((old["law"], old["context"], old["modality"]) == (law, context, mode),
                     "original model coordinate order")
                q0, floor = fraction(old["expected"]), fraction(original_floors[context][mode])
                need(0 <= q0 <= 1 and 0 <= floor <= 1, "original quality and floor range")
                d = floor - q0
                source = model["scientific_quality_rows"][ordinal]
                value = scalar_word(source["represented_deficit_f64_hex"])
                exact_value = F.from_float(value)
                predecessor = math.nextafter(value, -math.inf)
                need(math.isfinite(predecessor) and F.from_float(predecessor) < d <= exact_value,
                     "stored deficit is the least finite F64 upper endpoint of the signed original deficit")
                if d == 0:
                    need(source["represented_deficit_f64_hex"] == "0000000000000000",
                         "exact-zero signed deficit retains producer positive zero")
                index = None if mode == 0 else context * 6 + (mode - 1) * 2 + int(law == "legacy_hamilton16")
                if mode == 0:
                    need(q0 == floor == 1, "original text ceiling equality")
                coefficient_norm = F(0) if index is None else max(map(abs, exact_matrix[index]))
                redundant = exact_value <= -coefficient_norm
                row = {"ordinal": ordinal, "law": law, "context": context, "modality": mode,
                       "baseline_quality": pair(q0), "kappa": pair(floor),
                       "signed_exact_target_deficit": pair(d),
                       "represented_deficit_f64_hex": source["represented_deficit_f64_hex"],
                       "upward_representation_error": pair(exact_value - d),
                       "unique_gradient_row": index, "fine_uses_continuous_proposal_only": law == "fine64_q",
                       "row_coefficient_linf_exact": pair(coefficient_norm),
                       "redundant_on_L1_ball_and_nonnegative_t": redundant,
                       "solver_zero_replacement": redundant, "original_scientific_row_retained": True}
                records.append(row)
                indices.append(index)
                deficits.append(d)
                upper_deficits.append(exact_value)
                represented.append(value)
                screened.append(redundant)
                WORK["scientific_model_rows"] += 1
    need(len(model["scientific_quality_rows"]) == 96, "all scientific rows including screened rows")
    t0, upper_t0 = max(F(0), max(deficits)), max(F(0), max(upper_deficits))
    largest = max(upper_t0, max(abs(x) for row in exact_matrix for x in row))
    if largest == 0:
        exponent = 0
    else:
        exponent = largest.numerator.bit_length() - largest.denominator.bit_length()
        if power_two(exponent) < largest:
            exponent += 1
    gamma = power_two(exponent)
    gamma_float = scalar_word(model["gamma_f64_hex"])
    need(gamma == F.from_float(gamma_float) == fraction(model["coordinate_scale_gamma"])
         and model["gamma_pow2_exponent"] == exponent and gamma > 0,
         "least positive dyadic gamma for represented t0 and all matrix coefficients")
    scaled_unique = []
    for source_row, exact_row in zip(unique, exact_matrix):
        row = [value / gamma_float for value in source_row]
        for exact, stored in zip(exact_row, row):
            need(math.isfinite(stored) and F.from_float(stored) == exact / gamma,
                 "all2304 exact coordinate changes, without lost low bits")
            WORK["exact_coordinate_scale_checks"] += 1
        scaled_unique.append(row)
    need(hex_f64([value for row in scaled_unique for value in row]) ==
         model["scaled_unique_coefficient_matrix_f64_hex"], "full scaled unique matrix bytes")
    effective_rhs = []
    for j, (row, value, redundant) in enumerate(zip(records, represented, screened)):
        effective = 0.0 if redundant else value
        converted = effective / gamma_float
        need(math.isfinite(converted) and F.from_float(converted) == F.from_float(effective) / gamma
             and abs(converted) <= 1, "exact preprocessed signed RHS conversion")
        row.update(preprocessed_deficit_f64_hex=hex_f64([effective]),
                   scaled_deficit_f64_hex=hex_f64([converted]))
        need(row == model["scientific_quality_rows"][j], "complete signed original-to-solver row mapping")
        effective_rhs.append(converted)
        WORK["exact_coordinate_scale_checks"] += 1
    t0_float = scalar_word(model["original_t0_f64_hex"])
    tau0_float = scalar_word(model["scaled_tau0_f64_hex"])
    need(F.from_float(t0_float) == upper_t0 and fraction(model["original_exact_t0"]) == t0
         and F.from_float(tau0_float) == upper_t0 / gamma and 0 <= tau0_float <= 1,
         "two distinct original t0 bounds and exact tau0")
    WORK["exact_coordinate_scale_checks"] += 1
    rows, rhs, labels = [], [], []
    for j, (index, redundant) in enumerate(zip(indices, screened)):
        if redundant:
            row = [0.0] * 97
        else:
            coefficients = [0.0] * 48 if index is None else scaled_unique[index]
            row = coefficients + [-x for x in coefficients] + [1.0]
        rows.append(row)
        rhs.append(effective_rhs[j])
        labels.append(["signed_quality_elastic_scaled", j])
    for j in range(96):
        row = [0.0] * 97
        row[j] = 1.0
        rows.append(row)
        rhs.append(0.0)
        labels.append(["nonnegative_coefficient_part", j])
    rows.append([-1.0] * 96 + [0.0])
    rhs.append(-1.0)
    labels.append(["coefficient_l1", 0])
    for sign, bound, name in ((1.0, 0.0, "tau_nonnegative"), (-1.0, -tau0_float, "tau_upper")):
        rows.append([0.0] * 96 + [sign])
        rhs.append(bound)
        labels.append([name, 0])
    need(len(rows) == len(rhs) == 195 and model["row_labels"] == labels, "all195 rows, no hard Ac>=0 row")
    pre = model["row_preconditioner"]
    need(hex_f64([x for row in rows for x in row]) == pre["unconditioned_rows_f64_hex"]
         and hex_f64(rhs) == pre["unconditioned_rhs_f64_hex"], "complete original solver row bytes")
    conditioned, conditioned_rhs, row_records, divisors = [], [], [], []
    for j, (row, right) in enumerate(zip(rows, rhs)):
        tick(budget, "model_rows", j)
        exact_row = [F.from_float(x) for x in row]
        norm = F(0)
        for x in exact_row:
            norm += x * x
            WORK["row_norm_square_terms"] += 1
        need(norm == 0 or 1 <= norm <= 97, "nonzero unconditioned row norm domain")
        need(abs(F.from_float(right)) <= 1 and (norm > 0 or right <= 0), "zero row has feasible RHS")
        chosen = None
        for divisor in (1, 2, 4, 8, 16):
            WORK["row_divisor_comparisons"] += 1
            if chosen is None and divisor * divisor >= norm:
                chosen = divisor
        need(chosen is not None and (norm == 0 or F(1, 4) < norm / (chosen * chosen) <= 1),
             "least dyadic positive row divisor")
        next_row, next_rhs = [x / chosen for x in row], right / chosen
        for old, new in zip(exact_row + [F.from_float(right)], next_row + [next_rhs]):
            need(math.isfinite(new) and F.from_float(new) == old / chosen, "every row word converts exactly")
            WORK["exact_row_word_checks"] += 1
        conditioned.append(next_row)
        conditioned_rhs.append(next_rhs)
        divisors.append(chosen)
        row_records.append({"row": j, "divisor": chosen, "exact_norm_squared_before": pair(norm),
                            "exact_norm_squared_after": pair(norm / (chosen * chosen)), "zero_row": norm == 0})
    need(pre["rows"] == row_records and pre["square_terms"] == 18915 and pre["scale_comparisons"] == 975
         and pre["exact_word_scale_checks"] == 19110
         and pre["exact_Hildreth_primal_invariance_requires_corresponding_dual"] is True
         and pre["F64_bitwise_trajectory_invariance_claimed"] is False
         and pre["accelerated_exact_convergence_claimed"] is False, "full dyadic row conversion receipt")
    need(hex_f64([x for row in conditioned for x in row]) == model["rows_f64_hex"]
         and hex_f64(conditioned_rhs) == model["rhs_f64_hex"]
         and hex_f64([0.0] * 96 + [tau0_float]) == model["start_f64_hex"],
         "every conditioned matrix, RHS and zero-coefficient anchor word")
    need(model["exact_scaling_checks"] == 2401 and model["coefficient_variable_order"] == "u_plus[48],u_minus[48],tau"
         and model["t_equals_gamma_times_tau"] is True and model["objective_is_tau_with_fixed_step"] is True
         and model["signed_kappa_deficit_not_positive_part"] is True
         and model["additional_Ac_nonregression_constraints_removed"] == 96
         and model["redundant_quality_rows_kept_as_zero_solver_positions"] == sum(screened)
         and model["redundancy_preserves_feasible_set_not_finite_solver_trajectory"] is True
         and model["gamma_does_not_guarantee_tau0_away_from_zero"] is True
         and model["represented_proxy_model_only"] is True
         and model["exact_original_quality_acceptance_is_separate"] is True, "model scope and complete row menu")
    need(solver["outer_steps"] == solver["sweeps_each"] == 16 and solver["model_rows"] == 195
         and solver["row_visits"] == 49920 and len(solver["steps"]) == 16
         and solver["nonzero_row_updates"] == 256 * (195 - sum(screened))
         and solver["zero_row_visits"] == 256 * sum(screened)
         and solver["finite_not_converged_solver"] is True and solver["local_optimality_claimed"] is False
         and solver["step_in_tau_coordinate"] == ["1", "8"] and fraction(solver["gamma"]) == gamma
         and solver["same_iterate_as_unscaled_algorithm_claimed"] is False, "fixed finite solver declarations")
    checked_hex_words(solver["row_norms_f64_hex"], 195)
    previous = [0.0] * 96 + [tau0_float]
    last_dual = None
    for outer, step in enumerate(solver["steps"]):
        need(step["outer"] == outer and step["global_solution_claimed"] is False, "all16 saved finite steps")
        _origin_raw, origin = checked_hex_words(step["origin_f64_hex"], 97)
        _iterate_raw, iterate = checked_hex_words(step["iterate_f64_hex"], 97)
        _dual_raw, dual = checked_hex_words(step["dual_f64_hex"], 195)
        _residual_raw, residual = checked_hex_words(step["constraint_residual_f64_hex"], 195)
        expected_origin = list(previous)
        expected_origin[96] -= 0.125
        need(hex_f64(origin) == hex_f64(expected_origin), "fixed external tau-step arithmetic only")
        need(all(x >= 0 for x in dual) and all(not screened[j] or dual[j] == 0 for j in range(96)),
             "nonnegative saved projection dual, with zero rows left at zero")
        need(step["minimum_residual"] == min(residual) and step["model_tau"] == iterate[96]
             and fraction(step["model_t_original_units_exact"]) == F.from_float(iterate[96]) * gamma,
             "saved scalar diagnostics bind their own complete finite vectors")
        previous, last_dual = list(iterate), list(dual)
        WORK["solver_steps_bound_without_replay"] += 1
    coefficient_raw, cleanup_receipt = verify_coefficient_cleanup(
        proposal["coefficient_cleanup"], solver["steps"][-1]["iterate_f64_hex"])
    WORK["cleanup_directed_words"] += 96
    c = [F.from_float(x) for x in words("d", coefficient_raw)]
    coefficient_l1 = sum(map(abs, c), F(0))
    need(coefficient_l1 <= 1, "exact represented cleaned coefficient L1 bound")
    zero = [F(0)] * 48
    quality_rows, changes = [], []
    for j, index in enumerate(indices):
        tick(budget, "exact_model_primal", j)
        row = zero if index is None else exact_matrix[index]
        change = F(0)
        for value, coefficient in zip(row, c):
            change += value * coefficient
            WORK["model_primal_weak_dual_products"] += 1
        quality_rows.append(row)
        changes.append(change)
    required = max([F(0)] + [d - change for d, change in zip(deficits, changes)])
    upper_required = max([F(0)] + [d - change for d, change in zip(upper_deficits, changes)])
    raw_weights = [F.from_float(last_dual[j]) / divisors[j] for j in range(96)]
    normalizer = max(F(1), sum(raw_weights, F(0)))
    weights = [x / normalizer for x in raw_weights]
    need(all(x >= 0 for x in weights) and sum(weights, F(0)) <= 1, "valid weak-dual weights in original units")
    transpose = []
    for column in range(48):
        tick(budget, "exact_model_dual", column)
        value = F(0)
        for row, weight in zip(quality_rows, weights):
            value += row[column] * weight
            WORK["model_primal_weak_dual_products"] += 1
        transpose.append(value)
    weighted_deficit = F(0)
    for d, weight in zip(deficits, weights):
        weighted_deficit += d * weight
        WORK["model_primal_weak_dual_products"] += 1
    lower = max(F(0), weighted_deficit - max(map(abs, transpose)))
    exact_pass, upper_pass = required <= t0, upper_required <= upper_t0
    upper = required if exact_pass else t0
    need(0 <= lower <= upper <= t0, "weak dual and explicit feasible represented-model upper witness")
    reconstructed = {"schema": "exact-represented-signed-kappa-model-check.v1",
        "quality_positions": 96, "coefficient_words": 48, "rational_multiply_terms": 9312,
        "coefficient_l1": pair(coefficient_l1), "quality_changes_exact": [pair(x) for x in changes],
        "signed_deficits_exact": [pair(x) for x in deficits],
        "upper_F64_deficits_exact": [pair(x) for x in upper_deficits],
        "t_required_exact_rhs": pair(required), "t0_exact_rhs": pair(t0),
        "t_required_upper_F64_rhs": pair(upper_required), "t0_upper_F64_rhs": pair(upper_t0),
        "tau_required_exact_rhs": pair(required / gamma),
        "tau_required_upper_F64_rhs": pair(upper_required / gamma),
        "exact_rhs_candidate_satisfies_original_t_bound": exact_pass,
        "upper_F64_rhs_candidate_satisfies_original_t_bound": upper_pass,
        "rational_primal_witness_only_no_F64_tau_endpoint_fabricated": True,
        "all_actual_endpoints_evaluated_even_if_proxy_check_fails": True,
        "last_projection_dual_not_an_optimal_LP_dual": True,
        "weak_dual_row_weights": [pair(x) for x in weights], "weak_dual_weights_sum": pair(sum(weights, F(0))),
        "weak_dual_A_transpose_weights": [pair(x) for x in transpose],
        "weak_dual_weighted_deficit": pair(weighted_deficit),
        "exact_model_elastic_optimum_interval": [pair(lower), pair(upper)],
        "upper_witness": "cleaned_coefficient_vector" if exact_pass else "zero_coefficient_anchor",
        "actual_quality_or_NDU_optimum_bound_claimed": False}
    need(reconstructed == proposal["exact_model_check"], "entire independent exact represented-model record")
    need(WORK["unique_matrix_words"] == 2304 and WORK["scientific_model_rows"] == 96
         and WORK["exact_coordinate_scale_checks"] == 2401 and WORK["row_norm_square_terms"] == 18915
         and WORK["row_divisor_comparisons"] == 975 and WORK["exact_row_word_checks"] == 19110
         and WORK["model_primal_weak_dual_products"] == 9312
         and WORK["cleanup_directed_words"] == 96 and WORK["solver_steps_bound_without_replay"] == 16,
         "fixed one-model exact data work menu")
    # These Torch-reduction diagnostics are retained as source data only. The
    # acceptance flags above use independent exact Ac and do not trust them.
    for key in ("after_cleanup_quality_change_f64_hex", "after_cleanup_quality_residual_f64_hex",
                "after_cleanup_nonregression_residual_f64_hex"):
        checked_hex_words(model[key], 96)
    need(model["after_cleanup_nonregression_is_diagnostic_not_a_hard_model_row"] is True,
         "no extra nonregression gate restored by diagnostics")
    return {"schema": "signed-kappa-independent-represented-model-reception.v1", "normal": True,
            "exact_model_check": reconstructed, "coefficient_cleanup": cleanup_receipt,
            "row_count": 195, "variable_count": 97, "original_quality_positions": 96,
            "zero_replaced_quality_rows": [j for j, flag in enumerate(screened) if flag],
            "all_original_quality_rows_retained": True, "whole_solver_matrix_reconstructed": True,
            "stored_A_assumed_as_received_data_not_recomputed_from_VJP": True,
            "new_Gram_entrywise_reconstruction": False, "basis_native_norm_reconstruction": False,
            "direction_from_native_rows_reconstruction": False, "neural_VJP_correctness_reproved": False,
            "Hildreth_updates_replayed": 0, "saved_solver_diagnostics_not_a_convergence_proof": True,
            "Torch_postcleanup_dot_residuals_recomputed": False,
            "actual_media_quality_or_NDU_deduced_from_proxy": False,
            "proxy_flags_never_veto_actual_endpoint_evaluation_or_selection": True,
            "work": dict(WORK)}




def verify_anchored_endpoint(index, origin, origin_sha, anchor, anchor_sha, direction_raw,
                             candidate, candidate_sha, budget=None):
    need(type(index) is int and 0 <= index < 3, "fixed lambda index")
    need(type(origin) is bytes and len(origin) == ROW_BYTES and digest(origin) == origin_sha,
         "full unchanged original total-radius checkpoint")
    need(type(anchor) is bytes and len(anchor) == ROW_BYTES and digest(anchor) == anchor_sha,
         "complete generation anchor, distinct from total-radius origin")
    need(type(candidate) is bytes and len(candidate) == ROW_BYTES and digest(candidate) == candidate_sha,
         "full frozen endpoint binding")
    need(type(direction_raw) is bytes and len(direction_raw) == DIRECTION_BYTES, "whole saved F64 direction")
    before_words, base_words, after_words = words("I", origin), words("I", anchor), words("I", candidate)
    direction = words("d", direction_raw)
    layout_rows = layout()
    by_name = {row["name"]: row for row in layout_rows}
    for left, right, name in PROTECTED:
        need(by_name[name]["offset"] == 4 * left and by_name[name]["bytes"] == 4 * (right - left),
             "protected ranges are the original four complete parameter blocks")
    step = LAMBDAS[index]
    blocks, protected = [], []
    changed = nonzero = clipped = squared = largest = 0
    for block in layout_rows:
        fixed = block["name"] in PROTECTED_NAMES
        start, stop = block["offset"] // 4, (block["offset"] + block["bytes"]) // 4
        row_changed = row_nonzero = row_clipped = row_squared = row_largest = 0
        for i in range(start, stop):
            before_value = f32_value(before_words[i])
            base_value = f32_value(base_words[i])
            need(abs(before_value) <= 4 and abs(base_value) <= 4 and math.isfinite(direction[i]),
                 "finite original origin and generation anchor in box4")
            if fixed:
                need(direction[i] == 0.0 and after_words[i] == before_words[i] == base_words[i],
                     "protected word is original bytes, including sign of zero; no add-zero")
                was_clipped = False
                WORK["protected_endpoint_words"] += 1
            else:
                product = step * direction[i]
                updated = base_value + product
                need(math.isfinite(product) and math.isfinite(updated), "two distinct finite F64 operations")
                was_clipped = updated > 4.0 or updated < -4.0
                bounded = 4.0 if updated > 4.0 else -4.0 if updated < -4.0 else updated
                need(rne_f32(bounded) == after_words[i], "independent software F32 nearest-even free word")
                WORK["free_endpoint_RNE_words"] += 1
            after_value = f32_value(after_words[i])
            need(abs(after_value) <= 4, "actual full checkpoint box4")
            difference = f32_units(after_words[i]) - f32_units(before_words[i])
            row_changed += int(after_words[i] != before_words[i])
            row_nonzero += int(difference != 0)
            row_clipped += int(was_clipped)
            row_squared += difference * difference
            row_largest = max(row_largest, abs(difference))
            WORK["all_endpoint_words"] += 1
            if i % 16384 == 0:
                tick(budget, "endpoint_words", index * P + i)
        changed += row_changed
        nonzero += row_nonzero
        clipped += row_clipped
        squared += row_squared
        largest = max(largest, row_largest)
        blocks.append({**block, "changed_bit_words": row_changed, "nonzero_numeric_edits": row_nonzero,
                       "clipped_before_RNE_words": row_clipped, "protected_original_bytes": fixed,
                       "edit_l2_squared": pair(F(row_squared, 1 << 298)),
                       "edit_linf": pair(F(row_largest, 1 << 149))})
        if fixed:
            raw = origin[4 * start:4 * stop]
            need(anchor[4 * start:4 * stop] == raw, "whole protected anchor matches original bytes")
            need(candidate[4 * start:4 * stop] == raw, "whole protected block byte equality")
            protected.append({"name": block["name"], "offset_words": start, "parameter_words": stop - start,
                              "bytes": len(raw), "sha256": digest(raw), "original_bytes_preserved": True})
    actual_squared = F(squared, 1 << 298)
    return {"schema": "phase-I-anchored-kappa-endpoint-bytes.v1", "normal": True, "index": index,
            "lambda_f64_hex": struct.pack("<d", step).hex(), "baseline_sha256": origin_sha,
            "generation_anchor_sha256": anchor_sha, "actual_radius_reference": "original_theta0",
            "direction_sha256": digest(direction_raw), "checkpoint_sha256": candidate_sha,
            "verified_parameter_words": P, "protected_words_checked": 291920, "free_RNE_words_checked": 535203,
            "changed_bit_words": changed, "nonzero_numeric_edits": nonzero, "clipped_before_RNE_words": clipped,
            "edit_l2_squared": pair(actual_squared), "actual_L2_at_most_one_eighth": actual_squared <= F(1, 64),
            "protected_parameter_blocks_byte_identical": True,
            "edit_linf": pair(F(largest, 1 << 149)), "blocks": blocks, "protected_blocks": protected,
            "actual_quality_or_NDU_verified_here": False}


def receive_anchor_parameter_distance(origin, origin_sha, anchor, anchor_sha, saved_parameters, budget=None):
    """Recompute only checkpoint distance, not a neural-gradient norm."""
    need(type(origin) is type(anchor) is bytes and len(origin) == len(anchor) == ROW_BYTES,
         "both full F32 checkpoint arrays")
    need(digest(origin) == origin_sha and digest(anchor) == anchor_sha, "origin and anchor exact identity")
    need(saved_parameters["normal"] is True and len(saved_parameters["endpoints"]) == 3,
         "complete earlier independent parameter receipt")
    saved = saved_parameters["endpoints"][1]
    need(saved["schema"] == "phase-I-anchored-kappa-endpoint-bytes.v1"
         and saved["normal"] is True and saved["index"] == 1
         and saved["baseline_sha256"] == origin_sha and saved["checkpoint_sha256"] == anchor_sha
         and saved["generation_anchor_sha256"] ==
         "0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2"
         and saved["actual_radius_reference"] == "original_theta0"
         and saved["verified_parameter_words"] == P, "same received round-one half and original radius")
    before, current = words("I", origin), words("I", anchor)
    squared = changed = 0
    for i, (a, b) in enumerate(zip(before, current)):
        need(abs(f32_value(a)) <= 4 and abs(f32_value(b)) <= 4, "finite original and anchor box4")
        delta = f32_units(b)-f32_units(a)
        squared += delta*delta
        changed += int(a != b)
        WORK["anchor_parameter_words"] += 1
        if i % 16384 == 0:
            tick(budget, "original_to_anchor_parameter_words", i)
    exact = F(squared, 1 << 298)
    need(pair(exact) == saved["edit_l2_squared"] and 0 <= exact <= F(1, 64)
         and saved["actual_L2_at_most_one_eighth"] is True, "old exact parameter distance independently matches")
    protected = []
    for left, right, name in PROTECTED:
        raw = origin[4*left:4*right]
        need(anchor[4*left:4*right] == raw, "all original protected bytes, including signed zero")
        protected.append({"name": name, "offset_words": left, "parameter_words": right-left,
                          "sha256": digest(raw), "bitwise_equal": True})
    numerator, denominator = exact.numerator << 20, exact.denominator
    floor = math.isqrt(numerator//denominator)
    n = floor if floor*floor*denominator == numerator else floor+1
    need(n*n*denominator >= numerator and (n == 0 or (n-1)*(n-1)*denominator < numerator),
         "least exact dyadic upper bound on original-to-anchor norm")
    need(0 <= n < 127, "this complete scientific path requires the frozen positive radius allowance")
    return {"schema": "independent-original-to-anchor-parameter-distance.v1", "normal": True,
            "baseline_sha256": origin_sha, "anchor_sha256": anchor_sha,
            "verified_parameter_words": P, "changed_bit_words": changed,
            "exact_edit_l2_squared": pair(exact), "ceil_1024_times_norm": n,
            "remaining_radius_numerator": 127-n, "nominal_radius": [str(127-n), "1024"],
            "parameter_distance_is_not_fresh_basis_gradient_norm": True,
            "protected_blocks": protected}


def classify_anchored_endpoint(index, checkpoint_sha, original_rows, filter_rows, anchor_sha,
                               original_floors, actual_rows, law_available, structural_complete,
                               original_domain_valid, text_bytes_equal, all_actions_supported,
                               anchor_counts, current_counts, anchor_partition, current_partition,
                               acceptance_rule):
    """Original q0 diagnostics, historical-anchor H/S filter, same original kappa."""
    result = classify_actual_endpoint(
        index, checkpoint_sha, original_rows, original_floors, actual_rows, law_available,
        structural_complete, original_domain_valid, text_bytes_equal, all_actions_supported,
        anchor_counts, current_counts, anchor_partition, current_partition, acceptance_rule)
    need(type(anchor_sha) is str and len(anchor_sha) == 64 and len(filter_rows) == 96,
         "explicit historical checkpoint and all96 reference positions")
    maximum = total = F(0)
    for ordinal, row in enumerate(filter_rows):
        law, context, mode = LAWS[ordinal//32], (ordinal % 32)//4, ordinal % 4
        need((row["law"], row["context"], row["modality"]) == (law, context, mode),
             "complete fixed current anchor coordinate order")
        q, kappa = fraction(row["expected"]), fraction(original_floors[context][mode])
        need(0 <= q <= 1 and 0 <= kappa <= 1, "original kappa and received current anchor domain")
        deficit = max(F(0), kappa-q)
        maximum, total = max(maximum, deficit), total+deficit
        WORK["filter_reference_rows"] += 1
    need(maximum > 0, "preselected historical anchor still infeasible; no feasible-seed assumption")
    available = all(law_available.values())
    h = fraction(result["quality_max_deficit"]) if available else None
    s = fraction(result["quality_total_deficit"]) if available else None
    h_limit, s_limit = F(15, 16)*maximum, total-maximum/16
    not_worse = available and h <= maximum
    h_reduced, s_reduced = available and h <= h_limit, available and s <= s_limit
    passed = not_worse and (h_reduced or s_reduced)
    strict = available and (h, s) < (maximum, total)
    need(not passed or strict, "fixed positive-anchor filter implies strict lexicographic progress")
    physical = (structural_complete and original_domain_valid and text_bytes_equal
                and all_actions_supported and available)
    result.update(
        filter_reference_checkpoint_sha256=anchor_sha,
        filter_reference_role="historical_theta_bar",
        baseline_nonregression_reference="original_theta0",
        initial_quality_max_deficit=pair(maximum), initial_quality_total_deficit=pair(total),
        filter_H_bound=pair(h_limit), filter_S_bound=pair(s_limit),
        filter_H_not_increased=not_worse, filter_H_fraction_reduction=h_reduced,
        filter_S_absolute_reduction=s_reduced, fixed_exact_filter_pass=passed,
        strict_actual_lexicographic_residual_descent=strict,
        eligible_filter_progress_before_parameter_gates=physical and passed)
    return result
