"""Conditional Q32 fold of already-computed Q52 rows; no quantizer/model/I/O."""
from fractions import Fraction
from saved_internal_law import bounded, need
from saved_law_catalog import ORDER, vertices, ratio, conditional_acceptance
from conditional_law_inputs import admit, exact_pair, COUNTS, ROOT_DEN, FIVE

KINDS = ("old_table", "same_capture", "exact_products", "qplus")
WEIGHTS = tuple(tuple(Fraction(n, ROOT_DEN) for n in pair) for pair in COUNTS)
TV = Fraction(63, 2 * (1 << 52))


def new_record():
    return dict(schema="hepta.conditional-saved-Q52.fold.v1", complete=False,
        first_error=None, phase="admission", active=None, hash_bytes_reserved=0,
        hash_bytes_completed=0, hashes_completed=0, visible_words_checked=0,
        C_rows_joined=0, policy_rows_checked=0, mixture_rows_completed=0,
        vertex_vectors_completed=0, ratio_rows_completed=0, decomposition_rows=0,
        rational_operations_reserved=0, physical_accepted=False, result=None,
        new_model_calls=0, new_law_row_calls=0, new_quantizer_calls=0,
        new_LP_calls=0, new_exp_calls=0, new_log_calls=0, new_random_draws=0)


def reserve(record, bound):
    need(type(bound) is int and bound >= 0
         and record["rational_operations_reserved"] + bound <= 2_000_000,
         "conditional_rational_block_reservation")
    record["rational_operations_reserved"] += bound


def dyadic(value, exponent):
    need(type(value) is Fraction and value.numerator.bit_length() <= 4096
         and value.denominator.bit_length() <= exponent + 1
         and value.denominator & (value.denominator - 1) == 0,
         "saved_dyadic_field_bound")
    return bounded(value)


def five(vector, normalized=None):
    need(len(vector) == 4, "four_law_metrics")
    return (vector[0], vector[1], vector[2],
            bounded(vector[3] / 18000) if normalized is None else normalized, vector[3])


def row_layers(row, old):
    need(type(row) is dict and row.get("schema") == "hepta.saved-internal-law.row.v1"
         and type(old) in (list, tuple) and len(old) == 5, "complete_saved_row_and_old_table")
    for v in old:
        dyadic(v, 1074)
    for name, exponent in (("qplus", 1282), ("legacy_exact_products", 2148),
                           ("same_capture_table", 1074)):
        need(len(row[name]) == 4, "complete_four_fields:" + name)
        for v in row[name]:
            dyadic(v, exponent)
    dyadic(row["saved_normalized_MAC"], 1074)
    need(len(row["pstar_interval"]) == len(row["ranges"]) == 4, "four_complete_intervals")
    for name, exponent in (("pstar_interval", 160), ("ranges", 1074)):
        for pair in row[name]:
            need(len(pair) == 2, "ordered_interval_pair")
            dyadic(pair[0], exponent); dyadic(pair[1], exponent)
            need(pair[0] <= pair[1], "ordered_interval")
    need(row["universal_tv_bound"] == TV
         and row["qplus_normalized_MAC"] == row["qplus"][3] / 18000,
         "frozen_Q52_bound_and_exact_normalization")
    dyadic(row["expected_internal_tickets"], 208)
    need(2 <= row["expected_internal_tickets"] <= 4, "complete_internal_ticket_range")
    result = dict(old_table=tuple(old),
        same_capture=five(row["same_capture_table"], row["saved_normalized_MAC"]),
        exact_products=five(row["legacy_exact_products"]), qplus=five(row["qplus"]),
        low=five(tuple(v[0] for v in row["pstar_interval"])),
        high=five(tuple(v[1] for v in row["pstar_interval"])))
    for name in KINDS:
        ratio(result[name][0])
    return result


def mix5(state, mean, full):
    need(type(state) is int and state in (0, 1) and len(mean) == len(full) == 5,
         "fixed_observed_state_and_five_metrics")
    wm, wf = WEIGHTS[state]
    return tuple(bounded(wm * a + wf * b) for a, b in zip(mean, full))


def difference(a, b):
    return tuple(bounded(x - y) for x, y in zip(a, b))


def fold_vector(values, record, checkpoint):
    checkpoint(); reserve(record, 1600)
    result = vertices(values)
    record["vertex_vectors_completed"] += 1
    return result


def fold_matrix(rows, record, checkpoint):
    columns = [fold_vector([r[j] for r in rows], record, checkpoint) for j in range(5)]
    return [tuple(columns[j][i] for j in range(5)) for i in range(512)]


def gate(matrix, cids):
    need(len(matrix) == 512 and all(len(r) == 5 for r in matrix), "all_2560_gate_values")
    worst = []
    for j in range(5):
        i = max(range(512), key=lambda k: matrix[k][j])
        worst.append(dict(metric=FIVE[j], index=i, id=cids[i], delta=matrix[i][j]))
    return dict(worst=worst, first_four_nonpositive=all(v <= 0 for r in matrix for v in r[:4]),
                raw_MAC_nonpositive=all(r[4] <= 0 for r in matrix))


def decomposition(a, s, l, pl, ph, q):
    return dict(capture_minus_old=(bounded(s - a),) * 2,
        products_minus_capture=(bounded(l - s),) * 2,
        normalized_nodes_minus_products=(bounded(pl - l), bounded(ph - l)),
        Q52_minus_normalized_nodes=(bounded(q - ph), bounded(q - pl)),
        direct_Q52_minus_old=(bounded(q - a),) * 2)


def fold_saved_rows(train_ids, constraint_ids, rows, old_tables, feature_raw, q32_raw,
                    p_x, c_x, record, checkpoint):
    """Old tables/rows require the fixed caller's whole-payload/source authentication."""
    need(record == new_record() and callable(checkpoint), "fresh_conditional_fold_record")
    try:
        ids, cids, indices, states, prior = admit(train_ids, constraint_ids, feature_raw,
            q32_raw, p_x, c_x, record)
        need(type(rows) is dict and type(old_tables) is dict
             and tuple(rows) == tuple(old_tables) == ORDER, "same_three_frozen_complete_policies")
        prepared = {name: [] for name in ORDER}
        record["phase"] = "saved_rows"
        for name in ORDER:
            need(len(rows[name]) == len(old_tables[name]) == 1078, "all_P1078_policy_rows")
            for i in range(1078):
                checkpoint(); reserve(record, 256)
                record["active"] = dict(policy=name, index=i, id=ids[i])
                prepared[name].append(row_layers(rows[name][i], old_tables[name][i]))
                record["policy_rows_checked"] += 1
        delta = {name: [] for name in (*KINDS, "low", "high")}
        moments = {name: [[], []] for name in KINDS}
        pstar_moments, envelopes, tickets = [[], []], [], []
        record["phase"] = "conditional_mixture"
        for i, state in enumerate(states):
            checkpoint(); reserve(record, 256)
            record["active"] = dict(index=i, id=ids[i], observed_state=state)
            b, m, f = (prepared[name][i] for name in ORDER)
            for name in KINDS:
                selected = mix5(state, m[name], f[name])
                delta[name].append(difference(selected, b[name]))
                moments[name][0].append(b[name][0]); moments[name][1].append(selected[0])
            lo, hi = mix5(state, m["low"], f["low"]), mix5(state, m["high"], f["high"])
            delta["low"].append(difference(lo, b["high"]))
            delta["high"].append(difference(hi, b["low"]))
            pstar_moments[0].append(b["low"][0]); pstar_moments[1].append(hi[0])
            wm, wf = WEIGHTS[state]
            rb, rm, rf = (rows[name][i] for name in ORDER)
            osc = lambda r, j: r["ranges"][j][1] - r["ranges"][j][0]
            envelopes.append(five(tuple(bounded(TV * (osc(rb, j) + wm * osc(rm, j)
                                                        + wf * osc(rf, j))) for j in range(4))))
            tickets.append(bounded(wm * rm["expected_internal_tickets"]
                                   + wf * rf["expected_internal_tickets"] + state))
            record["mixture_rows_completed"] += 1
        record["active"] = None; record["phase"] = "same_mu_C512"
        folded = {name: fold_matrix([values[i] for i in indices], record, checkpoint)
                  for name, values in delta.items()}
        errors = fold_matrix([envelopes[i] for i in indices], record, checkpoint)
        ratios, primary = {}, {}
        for name, (base, candidate) in moments.items():
            reserve(record, 4096)
            primary[name] = (bounded(sum(base) / 1078), bounded(sum(candidate) / 1078))
            bv = fold_vector([base[i] for i in indices], record, checkpoint)
            cv = fold_vector([candidate[i] for i in indices], record, checkpoint)
            values = []
            for a, b in zip(cv, bv):
                reserve(record, 4); values.append(bounded(ratio(a) / ratio(b)))
                record["ratio_rows_completed"] += 1
            ratios[name] = values
        blo = fold_vector([pstar_moments[0][i] for i in indices], record, checkpoint)
        nhi = fold_vector([pstar_moments[1][i] for i in indices], record, checkpoint)
        pstar_ratio = []
        for a, b in zip(nhi, blo):
            reserve(record, 4); pstar_ratio.append(bounded(ratio(a) / ratio(b)))
            record["ratio_rows_completed"] += 1
        reserve(record, 256)
        need(primary["old_table"][1] == exact_pair(prior["primary_objective"])
             and primary["old_table"][1] - primary["old_table"][0] == exact_pair(prior["primary_delta"]),
             "original_Q32_P1078_result_reproduced")
        old = folded["old_table"]
        for j, item in enumerate(prior["group_max"]):
            expected = exact_pair(item["value"])
            need(max(r[j] for r in old) == old[item["index"]][j] == expected, "original_Q32_four_maxima")
        need(max(r[4] for r in old) == exact_pair(prior["raw_MAC"]["value"])
             and max(ratios["old_table"]) == exact_pair(prior["same_mu_ratio"]["value"]),
             "original_raw_MAC_and_same_mu_ratio_reproduced")
        record["phase"] = "error_decomposition"
        stages = {name: [[] for _ in range(5)] for name in
                  decomposition(*(Fraction(0) for _ in range(6)))}
        for i in range(512):
            checkpoint(); reserve(record, 128)
            for j in range(5):
                parts = decomposition(*(folded[k][i][j] for k in
                    ("old_table", "same_capture", "exact_products", "low", "high", "qplus")))
                low = sum(parts[k][0] for k in tuple(parts)[:4])
                high = sum(parts[k][1] for k in tuple(parts)[:4])
                need(low <= parts["direct_Q52_minus_old"][0] <= high, "outward_telescoping_enclosure")
                for name, pair in parts.items():
                    stages[name][j].append(pair)
            record["decomposition_rows"] += 1
        reserve(record, 8192)
        summaries = {name: [dict(metric=FIVE[j], min_lower=min(p[0] for p in values),
            max_upper=max(p[1] for p in values)) for j, values in enumerate(columns)]
            for name, columns in stages.items()}
        normalization = {name: dict(min=min(r[4] / 18000 - r[3] for r in folded[name]),
            max=max(r[4] / 18000 - r[3] for r in folded[name]))
            for name in ("old_table", "same_capture")}
        record["result"] = dict(policies=ORDER, root_counts_by_state=COUNTS,
            root_denominator=ROOT_DEN, train_ids=ids, constraint_ids=cids, C_row_indices=indices,
            feature_state_counts_P=(states.count(0), states.count(1)), metric_order=FIVE,
            original_and_capture_normalized_column="saved F64 division word, kept independently",
            Q52_normalized_column="exact Q52 raw linear MAC divided by 18000",
            P1078_moments=primary, C512_Q52_vertices=folded["qplus"],
            gates={name: gate(folded[name], cids) for name in KINDS},
            maximum_same_mu_saved_exp_ratios={name: max(v) for name, v in ratios.items()},
            pstar_saved_exp_ratio_upper=max(pstar_ratio),
            CE_gain_lower_for_saved_exp_if_ratio_below_one=(1 - max(ratios["qplus"])) / 5,
            normalization_rounding_residual=normalization, decomposition=summaries,
            paired_Q52_law_error_upper_vertices=errors,
            expected_mixture_internal_plus_root_tickets_mean=bounded(sum(tickets) / 1078),
            original_Q32_summary_reproduced=True, evidence_scope="saved tables and fixed word laws",
            physical_accepted=False, certified_exp_CE=None,
            remaining=("actual selected-path output agreement", "certified exponential/payoff errors",
                "all input/gate/root/internal sampler/loading/encoder/route/decoder costs",
                "same-capture source/runtime/parameter/input authentication"),
            error_bound_interface="saved_law_catalog.conditional_acceptance; independent hypotheses only")
        need(record["policy_rows_checked"] == 3234 and record["mixture_rows_completed"] == 1078
             and record["vertex_vectors_completed"] == 45 and record["ratio_rows_completed"] == 2560
             and record["decomposition_rows"] == 512 and record["hash_bytes_completed"] == 926308,
             "complete_conditional_fold")
        record["phase"] = "complete"; record["complete"] = True
        return record
    except BaseException as error:
        if record["first_error"] is None:
            record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise


def attach_conditional(ids, cids, rows, parent_record, *, old_tables, feature_raw, q32_raw,
                       p_x, c_x, checkpoint):
    """Bind this exact callback in a future owner; preserve its partial record before work."""
    need("conditional_catalog" not in parent_record, "conditional_fold_once")
    slot = new_record()
    parent_record["conditional_catalog"] = slot
    return fold_saved_rows(ids, cids, rows, old_tables, feature_raw, q32_raw,
                           p_x, c_x, slot, checkpoint)
