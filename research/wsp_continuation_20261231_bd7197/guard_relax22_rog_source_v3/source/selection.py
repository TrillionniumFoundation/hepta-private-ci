"""Deterministic TRAIN-only removal masks; no solver or heldout input."""
from .rational import Q, need, digest

WRONG_IDS = (24220006,24220007,24220046,24220047,24220064,24220065,24220076,24220077,24220090,24220091,24220104,24220105,24220112,24220113,24220120,24220121,24420020,24420021,24420042,24420043,24420104,24420105)
CORRECT_IDS = (24220000,24220001,24220002,24220003,24220004,24220005,24220008,24220009,24220010,24220011,24220012,24220013,24220014,24220015,24220016,24220017,24420000,24420001,24420002,24420003,24420004,24420005)
FAMILY_COUNTS = {"markov_iid":8, "forced_iid":3}
ARM_ORDER = ("ORIGINAL379", "WRONG22_RELAX357", "CORRECT22_RELAX357")
EXPECTED_NON_GUARD = {"NONNEGATIVE_PRIMARY_TYPE":12,
    "ORIGINAL_PARENT_L1_BUDGET":1, "FINITE_F32_HALFWORD_HULL":12}

def build(problem, a, save, emit):
    rows = problem["rows"]
    need(type(rows) is tuple and len(rows) == 379, "ORIGINAL379_REQUIRED")
    identity = problem["train_identity"]
    need(type(identity) is tuple and len(identity) == 384, "ALL384_IDENTITIES")
    need(problem["objective"]["row_ids"] == tuple(r["row_id"] for r in identity),
         "SHARED_OBJECTIVE_IDS")
    protected = {}
    for r in problem["data"]["protected_rows"]:
        i = r["original_index"]
        need(i not in protected and r["required"] > 0, "STRICT_POSITIVE_ORIGINAL_MARGIN")
        need(identity[i]["row_id"] == r["row_id"], "ORIGINAL_PROTECTED_IDENTITY")
        protected[i] = r
    need(len(protected) == 354, "ALL354")
    wrong = tuple(sorted(r["row_id"] for i,r in protected.items()
                         if Q(r["sign"]) != problem["y"][i]))
    need(wrong == WRONG_IDS, "ACTUAL_FIXED_WRONG22")
    need(all(r["role"] == "dynamic_old_sign" for r in protected.values()
             if r["row_id"] in WRONG_IDS), "DYNAMIC_WRONG_ONLY")
    pairs = {}
    for i,r in enumerate(identity):
        need(r["split"] == "train", "TRAIN_ONLY")
        key = tuple(r[k] for k in ("kind","scenario","scenario_index","seed","pair"))
        pairs.setdefault(key, []).append(i)
    need(len(pairs) == 192, "ORIGINAL192_PAIRS")
    wrong_pairs, eligible = [], {f:[] for f in FAMILY_COUNTS}
    for key, indices in pairs.items():
        a.due()
        need(len(indices) == 2 and {identity[i]["mirror"] for i in indices} == {-1,1},
             "TWO_OPPOSITE_ORIGINAL_MIRROR_IDS")
        i,j = indices
        need(problem["y"][i] == -problem["y"][j], "MIRROR_LABEL_IDENTITY")
        ids = tuple(sorted(identity[i]["row_id"] for i in indices))
        if any(rid in WRONG_IDS for rid in ids):
            need(all(rid in WRONG_IDS for rid in ids), "WHOLE_WRONG_PAIR")
            wrong_pairs.append((key,ids))
        if key[1] in eligible and all(i in protected
            and protected[i]["role"] == "dynamic_old_sign"
            and Q(protected[i]["sign"]) == problem["y"][i] for i in indices):
            eligible[key[1]].append((key,ids))
        a.mark("selection_pair_metadata_checks_completed")
    need(len(wrong_pairs) == 11 and {f:sum(k[1] == f for k,v in wrong_pairs)
         for f in FAMILY_COUNTS} == FAMILY_COUNTS, "WRONG_8_PLUS3_FAMILY_PAIRS")
    selected = []
    for family,count in FAMILY_COUNTS.items():
        ordered = sorted(eligible[family], key=lambda v:(v[0][3],v[0][4],v[1]))
        need(len(ordered) >= count, "ENOUGH_CORRECT_PAIRS")
        selected.extend(ordered[:count])
    correct = tuple(sorted(i for k,ids in selected for i in ids))
    need(correct == CORRECT_IDS and len(correct) == 22, "FROZEN_CORRECT22")
    guard_rows = {}
    counts = {k:0 for k in EXPECTED_NON_GUARD}
    for index,row in enumerate(rows):
        kind = row["origin"]["kind"]
        if kind == "ORIGINAL_PROTECTED_TRAIN_ROW":
            rid = row["origin"]["row_id"]
            need(rid not in guard_rows, "UNIQUE_GUARD_ID")
            guard_rows[rid] = index
        else:
            need(kind in counts, "NO_UNDECLARED_CONSTRAINT_KIND")
            counts[kind] += 1
    need(counts == EXPECTED_NON_GUARD and len(guard_rows) == 354,
         "25_NON_GUARD_AND354_GUARD")
    need(set(guard_rows) == {r["row_id"] for r in protected.values()}, "GUARD_JOIN")
    immutable = {"original_rows_sha256":digest(rows), "common_Q_sha256":digest(problem["Q"]),
        "common_f_sha256":digest(problem["f"]), "common_c_sha256":digest(problem["c"]),
        "common_a0_sha256":digest(problem["a0"]), "original_parent_budget":4,
        "wrong_pairs":tuple(wrong_pairs), "correct_pairs":tuple(selected),
        "matched":"count/family/mirror/role; not margin,difficulty,leverage or propensity",
        "old48_words":problem["domain"]["original_old24_words"]}
    arms = []
    for label,removed in zip(ARM_ORDER,((),WRONG_IDS,CORRECT_IDS)):
        removed_set = set(removed)
        removed_indices = tuple(guard_rows[rid] for rid in removed)
        kept_indices = tuple(i for i in range(379) if i not in set(removed_indices))
        kept = tuple(rows[i] for i in kept_indices)
        need(len(kept) == (379 if label == "ORIGINAL379" else 357), "ARM_COUNT")
        need(all(row in kept for row in rows
                 if row["origin"]["kind"] != "ORIGINAL_PROTECTED_TRAIN_ROW"),
             "ALL25_OTHER_CONSTRAINTS_UNCHANGED")
        arm = {"label":label,"rows":kept,"original_indices":kept_indices,
               "removed_row_ids":removed,"removed_original_indices":removed_indices,
               "removed_rows":tuple(rows[i] for i in removed_indices),
               "retained_rows_sha256":digest(kept),
               "all_original379_contract_retained":not removed,
               "conditional_train_ceiling":384 if label == "WRONG22_RELAX357" else 362}
        save(label+"_DOMAIN.private.json",arm)
        arms.append(arm)
    seal = {"schema":"hepta.guard-relax22.selection-seal.v1",**immutable,
        "arms":tuple({k:v for k,v in arm.items() if k not in ("rows","removed_rows")} for arm in arms),
        "all_three_masks_fixed_before_any_QP":True,"training_labels_already_used":384,
        "exposed_or_heldout_rows":0,"feature_mirror_exact_symmetry_claimed":False,
        "correct_count_ceiling_is_attainability":False}
    save("SELECTION_SEAL.private.json",seal)
    emit("SELECTION_FROZEN",{"sha256":digest(seal),"rows":(379,357,357)})
    return tuple(arms),seal
