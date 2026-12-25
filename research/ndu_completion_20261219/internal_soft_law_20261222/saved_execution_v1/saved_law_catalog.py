"""Complete fixed-context Q52 law fold. This does not certify a physical backend."""
from fractions import Fraction
from saved_internal_law import bounded, need, METRICS

ORDER = ("initial_baseline", "mean600", "full_root600")
ROOT_COUNTS = (3712917320, 582049976)
ROOT_DEN = 1 << 32
EPS = Fraction(1, 512)


def identity(values, count, name):
    need(type(values) in (list, tuple) and len(values) == count
         and all(type(v) is int and 0 <= v < (1 << 63) for v in values)
         and len(set(values)) == count, "fixed_unique_ids:" + name)
    return tuple(values)


def ratio(value):
    need(type(value) is Fraction and value > 0, "positive_saved_exp_moment")
    return bounded(value)


def fraction_json(value):
    value = bounded(value)
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def vertices(values):
    need(len(values) == 512 and all(type(v) is Fraction for v in values), "all_C512_values")
    shared = bounded(Fraction(511, 512 * 512) * sum(values))
    return [bounded(shared + value / 512) for value in values]


def finite_catalog(train_ids, constraint_ids, rows):
    """Rows come from saved_row, in fixed P order, with externally authenticated source pins."""
    ids = identity(train_ids, 1078, "P1078")
    cids = identity(constraint_ids, 512, "C512")
    lookup = {value: i for i, value in enumerate(ids)}
    need(all(i in lookup for i in cids), "C_is_true_P_subset")
    indices = tuple(lookup[i] for i in cids)
    need(type(rows) is dict and tuple(rows) == ORDER, "fixed_three_complete_policies")
    for name in ORDER:
        need(type(rows[name]) in (list, tuple) and len(rows[name]) == 1078,
             "complete_P1078_rows:" + name)
        for row in rows[name]:
            need(type(row) is dict and row.get("schema") == "hepta.saved-internal-law.row.v1"
                 and len(row["qplus"]) == 4 and len(row["ranges"]) == 4
                 and all(type(v) is Fraction for v in row["qplus"]), "validated_law_rows")
            ratio(row["qplus"][0])
    wm, wf = (Fraction(v, ROOT_DEN) for v in ROOT_COUNTS)
    baseline = [row["qplus"] for row in rows[ORDER[0]]]
    mixed = [tuple(bounded(wm * rows[ORDER[1]][i]["qplus"][j]
                           + wf * rows[ORDER[2]][i]["qplus"][j]) for j in range(4))
             for i in range(1078)]
    deltas = [tuple(bounded(mixed[i][j] - baseline[i][j]) for j in range(4)) for i in indices]
    columns = [[row[j] for row in deltas] for j in range(4)]
    table_delta = [tuple(bounded(wm * rows[ORDER[1]][i]["same_capture_table"][j]
                                + wf * rows[ORDER[2]][i]["same_capture_table"][j]
                                - rows[ORDER[0]][i]["same_capture_table"][j]) for j in range(4))
                   for i in indices]
    replacement = [vertices([bounded(deltas[i][j] - table_delta[i][j]) for i in range(512)])
                   for j in range(4)]
    folded = [vertices(column) for column in columns]
    all_vertices = [[folded[j][i] for j in range(4)] for i in range(512)]
    worst = [max(range(512), key=lambda i: all_vertices[i][j]) for j in range(4)]
    base_m = [baseline[i][0] for i in indices]
    new_m = [mixed[i][0] for i in indices]
    new_vertices, base_vertices = vertices(new_m), vertices(base_m)
    ratios = [bounded(a / ratio(b)) for a, b in zip(new_vertices, base_vertices)]
    law_error_envelopes = []
    for j in range(4):
        errors = []
        for i in indices:
            rb, rm, rf = (rows[name][i] for name in ORDER)
            def oscillation(row):
                low, high = row["ranges"][j]
                return bounded(high - low)
            errors.append(bounded(rb["universal_tv_bound"] * oscillation(rb)
                + wm * rm["universal_tv_bound"] * oscillation(rm)
                + wf * rf["universal_tv_bound"] * oscillation(rf)))
        law_error_envelopes.append(max(vertices(errors)))
    # Direct exact q+ folding uses frozen F64 leaf exp words, not certified mathematical exp.
    return dict(schema="hepta.saved-internal-law.catalog.v1", policies=ORDER,
        root_counts=ROOT_COUNTS, root_denominator=ROOT_DEN, train_ids=ids,
        constraint_ids=cids, C_row_indices=indices,
        P1078_baseline_moment=bounded(sum(row[0] for row in baseline) / 1078),
        P1078_mixture_moment=bounded(sum(row[0] for row in mixed) / 1078),
        metrics=METRICS, C512_vertices=all_vertices,
        C512_qplus_minus_same_capture_table_vertices=tuple(tuple(v) for v in replacement),
        worst=[dict(metric=METRICS[j], index=worst[j], id=cids[worst[j]],
                    delta=all_vertices[worst[j]][j]) for j in range(4)],
        normalized_MAC_vertices=[bounded(row[3] / 18000) for row in all_vertices],
        all_saved_word_rows_nonpositive=all(v <= 0 for row in all_vertices for v in row),
        maximum_saved_exp_moment_ratio=max(ratios),
        paired_law_error_envelopes=tuple(law_error_envelopes),
        registered_work=dict(policy_row_checks=3234, mixture_metric_values=4312,
            vertex_vectors=14, vertex_values=7168, saved_exp_ratios=512),
        physical_accepted=False, certified_CE_interval=None,
        remaining=("same endpoint decoded outputs on actual selected execution",
                   "certified exp or rigorous saved-exp error",
                   "all root/internal sampler, load, route, encoder and decoder costs",
                   "runtime/parameter/input and complete-law producer authentication"))


def conditional_acceptance(saved_delta, error_upper, candidate_moment_upper, baseline_moment_lower):
    """A sufficient inequality only. Bounds need independent evidence; this grants nothing."""
    need(type(saved_delta) in (list, tuple) and len(saved_delta) == 512
         and type(error_upper) in (list, tuple) and len(error_upper) == 512,
         "complete_same_mu_rows")
    for delta, bound in zip(saved_delta, error_upper):
        need(len(delta) == len(bound) == 5 and all(type(v) is Fraction for v in (*delta, *bound))
             and all(v >= 0 for v in bound), "five_metric_exact_bounds")
    need(len(candidate_moment_upper) == len(baseline_moment_lower) == 512
         and all(type(v) is Fraction for v in (*candidate_moment_upper, *baseline_moment_lower))
         and all(v > 0 for v in (*candidate_moment_upper, *baseline_moment_lower)), "moment_enclosures")
    upper = [[bounded(a + b) for a, b in zip(delta, bound)]
             for delta, bound in zip(saved_delta, error_upper)]
    maximum_ratio = max(bounded(a / b) for a, b in zip(candidate_moment_upper, baseline_moment_lower))
    return dict(conditional_hard_rows=all(v <= 0 for row in upper for v in row),
        conditional_strict_root=maximum_ratio < 1, maximum_certified_moment_ratio=maximum_ratio,
        physical_accepted=False, evidence_status="bounds are hypotheses, not authenticated here",
        CE_gain_lower_if_hypotheses_hold=(1 - maximum_ratio) / 5)
