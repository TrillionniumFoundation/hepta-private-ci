"""Exact data kernel for one prospective cell-guarded half-target proposal.

STATIC SOURCE ONLY: no imports, compilation, model, solver, or numerical tests
were executed while preparing this file. The future caller authenticates complete
source receipts. Formal rows and actual F32 endpoint cells remain separate.
"""
from fractions import Fraction

ACTIONS, N, BASIS, CONTEXTS, NODES = 5, 11, 48, 8, 9
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
LAMBDAS = (("lambda_1", Fraction(1)), ("lambda_1_2", Fraction(1, 2)),
           ("lambda_1_4", Fraction(1, 4)))
ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
ANCHOR = "5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22"
CALIBRATION_GIT = "59c11984c56c5c7fce32db992f5faccd224748a3"
FOCUS_GIT = "0ca3c3992614c1085ffda22f84c739ce76ec43b5"
MAX_BITS = 32768


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bounded(value):
    require(isinstance(value, Fraction), "exact rational value")
    require(abs(value.numerator).bit_length() <= MAX_BITS
            and value.denominator.bit_length() <= MAX_BITS, "bounded exact value")
    return value


def pair(value):
    value = bounded(value)
    return [str(value.numerator), str(value.denominator)]


def rational(value):
    require(type(value) in (tuple, list) and len(value) == 2
            and all(type(v) is str and len(v) <= 4096 for v in value), "rational pair")
    numerator, denominator = int(value[0]), int(value[1])
    require(denominator > 0, "positive rational denominator")
    result = bounded(Fraction(numerator, denominator))
    require(pair(result) == list(value), "canonical rational pair")
    return result


def f64(word):
    require(type(word) is str and len(word) == 16, "one little-endian F64 word")
    raw = bytes.fromhex(word)
    require(raw.hex() == word and len(raw) == 8, "canonical F64 hex")
    bits = int.from_bytes(raw, "little")
    exponent = (bits >> 52) & 2047
    mantissa = bits & ((1 << 52) - 1)
    require(exponent != 2047, "finite F64 word")
    if exponent == 0:
        shift = -1074
    else:
        mantissa += 1 << 52
        shift = exponent - 1075
    if bits >> 63:
        mantissa = -mantissa
    result = (Fraction(mantissa << shift) if shift >= 0
              else Fraction(mantissa, 1 << -shift))
    return bounded(result)


def f64_row(words):
    require(type(words) is list and len(words) == BASIS, "48 F64 words")
    return tuple(f64(word) for word in words)


def policy_units(raw_hex):
    """Exact U_i=2**149*w_i for the same strictly positive F32 raw actor."""
    require(type(raw_hex) is str and len(raw_hex) == 40, "five F32 policy words")
    raw = bytes.fromhex(raw_hex)
    require(raw.hex() == raw_hex and len(raw) == 20, "canonical little-endian F32 hex")
    units = []
    for offset in range(0, 20, 4):
        bits = int.from_bytes(raw[offset:offset+4], "little")
        require(0 < bits <= 0x3f800000, "positive finite F32 raw probability at most one")
        exponent = (bits >> 23) & 255
        mantissa = bits & ((1 << 23) - 1)
        value = mantissa if exponent == 0 else ((1 << 23) + mantissa) << (exponent - 1)
        require(1 <= value <= (1 << 149), "positive exact raw integer")
        units.append(value)
    return tuple(units)


def cell_reference(raw_hex):
    units = policy_units(raw_hex)
    total = sum(units)
    floors = tuple(N * value // total for value in units)
    remainders = tuple(N * value - floors[i] * total for i, value in enumerate(units))
    leftover = N - sum(floors)
    require(0 <= leftover <= ACTIONS - 1, "Hamilton remainder count")
    order = tuple(sorted(range(ACTIONS), key=lambda i: (-remainders[i], i)))
    winners = order[:leftover]
    counts = tuple(1 + floors[i] + int(i in winners) for i in range(ACTIONS))
    require(sum(counts) == 16 and min(counts) >= 1, "original five base quotas")
    return dict(raw_f32_hex=raw_hex, units=list(units), total=total, floors=list(floors),
                leftover=leftover, order=list(order), winners=list(winners), counts=list(counts))


def guard_rows(reference):
    """Homogeneous integer rows g.U >= delta, delta=1 for a strict side."""
    floors, winners = reference["floors"], reference["winners"]
    require(len(floors) == ACTIONS and all(type(k) is int and k >= 0 for k in floors),
            "fixed nonnegative floors")
    require(len(winners) == N - sum(floors) and len(set(winners)) == len(winners)
            and all(type(i) is int and 0 <= i < ACTIONS for i in winners),
            "fixed winner cardinality")
    rows = []
    for i in range(ACTIONS):
        lower = [-floors[i]] * ACTIONS
        lower[i] += N
        upper = [floors[i] + 1] * ACTIONS
        upper[i] -= N
        rows.append(dict(name=f"floor_lower_{i}", coefficients=lower, minimum_integer=0))
        rows.append(dict(name=f"floor_upper_{i}", coefficients=upper, minimum_integer=1))
    for i in winners:
        for j in range(ACTIONS):
            if j in winners:
                continue
            coefficients = [-(floors[i] - floors[j])] * ACTIONS
            coefficients[i] += N
            coefficients[j] -= N
            rows.append(dict(name=f"winner_loser_{i}_{j}", coefficients=coefficients,
                             minimum_integer=int(i > j)))
    require(10 <= len(rows) <= 16, "all floor and winner-loser rows")
    return rows


def actual_cell_certificate(reference_raw_hex, candidate_raw_hex):
    reference = cell_reference(reference_raw_hex)
    candidate = cell_reference(candidate_raw_hex)
    records = []
    for row in guard_rows(reference):
        value = sum(a * u for a, u in zip(row["coefficients"], candidate["units"]))
        records.append(dict(name=row["name"], value_integer=str(value),
                            minimum_integer=row["minimum_integer"],
                            passed=value >= row["minimum_integer"]))
    passed = all(row["passed"] for row in records)
    require(not passed or (candidate["floors"] == reference["floors"]
                           and set(candidate["winners"]) == set(reference["winners"])
                           and candidate["counts"] == reference["counts"]),
            "exact guards imply the same complete Hamilton cell")
    return dict(reference=reference, candidate=candidate, rows=records,
                exact_cell_pass=passed, counts_equal=candidate["counts"] == reference["counts"],
                positive_raw_words=True, scientific_acceptance=False)


def quality_keys():
    return tuple((law, context, modality) for law in LAWS
                 for context in range(CONTEXTS) for modality in range(4))


def dot(coefficients, values):
    require(len(coefficients) == len(values), "same exact dot-product length")
    total = Fraction(0)
    for left, right in zip(coefficients, values):
        total = bounded(total + bounded(left * right))
    return total


def media_calibration(focus, corrections):
    """Three NEW native-G dot OLD nominal-D scalars; nine old exact M0 values."""
    require(focus["schema"] == "roundcontext-r2-context2-content-routing-and-cells.v1"
            and focus["normal"] is True and focus["context"] == 2
            and focus["retained_checkpoint"] == ANCHOR,
            "complete original context2 decomposition, same retained point")
    require(corrections["old_direction_sha256"] ==
            "e74b55fd14c67fcfabfd37e7f0342b5908407c5ca8128ce6f10ab881c4d0968f"
            and corrections["parameter_words"] == 827123
            and corrections["new_contraction_count"] == 3
            and corrections["accumulation"] == "202-original-parameter-blocks-F64",
            "separately budgeted three contractions; no new old-direction candidate")
    records = corrections["records"]
    require(len(records) == 3, "three new fixed-media legacy slopes")
    reserves, receipts = {}, []
    all_rows = focus["coordinates"]
    require(len(all_rows) == 36, "complete saved context2 coordinate menu")
    for mode, record in zip((1, 2, 3), records):
        require(record["context"] == 2 and record["modality"] == mode
                and record["native_ordinal"] == 11+2*mode
                and record["family"] == "legacy_fixed_cell",
                "fresh fixed-media VJP rows 13,15,17")
        slope = f64(record["contraction_f64_hex"])
        adverse = Fraction(0)
        samples = []
        for label, lam in LAMBDAS:
            matches = [row for row in all_rows if row["label"] == label
                       and row["law"] == "legacy_hamilton16" and row["context"] == 2
                       and row["modality"] == mode]
            require(len(matches) == 1, "unique original fixed-media calibration point")
            observed = rational(matches[0]["media_at_old_probability"])
            residual = bounded(observed-lam*slope)
            adverse = max(adverse, -residual)
            samples.append(dict(label=label, M0=pair(observed),
                                new_linear_prediction=pair(lam*slope),
                                observed_residual=pair(residual)))
        reserves[mode] = adverse
        receipts.append(dict(modality=mode, new_slope_f64_hex=record["contraction_f64_hex"],
                             samples=samples, heuristic_reserve=pair(adverse),
                             uniform_future_error_bound=False))
    return reserves, receipts


def build_model(identity, quality_rows, anchor_nodes, calibration, focus, corrections, check=None):
    """Compile rows of a new represented model; never call a model or an LP."""
    tick = check if check is not None else (lambda: None)
    tick()
    require(identity["original_theta0_sha256"] == ORIGIN
            and identity["anchor_checkpoint_sha256"] == ANCHOR
            and identity["calibration_git"] == CALIBRATION_GIT
            and identity["focus_git"] == FOCUS_GIT, "fixed complete input identities")
    require(identity["new_legacy_quality_proxy"] == "fixed-anchor-Hamilton-leaf-mass"
            and identity["new_raw_policy_tangent"] == "same-fresh-basis-full-feedback-chain",
            "new derivative semantics")
    require(calibration["schema"] == "roundcontext-r2-reservation-288-exact-result-v1"
            and calibration["normal"] is True and calibration["analyzed_anchor"] == ANCHOR
            and calibration["original_theta0"] == ORIGIN, "complete historical 288-row diagnosis")
    buffers = calibration["observed_common_buffers"]
    keys = quality_keys()
    require(len(quality_rows) == len(buffers) == len(keys) == 96, "all original scientific coordinates")
    media_reserves, media_records = media_calibration(focus, corrections)
    result_quality, initial_elasticity = [], Fraction(0)
    for index, (row, saved, key) in enumerate(zip(quality_rows, buffers, keys)):
        tick()
        require((row["law"], row["context"], row["modality"]) == key
                and (saved["law"], saved["context"], saved["modality"]) == key
                and saved["index"] == index, "one original quality order")
        signed_b = rational(row["signed_b"])
        require(signed_b == rational(saved["signed_b"]), "same exact current anchor and kappa")
        coefficients = f64_row(row["A_f64_words"])
        if key[2] == 0:
            require(signed_b == 0 and all(v == 0 for v in coefficients),
                    "protected exact text boundary and declared zero text row")
            reserve, origin = Fraction(0), "protected-text-exact-zero-row"
        elif key[0] != "legacy_hamilton16":
            reserve = rational(saved["observed_common_E"])
            origin = "old-continuous-family-pointwise-negative-residual"
        elif key[1] == 2:
            reserve, origin = media_reserves[key[2]], "new-fixed-media-slope-on-old-context2-direction"
        else:
            reserve, origin = Fraction(0), "unestimated-legacy-row-zero-heuristic-reserve"
        require(reserve >= 0 and saved["future_uniform_bound_claimed"] is False,
                "reserve has no asserted future coverage")
        rhs = bounded(signed_b+reserve)
        initial_elasticity = max(initial_elasticity, rhs)
        result_quality.append(dict(index=index, law=key[0], context=key[1], modality=key[2],
            signed_b=pair(signed_b), heuristic_reserve=pair(reserve), reserve_origin=origin,
            rhs=pair(rhs), full_coefficients=[pair(v) for v in coefficients],
            half_coefficients=[pair(v/2) for v in coefficients],
            future_uniform_error_bound=False))
    require(len(anchor_nodes) == CONTEXTS*NODES, "all 72 physical policy nodes")
    result_guards, references, aliases = [], [], {}
    for ordinal, node in enumerate(anchor_nodes):
        tick()
        require((node["context"], node["node"]) == divmod(ordinal, NODES)
                and node["legal"] == list(range(ACTIONS)), "fixed nodes and five legal actions")
        reference = cell_reference(node["raw_f32_hex"])
        tangent_words = node["raw_tangent_f64_words"]
        require(type(tangent_words) is list and len(tangent_words) == ACTIONS, "five raw tangent rows")
        tangent = tuple(f64_row(row) for row in tangent_words)
        actor_class = node["public_class"]
        require(type(actor_class) is str and 0 < len(actor_class) <= 256, "bound public-class label")
        alias_record = (node["raw_f32_hex"], tangent_words)
        if actor_class in aliases:
            require(aliases[actor_class] == alias_record, "canonical aliases share primal and tangent words")
        else:
            aliases[actor_class] = alias_record
        references.append(dict(context=node["context"], node=node["node"],
                               public_class=actor_class, reference=reference))
        raw = tuple(Fraction(u, 1 << 149) for u in reference["units"])
        for guard in guard_rows(reference):
            integers = tuple(Fraction(value) for value in guard["coefficients"])
            old_gap = dot(integers, raw)
            strict = guard["minimum_integer"] == 1
            require(old_gap > 0 if strict else old_gap >= 0, "valid original exact raw cell")
            threshold = old_gap/2 if strict else Fraction(0)
            coefficients = tuple(dot(integers, tuple(tangent[a][j] for a in range(ACTIONS)))
                                 for j in range(BASIS))
            result_guards.append(dict(context=node["context"], node=node["node"],
                public_class=actor_class, name=guard["name"], strict_actual_integer_side=strict,
                original_raw_gap=pair(old_gap), predicted_threshold=pair(threshold),
                rhs=pair(threshold-old_gap), coefficients=[pair(v) for v in coefficients],
                actual_F32_integer_threshold=guard["minimum_integer"],
                real_prediction_is_not_an_integer_endpoint_certificate=True))
    require(len(result_guards) <= 1152, "bounded physical guard matrix")
    return dict(schema="routing-cell-half-reserve-represented-model.v1",
        identity=dict(identity), quality_rows=result_quality, guards=result_guards,
        references=references, media_calibration=media_records,
        initial_elasticity=pair(initial_elasticity), target_lambda=["1", "2"],
        coefficient_dimensions=48, split_LP_dimensions=97,
        maximum_split_LP_rows=1347, actual_split_LP_rows=195+len(result_guards),
        reserve_is_heuristic=True, old_A_or_gradient_reused=False,
        original_scientific_filter_unchanged=True, execute_solver_here=False)


def verify_direction(model, coefficient_words, check=None):
    """Exact represented checks; proxy flags never rewrite the actual quality gates."""
    tick = check if check is not None else (lambda: None)
    tick()
    require(model["schema"] == "routing-cell-half-reserve-represented-model.v1", "model version")
    coefficients = f64_row(coefficient_words)
    l1 = sum((abs(v) for v in coefficients), Fraction(0))
    require(l1 <= 1, "represented L1 preserves nominal basis bounds")
    required_t, original_half_t = Fraction(0), Fraction(0)
    quality = []
    for row in model["quality_rows"]:
        tick()
        full = dot(tuple(rational(v) for v in row["full_coefficients"]), coefficients)
        signed_b, reserve = rational(row["signed_b"]), rational(row["heuristic_reserve"])
        half = full/2
        required_t = max(required_t, signed_b+reserve-half)
        original_half_t = max(original_half_t, signed_b-half)
        quality.append(dict(index=row["index"], full_increment=pair(full),
            target_predicted_margin=pair(half-signed_b),
            target_buffer_slack=pair(half-signed_b-reserve),
            three_predicted_margins={label:pair(lam*full-signed_b) for label,lam in LAMBDAS}))
    guarded = []
    for row in model["guards"]:
        tick()
        increment = dot(tuple(rational(v) for v in row["coefficients"]), coefficients)
        old_gap, threshold = rational(row["original_raw_gap"]), rational(row["predicted_threshold"])
        full_pass = old_gap+increment >= threshold
        menu = []
        for label, lam in LAMBDAS:
            gap = bounded(old_gap+lam*increment)
            sign_pass = gap > 0 if row["strict_actual_integer_side"] else gap >= 0
            require(not full_pass or sign_pass, "affine sign closure at the original three lambdas")
            menu.append(dict(label=label, raw_gap=pair(gap), predicted_sign_pass=sign_pass))
        guarded.append(dict(context=row["context"], node=row["node"], name=row["name"],
                            full_retained_gap_pass=full_pass, menu=menu))
    return dict(schema="routing-cell-half-reserve-direction-check.v1",
        coefficient_words=list(coefficient_words), exact_L1=pair(l1),
        required_buffered_elasticity=pair(required_t),
        required_unbuffered_half_elasticity=pair(original_half_t),
        buffered_t_at_most_zero_reference=required_t <= rational(model["initial_elasticity"]),
        buffered_zero_elasticity=required_t == 0,
        all_predicted_full_guards_pass=all(v["full_retained_gap_pass"] for v in guarded),
        quality_rows=quality, guards=guarded, actual_endpoint_certificate=False,
        future_uniform_remainder_certificate=False, thetaF_claimed=False)


def verify_actual_three_cells(model, endpoints, check=None):
    """All 3*72 actual cells; this is not the original 96-coordinate quality filter."""
    tick = check if check is not None else (lambda: None)
    require([item["label"] for item in endpoints] == [item[0] for item in LAMBDAS],
            "original three-candidate menu")
    reports = []
    for endpoint in endpoints:
        require(len(endpoint["nodes"]) == CONTEXTS*NODES, "complete actual physical nodes")
        cells = []
        for reference, node in zip(model["references"], endpoint["nodes"]):
            tick()
            require((node["context"], node["node"]) == (reference["context"], reference["node"])
                    and node["legal"] == list(range(ACTIONS)), "same actual path and legal menu")
            certificate = actual_cell_certificate(reference["reference"]["raw_f32_hex"],
                                                   node["raw_f32_hex"])
            cells.append(dict(context=node["context"], node=node["node"], certificate=certificate))
        reports.append(dict(label=endpoint["label"], cells=cells,
                            all_cells_pass=all(v["certificate"]["exact_cell_pass"] for v in cells)))
    return dict(schema="routing-cell-three-actual-certificates.v1", endpoints=reports,
        cells=216, original_quality_filter_not_evaluated_here=True,
        cell_failure_is_not_a_redefinition_of_scientific_infeasibility=True)
