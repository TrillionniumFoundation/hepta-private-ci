"""Exact comparison with the original saved 30 paths; no new network evaluation."""
import math
import time
from single_path_support import ORDER, Q52, need

FIELDS = ("route", "leaf_index", "token", "initial_token", "refined_token")
IDS = (1059, 205)


def new_compare_work():
    return dict(schema="hepta.canonical-law.saved30-work.v1", started=False,
        completed=False, word_pairs=0, word_character_reservation=0,
        scalar_pairs=0, integer_ops_reserved=0, mass_multiplications=0,
        active_case=None, rows=[], first_error=None, model_calls=0,
        full_tree_calls=0, exp_calls=0, log_calls=0, reverse_calls=0)


class Compare:
    def __init__(self, work, deadline):
        need(type(work) is dict and work == new_compare_work(), "fresh_saved30_work")
        need(type(deadline) in (int, float) and math.isfinite(deadline)
             and time.monotonic() < deadline, "saved30_deadline")
        self.work, self.deadline = work, deadline
        work["started"] = True

    def reserve(self, **charges):
        need(time.monotonic() < self.deadline, "saved30_deadline")
        caps = dict(word_pairs=20000, word_character_reservation=1280000,
                    scalar_pairs=5000, integer_ops_reserved=150000, mass_multiplications=120)
        need(all(k in caps and type(n) is int and n >= 0
                 and self.work[k] + n <= caps[k] for k, n in charges.items()), "saved30_work_cap")
        for k, n in charges.items():
            self.work[k] += n

    def words(self, left, right, width):
        need(width in (3, 10, 64, 96) and type(left) in (list, tuple)
             and type(right) in (list, tuple) and len(left) == len(right) == width,
             "saved30_word_shape")
        self.reserve(word_pairs=width, word_character_reservation=64 * width,
                     integer_ops_reserved=4 * width)
        need(all(type(v) is str and 0 < len(v) <= 32 for v in (*left, *right)),
             "saved30_bounded_words")
        differences = [i for i in range(width) if left[i] != right[i]]
        return dict(equal=not differences, compared=width, different=len(differences),
                    first_difference=None if not differences else differences[0])

    def counts(self, left, right):
        need(type(left) in (list, tuple) and type(right) in (list, tuple)
             and len(left) == len(right) and len(left) in (3, 10), "saved30_count_shape")
        n = len(left)
        self.reserve(scalar_pairs=n, integer_ops_reserved=16 * n + 16)
        need(all(type(v) is int and 0 <= v <= Q52 for v in (*left, *right))
             and sum(left) == sum(right) == Q52, "saved30_count_partition")
        return tuple(left) == tuple(right)

    def mass(self, left, right):
        self.reserve(mass_multiplications=2, integer_ops_reserved=512)
        values = []
        for row in (left, right):
            for key in ("numerator_hex", "denominator_hex"):
                text = row[key]
                need(type(text) is str and 3 <= len(text) <= 55
                     and text.startswith("0x")
                     and all(c in "0123456789abcdef" for c in text[2:]), "saved30_mass_hex")
                values.append(int(text, 16))
        a, b, c, d = values
        need(b == d == 1 << 208 and 0 <= a <= b and 0 <= c <= d, "saved30_mass_domain")
        left_product, right_product = a * d, c * b
        need(max(left_product.bit_length(), right_product.bit_length()) <= 417,
             "saved30_cross_bits")
        return left_product == right_product


def compare_saved30(cases, saved, *, work, deadline):
    try:
        meter = Compare(work, deadline)
        need(type(cases) in (tuple, list) and len(cases) == 6
             and saved["schema"] == "hepta.single-path.actual-weight-comparison.v1"
             and saved["completed"] is True and saved["actual_path_calls"] == 30
             and saved["strict_equivalent"] is False and len(saved["groups"]) == 6,
             "saved_original_30_layout")
        old_passed = 0
        for group_index, (case, old) in enumerate(zip(cases, saved["groups"])):
            policy, index = ORDER[group_index // 2], group_index % 2
            need(case["policy"] == old["policy"] == policy
                 and case["index"] == old["index"] == index
                 and case["identity"] == old["identity"] == IDS[index], "same_fixed_group")
            law = case["law"]
            need(case["work"]["completed"] is True
                 and law["schema"] == "hepta.canonical-single-path-law.v1"
                 and law["policy"] == policy and len(law["leaves"]) == 320
                 and len(law["nodes"]) <= 141 and len(old["paths"]) == len(old["reference"]) == 5,
                 "complete_new_law_and_saved_five")
            nodes = {row["name"]: row for row in law["nodes"]}
            need(len(nodes) == len(law["nodes"]), "unique_new_node_names")
            for previous, reference in zip(old["paths"], old["reference"]):
                original_equal = previous["comparison"]["all_equal"]
                need(type(original_equal) is bool
                     and previous["status"] in ("strict_equal", "word_or_structure_mismatch")
                     and (previous["status"] == "strict_equal") == original_equal
                     and previous["work"]["completed"] is True, "saved_original_path_status")
                old_passed += int(original_equal)
                leaf_index = previous["leaf_index"]
                need(type(leaf_index) is int and 0 <= leaf_index < 320
                     and reference["leaf_index"] == leaf_index, "same_saved_leaf")
                leaf = law["leaves"][leaf_index]
                row = dict(policy=policy, index=index, identity=IDS[index], leaf_index=leaf_index,
                    original_strict_equal=original_equal, completed=False,
                    new_output_available=leaf["output_evaluated"],
                    selected_fields={}, batch_fields={}, soft_path_mass_recomputed=False)
                work["rows"].append(row)
                work["active_case"] = len(work["rows"]) - 1
                if leaf["output_evaluated"] is not True:
                    row.update(completed=True, selected_observed_fields_equal=False,
                               batch_observed_fields_equal=False, reason="new_zero_mass_leaf_no_output")
                    continue
                for name in FIELDS:
                    meter.reserve(scalar_pairs=2, integer_ops_reserved=2)
                    need(leaf[name] == previous["output"][name] == reference[name],
                         "fixed_selected_structure")
                row["selected_fields"]["image"] = meter.words(
                    leaf["image_hex"], previous["comparison"]["image"]["actual_words"], 64)
                row["batch_fields"]["image"] = meter.words(leaf["image_hex"], reference["image_hex"], 64)
                new_mass = dict(numerator_hex=leaf["numerator_hex"], denominator_hex=law["denominator_hex"])
                row["selected_fields"]["Q52_mass"] = meter.mass(
                    new_mass, previous["comparison"]["actual_Q52_probability"])
                row["batch_fields"]["Q52_mass"] = meter.mass(new_mass, reference["q52_probability"])
                old_nodes = previous["work"]["nodes"]
                need(len(old_nodes) == len(reference["nodes"]) in (2, 3, 4), "saved_node_count")
                selected_actors = {r["name"]: r["feature_hex"] for r in previous["work"]["actor_features"]}
                batch_actors = {r["name"]: r["feature_hex"] for r in reference["actor_features"]}
                need(len(selected_actors) == len(previous["work"]["actor_features"])
                     and len(batch_actors) == len(reference["actor_features"]), "unique_saved_actors")
                selected_checks, batch_checks, actors = [], [], set()
                for prior_node, batch_node in zip(old_nodes, reference["nodes"]):
                    need(prior_node["name"] == batch_node["name"] and prior_node["name"] in nodes,
                         "saved_node_name")
                    current = nodes[prior_node["name"]]
                    width = current["width"]
                    selected_checks.append(dict(name=current["name"],
                        words=meter.words(current["probability_hex"], prior_node["probability_hex"], width),
                        counts=meter.counts(current["counts"], prior_node["counts"])))
                    batch_checks.append(dict(name=current["name"],
                        words=meter.words(current["probability_hex"], batch_node["probability_hex"], width),
                        counts=meter.counts(current["counts"], batch_node["counts"])))
                    actor = current["actor"]
                    if actor is not None:
                        need(actor not in actors and actor in selected_actors and actor in batch_actors,
                             "saved_actor_name")
                        actors.add(actor)
                        row["selected_fields"][actor] = meter.words(
                            current["actor_feature_hex"], selected_actors[actor], 96)
                        row["batch_fields"][actor] = meter.words(
                            current["actor_feature_hex"], batch_actors[actor], 96)
                need(actors == set(selected_actors) == set(batch_actors), "saved_actor_exhausted")
                row["selected_fields"]["nodes"], row["batch_fields"]["nodes"] = selected_checks, batch_checks
                for label in ("selected", "batch"):
                    fields = row[label + "_fields"]
                    checks = [fields["image"]["equal"], fields["Q52_mass"]]
                    checks.extend(fields[a]["equal"] for a in actors)
                    checks.extend(n["words"]["equal"] and n["counts"] for n in fields["nodes"])
                    row[label + "_observed_fields_equal"] = all(checks)
                row["completed"] = True
        need(old_passed == 8 and len(work["rows"]) == 30
             and all(r["completed"] for r in work["rows"]), "original_eight_preserved")
        meter.reserve(integer_ops_reserved=1)
        work["active_case"], work["completed"] = None, True
        return dict(schema="hepta.canonical-law.saved30-comparison.v1", rows=work["rows"],
            original_strict_passed=8, original_cases=30,
            selected_observed_fields_equal=sum(r["selected_observed_fields_equal"] for r in work["rows"]),
            batch_observed_fields_equal=sum(r["batch_observed_fields_equal"] for r in work["rows"]),
            includes_soft_mass_gate=False, old_actual_result_modified=False,
            model_calls=0, original_P1078_C512_gate_transfer=None)
    except BaseException as error:
        if (type(work) is dict and work.get("schema") == new_compare_work()["schema"]
                and work.get("first_error") is None):
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
