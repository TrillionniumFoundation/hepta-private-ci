"""Saved table structure and current-output pushforward; no model or compiler invocation."""
from fractions import Fraction
import numpy as np
from exact_law import Q, DENOMINATOR, fraction_hex, limbs
from forward_ledger import need


def validate_tables(records):
    for row in records:
        need(row["returned"] is True and "compiled" in row, "returned_compiler_table")
        table = row["compiled"]
        weights, counts = table["weights"], table["counts"]
        need(len(weights) == len(counts) == len(row["probability"]) in (3, 10)
             and all(type(v) is int and v >= 0 for v in (*weights, *counts)), "table_integer_layout")
        positive = sum(w > 0 for w in weights)
        remaining = Q - positive
        need(table["grid_size"] == Q and table["total_weight"] == sum(weights) > 0
             and table["positive_classes"] == positive and table["remaining_grid"] == remaining
             and tuple(table["input_hex"]) == tuple(v.hex() for v in row["probability"]), "table_source_fields")
        expected_rest = tuple(n - int(w > 0) for w, n in zip(weights, counts))
        need(all(n >= 0 for n in expected_rest) and tuple(table["remaining_counts"]) == expected_rest,
             "reserved_cells")
        cumulative, rest_cumulative = [], []
        for n, m in zip(counts, expected_rest):
            cumulative.append(n + (cumulative[-1] if cumulative else 0))
            rest_cumulative.append(m + (rest_cumulative[-1] if rest_cumulative else 0))
        need(tuple(table["boundaries"]) == tuple(cumulative) and cumulative[-1] == Q
             and tuple(table["remaining_boundaries"]) == tuple(rest_cumulative)
             and rest_cumulative[-1] == remaining, "complete_actual_boundaries")
        need(all((w > 0) == (n > 0) for w, n in zip(weights, counts)), "complete_table_support")
    return len(records)


def atom_layout(arrays):
    mapping, keys, representatives = [], {}, []
    for k in range(320):
        image = arrays["images"][int(arrays["leaf_image_index"][k])]
        key = (int(arrays["leaf_token"][k]), image.astype("<f8", copy=False).tobytes(),
               int(arrays["leaf_macs"][k]))
        if key not in keys:
            keys[key] = len(representatives)
            representatives.append(k)
        mapping.append(keys[key])
    arrays["history_to_atom"] = np.asarray(mapping, dtype=np.int64)
    arrays["atom_count"] = np.asarray(len(representatives), dtype=np.int64)
    arrays["atom_representative_leaf"] = np.full(320, -1, dtype=np.int64)
    arrays["atom_representative_leaf"][:len(representatives)] = representatives
    arrays["new_atom_qplus_numerators_u64"] = np.zeros((2, 320, 4), dtype=np.uint64)
    for key in ("quality", "reward", "correct", "pixel_error"):
        words = arrays[key].view(np.uint64)
        need(all(words[k] == words[representatives[mapping[k]]] for k in range(320)), "identical_atom_score")
    return tuple(mapping), tuple(representatives)


def pushforward(arrays, arm_index, law, mapping, representatives):
    probabilities = [Fraction(0) for _ in representatives]
    numerators = [0 for _ in representatives]
    for k, atom in enumerate(mapping):
        probabilities[atom] += law[0][k]
        numerators[atom] += law[1][k]
    need(sum(probabilities) == 1 and sum(numerators) == DENOMINATOR
         and all((p > 0) == (n > 0) for p, n in zip(probabilities, numerators)), "current_atom_law")
    arrays["new_atom_qplus_numerators_u64"][arm_index, :len(representatives)] = np.asarray(
        [limbs(n) for n in numerators], dtype=np.uint64)
    return dict(atom_count=len(representatives), representative_history_indices=list(representatives),
                Pstar_mass=[fraction_hex(p) for p in probabilities], qplus_denominator_power=208,
                key="token,image_f64_le_bytes,path_spent", only_after_all_forward_costs=True,
                old_output_atom_TV=None, old_image_payload_available=False)

