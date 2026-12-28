"""Same original Q147 rows; no optimizer, Actor, witness choice, or import work.
The caller verifies every input/source pin and supplies one fixed budget.
Saved intervals, RN error bounds, masks, scores, witnesses and targets are inputs.
"""
import gzip
import hashlib
import json
import math
import struct
import zipfile
from fractions import Fraction as F
from pathlib import Path

Q = (1, 2, 3)
BETA = (0, 0, 0, 0, -1, 1)
GUARD = F(1, 1 << 36)
MARGIN = F(1, 1 << 20)
RHO = F(1)
CURVATURE = F(1, 10)

def need(ok, why):
    if not ok:
        raise ValueError(why)

def add(count, name, amount=1):
    count[name] = count.get(name, 0) + amount

def read_json(root, name):
    b = (Path(root) / name).read_bytes()
    return json.loads(gzip.decompress(b) if name.endswith(".gz") else b)

def frac(x):
    return F.from_float(float(x))

def dot(a, b):
    need(len(a) == len(b), "complete exact dot dimensions")
    return sum((x * y for x, y in zip(a, b)), F(0))

def upward(q):
    x = float(q)
    need(math.isfinite(x), "finite directed conversion")
    if F(x) < q:
        x = math.nextafter(x, math.inf)
    need(F(x) >= q and F(math.nextafter(x, -math.inf)) < q,
         "unique least binary64 upper enclosure")
    return x

def downward(q):
    x = float(q)
    need(math.isfinite(x), "finite directed conversion")
    if F(x) > q:
        x = math.nextafter(x, -math.inf)
    need(F(x) <= q and F(math.nextafter(x, math.inf)) > q,
         "unique greatest binary64 lower enclosure")
    return x

def power(k):
    return F(1 << k) if k >= 0 else F(1, 1 << (-k))

def qrow(np, h, witness, competitor, old):
    """Raw-word implementation of the original finite +/- H assignment.
    Old zero +=/-= H canonicalizes zero to +0; new sign*H keeps/flips it.
    Nonzero +/-1 products are exact. Original old C raw SHA is independent.
    """
    need(witness != competitor and witness in range(6) and competitor in range(6),
         "distinct legal action indices")
    words = list(struct.unpack("<49Q", h.tobytes()))
    result = [0] * 147
    for action, negative in ((witness, False), (competitor, True)):
        if action not in Q:
            continue
        start = (action - 1) * 49
        for j, word in enumerate(words):
            value = word ^ ((1 << 63) if negative else 0)
            if old and (word & ((1 << 63) - 1)) == 0:
                value = 0
            result[start + j] = value
    return np.frombuffer(struct.pack("<147Q", *result), dtype="<f8").copy()

def head(np, model):
    n = model["network"]
    need(len(n["w2"]) == len(n["b2"]) == 4
         and all(len(row) == 48 for row in n["w2"]), "original 4x49 head")
    t = np.asarray([row + [bias] for row, bias in zip(n["w2"], n["b2"])],
                   dtype="<f8").reshape(196)
    need(np.isfinite(t).all(), "finite original head")
    return t

def array_pin(a):
    b = a.tobytes(order="C")
    return {"dtype": a.dtype.str, "shape": list(a.shape), "bytes": len(b),
            "sha256": hashlib.sha256(b).hexdigest()}

def compile_same_rows(np, root, budget, count):
    need(count.get("common_compile_started", 0) == 0, "one common compilation")
    add(count, "common_compile_started")
    budget("common_input_decode", 0)
    original = read_json(root, "EXACT_COEFFICIENTS.json.gz")
    quant = read_json(root, "ORIGINAL_QUANTIZATION_BOUNDS.json.gz")
    old_selected = read_json(root, "OLD_SELECTED_TARGET.json")
    selected = read_json(root, "NEW_FIXED_TARGET.private.json")["selected"]
    witnesses = read_json(root, "NEW_WITNESSES_BEFORE_LP.private.json.gz")
    new_rows = read_json(root, "NEW_COMPARISONS_BEFORE_LP.private.json.gz")
    prior = read_json(root, "COMPILE_REPORT.private.json")
    binding = read_json(root, "ORIGINAL_WORD_ARRAY_BINDINGS.json")
    model = read_json(root, "R3_MODEL.json.gz")
    bounds_raw = gzip.decompress((Path(root) / "ORIGINAL_QUANTIZATION_BOUNDS.json.gz").read_bytes())
    need(len(bounds_raw) == binding["original_bounds_uncompressed"]["bytes"] and
         hashlib.sha256(bounds_raw).hexdigest() == binding["original_bounds_uncompressed"]["sha256"],
         "losslessly restored original pre-solver RN bounds")
    raw_model = (Path(root) / "R3_MODEL.json.gz").read_bytes()
    need(hashlib.sha256(raw_model).hexdigest() == old_selected["R3_checkpoint_sha256"],
         "same original R3 initializer")
    with zipfile.ZipFile(Path(root) / "ORIGINAL_H_AND_HEAD_WORDS.npz") as z:
        need(set(z.namelist()) == {"H.npy", "parent.npy", "reference.npy"},
             "only three original arrays")
        for name, pin in binding["copied_arrays"].items():
            b = z.read(name + ".npy")
            need(len(b) == pin["full_npy_bytes"] and
                 hashlib.sha256(b).hexdigest() == pin["full_npy_sha256"],
                 "original complete npy bytes")
    with np.load(Path(root) / "ORIGINAL_H_AND_HEAD_WORDS.npz", allow_pickle=False) as z:
        H, parent_a, reference_a = (z[n].copy() for n in ("H", "parent", "reference"))
    need(H.shape == (8202, 49) and parent_a.shape == reference_a.shape == (196,),
         "original dimensions")
    for a in (H, parent_a, reference_a):
        need(a.dtype.str == "<f8" and a.flags.c_contiguous and np.isfinite(a).all(),
             "original finite binary64 arrays")
    need(np.all(np.abs(H) <= 1) and np.all(H[:, -1] == 1),
         "original hidden range and exact bias")
    centers = original["centers"]
    old_rows = original["rows"] + old_selected["selected"]["extra_comparisons"]
    need(len(centers) == 8202 and len(original["rows"]) == 19943
         and len(old_rows) == 19959, "all original and fixed old-target rows")
    need(F(original["rho"]) == RHO and F(original["head_radius_squared"]) == 16
         and F(original["margin"]) == MARGIN, "original mathematical constants")
    theta0 = head(np, model)
    base, parent, reference = map(lambda a: list(map(frac, a)),
                                 (theta0, parent_a, reference_a))
    belief2 = sum(((base[j] - parent[j]) ** 2 for j in range(147, 196)), F(0))
    reference2 = sum(((a - b) ** 2 for a, b in zip(reference, parent)), F(0))
    need(reference2 == F(old_selected["total_head_cap_squared_exact"])
         and reference2 - belief2 == F(old_selected["Q_radius_squared_exact"]),
         "inherited target identity without reinstating reference cap")
    radius2 = F(16) - belief2
    half = F(prior["old"]["outer_box_halfside_exact"])
    need(radius2 > 0 and F(147) * half * half <= radius2
         < F(147) * (half + power(-128)) ** 2, "saved exact inward box")
    need(belief2 == F(prior["old"]["fixed_Belief_norm_squared_exact"])
         and radius2 == F(prior["old"]["Q_radius_squared_exact"]),
         "same fixed B49 norm and radius4")
    add(count, "head_norm_summands", 196 + 49)
    domain = quant["domain_rows"]
    need(quant["before_any_solver"] is True and quant["coordinates"] == 147
         and quant["old_rows"] == 19959 and len(domain) == 147
         and len(quant["old_comparison_E_exact"]) == 19959, "saved bound extents")
    lower, upper, delta, inner_lo, inner_hi = [], [], [], [], []

    for j, row in enumerate(domain):
        budget("saved_domain_verify", j)
        need(row["coordinate"] == j and F(row["parent_exact"]) == parent[j],
             "same parent coordinate")
        maximum = abs(parent[j]) + half
        exponent, e = row["binade_exponent"], F(row["rounding_error_bound_exact"])
        need(F(row["maximum_magnitude_exact"]) == maximum
             and 0 < maximum < F(1 << 128) - F(1 << 103)
             and power(exponent) <= maximum < power(exponent + 1)
             and e == power(max(exponent - 24, -150)), "original RN32 domain bound")
        lo, hi = parent[j] - half + e, parent[j] + half - e
        need(lo == F(row["inner_lower_exact"]) and hi == F(row["inner_upper_exact"])
             and lo < hi, "original exact shrunken parameter box")
        low, high = upward(lo), downward(hi)
        need(F(low) == F(row["LP_lower_F64_exact"])
             and F(high) == F(row["LP_upper_F64_exact"]) and low <= high,
             "same directed binary64 bounds")
        need(abs(base[j] - parent[j]) <= half, "R3 in original outer box")
        lower.append(low); upper.append(high); delta.append(e)
        inner_lo.append(lo); inner_hi.append(hi)
        add(count, "saved_domain_coordinate_checks")
    db = [base[j] - reference[j] for j in range(147, 196)]
    old_cache, old_trust_d, trust_min = [], [], F(1)
    for gi, center in enumerate(centers):
        if gi % 32 == 0:
            budget("fixed_belief_exact_cache", gi)
        h = list(map(frac, H[gi]))
        d = dot(h, db)
        add(count, "fixed_belief_exact_dot_products")
        add(count, "fixed_belief_exact_dot_terms", 49)
        need(RHO - d >= 0 and RHO + d >= 0, "both original fixed-B trust rows")
        add(count, "fixed_belief_trust_checks", 2)
        trust_min = min(trust_min, RHO - abs(d))
        iv = {k: F(v) for k, v in center["interval"].items()}
        need(abs(iv["z0"]) + RHO < 700, "unchanged clip-free trust interval")
        mid = iv["t_mid"] + iv["g_mid"] * d
        err = iv["eps0"] + RHO * iv["eps1"] + CURVATURE * d * d
        need(err >= 0, "nonnegative inherited interval error")
        old_cache.append((mid, err))
        old_trust_d.append(d)
    need(trust_min == F(prior["old"]["fixed_Belief_minimum_trust_slack_exact"]),
         "same complete fixed B trust summary")
    Aold = np.empty((19959, 147), dtype="<f8")
    rhsold = np.empty(19959, dtype="<f8")
    old_original_rhs, old_ids, extra_parent = [], [], {}
    old_constants = 0
    for i, row in enumerate(old_rows):
        if i % 128 == 0:
            budget("old_comparison_compilation", i)
        gi, w, u, beta = (row[k] for k in ("group_index", "witness", "unsafe", "beta"))
        need(type(gi) is int and 0 <= gi < 8202 and beta == BETA[w] - BETA[u],
             "same original row action coefficient")
        need(row["group"] == centers[gi]["group"], "original group identity")
        Aold[i] = qrow(np, H[gi], w, u, True)
        mid, err = old_cache[gi]
        absolute = F(row["margin"]) - (beta * mid - abs(beta) * err)
        if i >= 19943:
            if gi not in extra_parent:
                hf = list(map(frac, H[gi]))
                extra_parent[gi] = [dot(hf, parent[49*j:49*(j+1)]) for j in range(3)]
                add(count, "old_extra_parent_exact_dot_products", 3)
                add(count, "old_extra_parent_exact_dot_terms", 147)
            qp = extra_parent[gi]
            pd = (qp[w-1] if w in Q else F(0)) - (qp[u-1] if u in Q else F(0))
            need(absolute - pd == F(row["rhs_centered_parent_exact"]),
                 "same old selected RHS after exact parent translation")
        e = F(quant["old_comparison_E_exact"][i])
        need(e >= 0, "reused nonnegative original RN reserve")
        exact_rhs = absolute + GUARD + e
        rhsold[i] = upward(exact_rhs)
        old_original_rhs.append(absolute)
        variable = w in Q or u in Q
        if variable:
            old_ids.append(i)
        else:
            need(e == 0 and absolute + GUARD <= 0 and exact_rhs <= 0
                 and rhsold[i] <= 0, "complete old exact constant gate")
            old_constants += 1
            add(count, "old_exact_constant_comparisons")
        add(count, "old_comparison_rows_compiled")
        add(count, "saved_old_RN_reserves_reused")
    old_hash = hashlib.sha256(Aold[:19943].tobytes()).hexdigest()
    need(old_hash == binding["C_Q147_row_major_data_sha256"]
         and Aold[:19943].nbytes == binding["C_Q147_data_bytes"],
         "all original C Q-column words including zero signs")
    need(len(old_ids) == 8865 and old_constants == 11094, "all old active/constant rows")

    budget("fresh_saved_input_decode", 0)
    with np.load(Path(root) / "FRESH5_H49.npz", allow_pickle=False) as z:
        need(set(z.files) == {"H", "masks", "world_offsets"}, "complete saved fresh arrays")
        FH, masks, offsets = (z[n].copy() for n in ("H", "masks", "world_offsets"))
    need(FH.shape == (7140, 49) and FH.dtype.str == "<f8"
         and FH.flags.c_contiguous and np.isfinite(FH).all()
         and np.all(np.abs(FH) <= 1) and np.all(FH[:, -1] == 1),
         "saved fresh hidden words and normalized bias")
    need(masks.shape == (7140, 6) and masks.dtype.str == "|b1"
         and offsets.shape == (17,) and offsets.dtype.str == "<i8",
         "saved fresh mask/offset types")
    off = list(map(int, offsets))
    need(off[0] == 0 and off[-1] == 7140
         and all(a < b for a, b in zip(off, off[1:])), "16 fixed world slices")
    need((selected["rank"], selected["world"], selected["state"],
          selected["target_action"]) == (2, 1, 86, 2), "original fixed Fresh5 target")
    forced = {}
    for item in selected["required_groups"]:
        need(len(item["required_actions"]) == 1 and item["group_index"] not in forced,
             "five independently bound forced keys")
        forced[item["group_index"]] = item
    need(len(forced) == 5 and len(witnesses) == 4448 and len(new_rows) == 10322,
         "frozen fresh cardinalities")
    groups, membership, row_order = {}, set(), []
    for wi, witness in enumerate(witnesses):
        if wi % 64 == 0:
            budget("saved_witness_identity", wi)
        gid = witness["group_index"]
        members = [tuple(x) for x in witness["members"]]
        need(type(gid) is int and gid >= 0 and gid not in groups
             and members == sorted(set(members)) and members
             and list(members[0]) == witness["canonical_member"], "same canonical membership")
        world0, state0 = members[0]
        need(type(world0) is int and 0 <= world0 < 16
             and type(state0) is int and 0 <= state0 < off[world0+1]-off[world0],
             "canonical member in frozen original world")
        index0 = off[world0] + state0
        h = FH[index0].copy()
        hb, mb = h.tobytes(), masks[index0].tobytes()
        need(hashlib.sha256(hb + mb).hexdigest() == witness["key_sha256"],
             "original alias key from all H and mask words")
        for world, state in members:
            need(type(world) is int and 0 <= world < 16 and type(state) is int
                 and 0 <= state < off[world+1]-off[world] and (world, state) not in membership,
                 "fresh members form a partition")
            index = off[world] + state
            need(FH[index].tobytes() == hb and masks[index].tobytes() == mb,
                 "every original same-key hidden and legal-mask word")
            membership.add((world, state))
            add(count, "saved_fresh_member_identity_checks")
        legal = [a for a, bit in enumerate(mb) if bit]
        safe, w = witness["safe_intersection"], witness["witness"]
        need(legal == witness["legal"] and safe == sorted(set(safe)) and safe
             and set(safe).issubset(legal) and w in safe, "saved common-safe witness")
        is_forced = gid in forced
        need(witness["forced_target_or_path"] is is_forced
             and witness["stronger_forced_rule"] is is_forced, "same forced/ordinary branch")
        competitors = [a for a in legal if a != w] if is_forced else [a for a in legal if a not in safe]
        need(competitors == witness["competitors"], "same compared actions; no reselection")
        if is_forced:
            item = forced[gid]
            need(item["key_sha256"] == witness["key_sha256"]
                 and item["required_actions"] == [w]
                 and item["safe_intersection"] == safe, "original target/path requirement")
            for requirement in item["requirements"]:
                need((requirement["world"], requirement["state"]) in members
                     and requirement["action"] == w, "original target/path state binding")
        sb = bytes.fromhex(witness["saved_R3_scores_F64_hex"])
        need(len(sb) == 48, "six complete saved score words")
        scores = struct.unpack("<6d", sb)
        need(all(math.isfinite(v) for v in scores) and scores[0] == 0,
             "finite original scores, no sigmoid or Actor replay")
        groups[gid] = {"H": h, "scores": list(map(F, scores)), "witness": w,
                       "members": members, "key_sha256": witness["key_sha256"]}
        row_order.extend((gid, w, u, is_forced) for u in competitors)
        add(count, "saved_witness_groups_bound")
    need(len(membership) == 7140 and set(forced).issubset(groups)
         and len(row_order) == 10322, "complete fresh membership and every comparison")

    Anew = np.empty((4300, 147), dtype="<f8")
    rhsnew = np.empty(4300, dtype="<f8")
    new_ids, new_constants = [], 0
    for i, (row, identity) in enumerate(zip(new_rows, row_order)):
        if i % 128 == 0:
            budget("new_comparison_compilation", i)
        gid, w, u, is_forced = identity
        need(row["row_index"] == i
             and (row["group_index"], row["witness"], row["competitor"],
                  row["forced_target_or_path"]) == identity, "full original fresh row order")
        g = groups[gid]
        scores = g["scores"]
        c = (F(0) if w in Q else scores[w]) - (F(0) if u in Q else scores[u])
        need(c == F(row["constant_difference_exact"]), "same fixed terminal contribution")
        variable = w in Q or u in Q
        need(row["has_Q"] is variable and row["added_to_numeric_LP"] is variable,
             "no dropped variable or constant row")
        if variable:
            k = len(new_ids)
            need(row["variable_row_index"] == k, "original fresh active-row order")
            margin = MARGIN if u < w else F(0)
            e = F(row["quantization_error_bound_exact"])
            need(e >= 0 and F(row["original_margin_exact"]) == margin
                 and F(row["construction_guard_exact"]) == GUARD,
                 "unchanged strict tie margin, saved RN reserve and guard")
            exact_rhs = margin - c + e + GUARD
            need(exact_rhs == F(row["tightened_RHS_exact"]), "original exact tightened RHS")
            rh = upward(exact_rhs)
            need(F(rh) == F(row["upward_F64_RHS_exact"]), "identical directed fresh RHS")
            Anew[k] = qrow(np, g["H"], w, u, False)
            rhsnew[k] = rh
            new_ids.append(i)
            add(count, "new_variable_rows_compiled")
            add(count, "saved_new_RN_reserves_reused")
        else:
            passed = c > 0 if u < w else c >= 0
            need(passed and row["constant_pass"] is True
                 and row["exact_rule"] == ("strict_positive" if u < w else "nonnegative")
                 and F(row["construction_guard_exact"]) == 0
                 and F(row["quantization_error_bound_exact"]) == 0,
                 "all original fresh constant and tie conditions")
            new_constants += 1
            add(count, "new_exact_constant_comparisons")
        add(count, "new_comparison_rows_bound")
    need(len(new_ids) == 4300 and new_constants == 6022, "complete new active/constants")
    A = np.ascontiguousarray(np.vstack((Aold[old_ids], Anew)), dtype="<f8")
    rhs = np.ascontiguousarray(np.r_[rhsold[old_ids], rhsnew], dtype="<f8")
    identities = []
    for i in old_ids:
        r = old_rows[i]
        identities.append([0, i, r["group_index"], r["witness"], r["unsafe"]])
    for i in new_ids:
        r = new_rows[i]
        identities.append([1, i, r["group_index"], r["witness"], r["competitor"]])
    need(A.shape == (13165, 147) and rhs.shape == (13165,) and len(identities) == 13165
         and np.isfinite(A).all() and np.isfinite(rhs).all()
         and np.all(np.abs(A) <= 1) and np.all(np.any(np.abs(A) == 1, axis=1)),
         "complete normalized active matrix; no zero row or rescaling")
    lower_a, upper_a = (np.asarray(v, dtype="<f8") for v in (lower, upper))
    q0 = theta0[:147].copy()
    report = {
        "same_original_C_Q_words_sha256": old_hash,
        "old_comparisons": 19959, "old_active": 8865, "old_constants": 11094,
        "new_comparisons": 10322, "new_active": 4300, "new_constants": 6022,
        "all_comparisons": 30281, "all_active": 13165, "all_constants": 17116,
        "fixed_B_trust_checks": count["fixed_belief_trust_checks"],
        "fixed_B_norm_squared_exact": str(belief2),
        "original_Q_radius_squared_exact": str(radius2),
        "outer_box_halfside_exact": str(half),
        "minimum_fixed_B_trust_slack_exact": str(trust_min),
        "R3_inside_same_directed_inner_box": all(F(lower[j]) <= base[j] <= F(upper[j])
                                                   for j in range(147)),
        "A": array_pin(A), "rhs": array_pin(rhs), "q0": array_pin(q0),
        "lower": array_pin(lower_a), "upper": array_pin(upper_a),
        "identities_sha256": hashlib.sha256(json.dumps(identities, separators=(",", ":")).encode()).hexdigest(),
        "saved_RN_bound_values_recomputed": False,
        "saved_RN_bound_values_scope": "old/new per-row E reserves; 147 coordinate formulas ARE independently checked",
        "witness_selection_calls": 0, "new_interval_log_tanh_exp_calls": 0,
        "actual_Actor_or_value_qualification": False,
        "numeric_rows_are_exact_feasibility_proof": False,
        "historical_LP_min_Linf_and_proposed_native_L2_are_different_objectives": True
    }
    add(count, "common_compile_completed")
    budget("common_compilation_completed", 13165)
    return {"A": A, "rhs": rhs, "q0": q0, "lower": lower_a, "upper": upper_a,
            "identities": identities, "report": report, "model": model, "theta0": theta0,
            "parent_exact": parent, "reference_exact": reference, "H": H,
            "old_rows": old_rows, "old_original_rhs": old_original_rhs,
            "old_fixed_cache": old_cache, "old_trust_d_exact": old_trust_d,
            "old_centers": centers, "parent_words": parent_a,
            "new_rows": new_rows, "groups": groups,
            "delta_exact": delta, "inner_lower_exact": inner_lo, "inner_upper_exact": inner_hi,
            "halfside": half, "fixed_B_trust_already_verified": True}
