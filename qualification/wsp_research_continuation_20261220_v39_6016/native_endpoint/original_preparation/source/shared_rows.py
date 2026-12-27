"""Lossless integer/byte adapter from the retained shared Q147 row codec.
This is not compile_same_rows: no Fraction, float, NumPy, model, saved bound
recomputation, target choice, or optimization. The caller pins the actual common
compiler result, original inputs, dense SHA commitments and codec metadata.
"""
import hashlib
import json
import struct

D = 147
OLD_GROUPS = 8202
FRESH_GROUPS = 4448
ACTIVE = 13165
OLD_ACTIVE = 8865
TOTAL = 13459
ONE = 0x3ff0000000000000
SIGN = 1 << 63
MAG = SIGN - 1
EXP = 0x7ff0000000000000
SIZES = {
    "old_H49": OLD_GROUPS * 49 * 8,
    "fresh_H49": FRESH_GROUPS * 49 * 8,
    "fresh_gids": FRESH_GROUPS * 4,
    "identities": ACTIVE * 5 * 4,
    "rhs": ACTIVE * 8,
    "fixed_words": 686 * 8,
}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def finite(word):
    return (word & EXP) != EXP

def order(word):
    """Numeric finite order; the two signed zeros compare equal."""
    if word & MAG == 0:
        word = 0
    return ((1 << 64) - 1) ^ word if word & SIGN else word | SIGN

def decode_shared_rows(data, expected, *, target="native"):
    need(target in ("native", "source"), "explicit byte-decoder output mode")
    need(set(data) == set(SIZES), "six immutable codec components")
    need(set(expected["components"]) == set(SIZES), "complete six component commitments")
    for name, size in SIZES.items():
        raw = data[name]
        need(type(raw) is bytes and len(raw) == size, "fixed component extent: " + name)
        need(expected["components"][name] == {"bytes": size, "sha256": sha(raw)},
             "actual shared-codec bytes: " + name)
    h49 = struct.Struct("<49Q")
    hidden_words_checked = 0
    for name, count in (("old_H49", OLD_GROUPS), ("fresh_H49", FRESH_GROUPS)):
        raw = data[name]
        for i in range(count):
            row = h49.unpack_from(raw, 392 * i)
            need(all((w & MAG) <= ONE for w in row) and row[-1] == ONE,
                 "all saved hidden words finite in [-1,1] with exact +1 bias")
            hidden_words_checked += 49

    gids = list(struct.unpack("<" + "i" * FRESH_GROUPS, data["fresh_gids"]))
    need(len(set(gids)) == FRESH_GROUPS and all(g >= 0 for g in gids),
         "all unique nonnegative saved fresh group IDs")
    gid_offset = {g: 392 * i for i, g in enumerate(gids)}
    ids = list(struct.iter_unpack("<5i", data["identities"]))
    canonical_ids = json.dumps(ids, separators=(",", ":"), allow_nan=False).encode()
    need(sha(canonical_ids) == expected["identities_canonical_sha256"],
         "same complete 13165 original row identities")
    fixed = struct.unpack("<686Q", data["fixed_words"])
    need(all(finite(w) for w in fixed), "all fixed source words finite")
    q0, lower, upper = fixed[:147], fixed[147:294], fixed[294:441]
    B49, parent = fixed[441:490], fixed[490:686]
    need(all(order(l) <= order(u) for l, u in zip(lower, upper)),
         "all original directed box endpoints ordered")
    pieces = {"q0": data["fixed_words"][:1176],
              "lower": data["fixed_words"][1176:2352],
              "upper": data["fixed_words"][2352:3528],
              "B49": data["fixed_words"][3528:3920],
              "parent196": data["fixed_words"][3920:5488]}
    need(set(expected["fixed_components"]) == set(pieces), "five fixed source roles")
    for name, raw in pieces.items():
        need(expected["fixed_components"][name] ==
             {"bytes": len(raw), "sha256": sha(raw)}, "fixed component identity: " + name)
    need(sha(data["rhs"]) == expected["dense_rhs_sha256"], "same complete directed RHS")
    dense = hashlib.sha256()
    matrix = bytearray() if target == "native" else None
    dense_source = bytearray() if target == "source" else None
    last_old = last_fresh = -1
    order_rows = []
    q_struct = struct.Struct("<147Q")
    native_struct = struct.Struct("<148Q")

    for i, (origin, row_id, gid, witness, competitor) in enumerate(ids):
        need(origin == (0 if i < OLD_ACTIVE else 1), "old8865 then fresh4300")
        need(witness in range(6) and competitor in range(6) and witness != competitor
             and (witness in (1, 2, 3) or competitor in (1, 2, 3)),
             "saved active comparison identities")
        if origin == 0:
            need(last_old < row_id < 19959 and 0 <= gid < OLD_GROUPS,
                 "original old active row order")
            last_old = row_id
            hidden = h49.unpack_from(data["old_H49"], 392 * gid)
        else:
            need(last_fresh < row_id < 10322 and gid in gid_offset,
                 "original fresh active row order and group")
            last_fresh = row_id
            hidden = h49.unpack_from(data["fresh_H49"], gid_offset[gid])
        row = [0] * D
        for action, negative in ((witness, False), (competitor, True)):
            if action not in (1, 2, 3):
                continue
            start = (action - 1) * 49
            for j, word in enumerate(hidden):
                value = word ^ (SIGN if negative else 0)
                if origin == 0 and (word & MAG) == 0:
                    value = 0
                row[start + j] = value
        need(all((w & MAG) <= ONE for w in row) and any((w & MAG) == ONE for w in row),
             "full active coefficient range and exact unit")
        encoded_row = q_struct.pack(*row)
        dense.update(encoded_row)
        if target == "source":
            dense_source.extend(encoded_row)
        rhs_word = struct.unpack_from("<Q", data["rhs"], 8 * i)[0]
        need(finite(rhs_word), "original directed RHS finite")
        if target == "native":
            matrix.extend(native_struct.pack(*[w ^ SIGN for w in row], rhs_word ^ SIGN))
        order_rows.append((origin, row_id, gid, witness, competitor))
    need(dense.hexdigest() == expected["dense_A_sha256"],
         "lossless reconstructed A equals complete independently saved dense A")
    if target == "source":
        source_A = bytes(dense_source)
        need(len(source_A) == ACTIVE * D * 8 and sha(source_A) == expected["dense_A_sha256"],
             "complete original dense A bytes")
        metadata = {
            "schema": "hepta.q147-shared-to-source.lossless-adapter.v1",
            "dimension": D, "active_rows": ACTIVE, "box_rows_added": 0,
            "source_A_bytes": len(source_A), "source_A_sha256": sha(source_A),
            "source_rhs_sha256": sha(data["rhs"]),
            "source_identity_words_sha256": sha(data["identities"]),
            "source_identity_canonical_sha256": sha(canonical_ids),
            "source_fixed_words_sha256": sha(data["fixed_words"]),
            "direction": "unchanged source A*q>=rhs; no native sign flips",
            "source_H49_words_checked": hidden_words_checked,
            "source_active_coefficient_words_checked": ACTIVE * D,
            "source_fixed_F64_words_checked": 686,
            "numeric_F64_operations": 0, "common_compiler_calls": 0,
            "saved_bounds_Belief_or_model_recomputed": False,
            "new_witnesses_or_targets_selected": False,
            "existing_dense_matrix_replayed_without_numerical_compilation": True,
            "fixed_constant_or_B_trust_gates_must_be_bound_by_caller": True,
        }
        return {"A_words": source_A, "rhs_words": data["rhs"],
                "fixed_words": data["fixed_words"], "identities_words": data["identities"],
                "v_words": pieces["q0"], "lower_words": pieces["lower"],
                "upper_words": pieces["upper"], "fixed_B49_words": pieces["B49"],
                "parent196_words": pieces["parent196"], "metadata": metadata}
    # These are the original directed box bounds, not truncated LP epigraphs.
    # The new finite order is 147 upper rows followed by 147 lower rows.
    for origin, endpoint, word in ((2, upper, ONE), (3, lower, ONE | SIGN)):
        for j in range(D):
            row = [0] * D
            row[j] = word
            rhs_word = endpoint[j] if origin == 2 else endpoint[j] ^ SIGN
            matrix.extend(native_struct.pack(*row, rhs_word))
            order_rows.append((origin, j, -1, -1, -1))

    need(len(matrix) == TOTAL * (D + 1) * 8 and len(order_rows) == TOTAL,
         "complete 13165 active and294 box rows")
    row_ids = b"".join(struct.pack("<5i", *row) for row in order_rows)
    raw_matrix = bytes(matrix)
    metadata = {
        "schema": "hepta.q147-shared-to-native.lossless-adapter.v1",
        "dimension": D, "active_rows": ACTIVE, "box_rows": 294, "total_rows": TOTAL,
        "dense_A_sha256": dense.hexdigest(), "dense_rhs_sha256": sha(data["rhs"]),
        "native_matrix_bytes": len(raw_matrix), "native_matrix_sha256": sha(raw_matrix),
        "native_row_ids_bytes": len(row_ids), "native_row_ids_sha256": sha(row_ids),
        "source_identity_canonical_sha256": sha(canonical_ids),
        "direction": "source A*q>=rhs becomes bitwise a=-A, b=-rhs",
        "box_order": "147 upper +e_j<=U_j then147 lower -e_j<=-L_j",
        "box_identity_words": "[2_or_3,coordinate,-1,-1,-1], little-endian i32",
        "v_and_initial_x": "unchanged original R3 Q147 words",
        "initial_all_M_lambda_words": "positive zero",
        "initial_v_inside_directed_box": all(order(l) <= order(v) <= order(u)
                                             for l, v, u in zip(lower, q0, upper)),
        "initial_primal_feasibility_required": False,
        "source_H49_words_checked": hidden_words_checked,
        "source_active_coefficient_words_checked": ACTIVE * D,
        "source_fixed_F64_words_checked": 686,
        "numeric_F64_operations": 0, "common_compiler_calls": 0,
        "saved_bounds_Belief_or_model_recomputed": False,
        "new_witnesses_or_targets_selected": False,
        "existing_dense_matrix_replayed_without_numerical_compilation": True,
        "fixed_constant_or_B_trust_gates_must_be_bound_by_caller": True,
    }
    return {"matrix": raw_matrix, "v_words": pieces["q0"],
            "lower_words": pieces["lower"], "upper_words": pieces["upper"],
            "fixed_B49_words": pieces["B49"], "parent196_words": pieces["parent196"],
            "row_identity_words": row_ids, "metadata": metadata}

