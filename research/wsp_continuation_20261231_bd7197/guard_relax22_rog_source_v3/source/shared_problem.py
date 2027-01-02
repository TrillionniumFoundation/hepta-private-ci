"""Build the one preregistered supervised QP from the original TRAIN archive.
No exposed-flow file is accepted. No solver, model, C.score, filter or RNG here.
"""
from .rational import Q, N, need, digest
from .original import bounded_io as B
from .original import input_adapter as I
from .original import primary12_algebra as D
from .original import independent_input_check as V
import struct

LAMBDA = Q(1, 256)
TRAIN_ROWS = 384

def construct(archive_raw, a, emit, save):
    need(not B.COUNTS and B.WORK_DEADLINE is None, "FRESH_ORIGINAL_ADAPTER_STATE")
    B.WORK_DEADLINE = min(a.deadline, a.arm_deadline if a.arm_deadline is not None else a.deadline)
    emit("SHARED_SETUP_INTENT", {"train_rows": TRAIN_ROWS, "protected_rows": 354,
                                 "exposed_rows_available": 0})
    a.mark("original_archive_adapter_attempted", cap=1)
    saved = I.archive_inputs(archive_raw)
    a.mark("original_archive_adapter_returned")
    a.mark("original_representation_adapter_attempted", cap=1)
    data = I.representation_inputs(saved, "hcsn")
    a.mark("original_representation_adapter_returned")
    a.mark("original_domain_construction_attempted", cap=1)
    domain = D.derive_primary12(data["current_raw"], data["parent_raw"],
                               data["rms"], data["protected_rows"])
    a.mark("original_domain_construction_returned")
    a.mark("independent_domain_construction_attempted", cap=1)
    construction = V.verify_construction(domain, data["current_raw"], data["parent_raw"],
                                        data["rms"], data["protected_rows"])
    a.mark("independent_domain_construction_returned")
    need(len(domain["rows"]) == 379, "UNCHANGED_COMPLETE_DOMAIN")
    current_rows, _ = D.T.rows_from_bytes(data["current_raw"])
    a.mark("objective_field_F32_words_decoded", 96)
    a0 = a.state(domain["a0"])
    X, bias, truth, ids = [], [], [], []
    old_scales, pair_masses, identities = [], [], []
    for i, row in enumerate(saved["train"]):
        a.due()
        need(row["split"] == "train" and type(row["row_id"]) is int, "ORIGINAL_TRAIN_ID")
        label = row["label"]
        need(type(label) is int and label in (-1, 1), "ORIGINAL_TRAIN_LABEL")
        y = Q(label)
        old = row["features"]["hcsn"]
        need(type(old) is list and len(old) == 24
             and all(type(v) in (int, float) for v in old), "OLD24_INPUT_SCHEMA")
        _, h = B.finite_words(struct.pack("<24d", *map(float, old)), 64,
                              "objective_old24_F64_values_decoded")
        need(all(abs(v) <= B.FEATURE_LIMIT for v in h), "OLD24_FEATURE_LIMIT")
        b = a.total(a.mul(h[j], a.sub(current_rows[1][j], current_rows[0][j]))
                    for j in range(24))
        x = tuple(a.sub(saved["q"][i][2*k], saved["q"][i][2*k+1]) for k in range(N))
        a.state(x); a.check(b)
        old_scales.append(a.total(a.mul(abs(h[j]),a.add(abs(current_rows[0][j]),abs(current_rows[1][j]))) for j in range(24)))
        pair_masses.append(tuple(a.add(saved["q"][i][2*k],saved["q"][i][2*k+1]) for k in range(N)))
        identities.append({k:row[k] for k in ("row_id","split","kind","scenario","scenario_index","seed","pair","mirror")})
        a.mark("readout_old24_scale_products",24)
        a.mark("readout_posterior_pair_mass_additions",12)
        X.append(x); bias.append(b); truth.append(y); ids.append(row["row_id"])
        a.mark("supervised_train_labels_used")
        a.mark("supervised_feature_rows_built")
    need(len(set(ids)) == TRAIN_ROWS, "ALL_UNIQUE_ORIGINAL_TRAIN_ROWS")
    X, bias, truth = tuple(X), tuple(bias), tuple(truth)
    d = tuple(a.add(a.mul(data["rms"][24+2*k], data["rms"][24+2*k]),
                    a.mul(data["rms"][25+2*k], data["rms"][25+2*k])) for k in range(N))
    need(all(v > 0 for v in d), "STRICT_REGULARIZER_DIAGONAL")
    Qmat = [[Q() for _ in range(N)] for _ in range(N)]
    for j in range(N):
        for k in range(j, N):
            total = a.total(a.mul(X[i][j], X[i][k]) for i in range(TRAIN_ROWS))
            a.mark("shared_gram_upper_data_products", TRAIN_ROWS)
            value = a.div(total, Q(TRAIN_ROWS))
            if j == k:
                value = a.add(value, a.mul(LAMBDA, d[j]))
            Qmat[j][k] = Qmat[k][j] = value
    linear = []
    for j in range(N):
        total = a.total(a.mul(X[i][j], a.sub(bias[i], truth[i])) for i in range(TRAIN_ROWS))
        a.mark("shared_linear_data_products", TRAIN_ROWS)
        linear.append(a.sub(a.div(total, Q(TRAIN_ROWS)),
                            a.mul(a.mul(LAMBDA, d[j]), a0[j])))
    constant = a.div(a.total(a.mul(a.sub(b, y), a.sub(b, y)) for b, y in zip(bias, truth)),
                     Q(2*TRAIN_ROWS))
    constant = a.add(constant, a.mul(LAMBDA/Q(2),
                       a.total(a.mul(dj, a.mul(v, v)) for dj, v in zip(d, a0))))
    Qmat, linear = tuple(map(tuple, Qmat)), a.state(tuple(linear))
    # Independent row-wise full 144-entry accumulation, charged to common setup.
    other = [[Q() for _ in range(N)] for _ in range(N)]
    other_f = [Q() for _ in range(N)]
    for i in range(TRAIN_ROWS):
        for j in range(N):
            other_f[j] = a.add(other_f[j], a.mul(X[i][j], a.sub(bias[i], truth[i])))
            a.mark("independent_objective_linear_data_products")
            for k in range(N):
                other[j][k] = a.add(other[j][k], a.mul(X[i][j], X[i][k]))
                a.mark("independent_objective_gram_data_products")
    for j in range(N):
        for k in range(N):
            observed = a.div(other[j][k], Q(TRAIN_ROWS))
            if j == k:
                observed = a.add(observed, a.mul(LAMBDA, d[j]))
            need(observed == Qmat[j][k], "INDEPENDENT_OBJECTIVE_GRAM_EQUAL")
        need(a.sub(a.div(other_f[j], Q(TRAIN_ROWS)),
                   a.mul(LAMBDA, a.mul(d[j], a0[j]))) == linear[j],
             "INDEPENDENT_OBJECTIVE_LINEAR_EQUAL")
    trace = a.total(Qmat[j][j] for j in range(N))
    need(trace > 0, "POSITIVE_TRACE")
    eta = a.div(Q(1), trace)
    protected = tuple(sorted(x["original_index"] for x in data["protected_rows"]))
    objective = {"schema": "hepta.same12.supervised-objective.v5",
                 "X": X, "bias": bias, "labels": truth, "row_ids": tuple(ids),
                 "d": d, "a0": a0, "lambda": LAMBDA, "Q": Qmat, "f": linear,
                 "constant": constant, "eta": eta, "protected_indices": protected,
                 "unprotected_indices": tuple(i for i in range(TRAIN_ROWS) if i not in set(protected)),
                 "target": "HALF_MEAN_SQUARED_LATENT_Z_RESIDUAL_PLUS_LAMBDA_PHYSICAL_POSTERIOR_CHANGE",
                 "regularizer": "lambda/2 * sum(d_h*(a_h-a0_h)^2)",
                 "physical_weighted_posterior_change_squared": "sum(d_h*(a_h-a0_h)^2)/2",
                 "training_labels_used": 384, "latent_evaluation_paths_used": 0,
                 "exposed64_present": False, "fresh_holdout_rows": 0}
    save("SHARED_DOMAIN.private.json", domain)
    save("SHARED_OBJECTIVE.private.json", objective)
    save("INDEPENDENT_CONSTRUCTION.private.json", construction)
    save("ORIGINAL_ADAPTER_COUNTS.private.json", {"counts": dict(B.COUNTS),
         "legacy_counter_scope": "mixed_label_fields_lexically_decoded_not_used describes adapter only",
         "subsequent_supervised_label_use": 384, "latent_path_use": 0})
    emit("SHARED_SETUP_RETURN", {"objective_sha256": digest(objective),
          "domain_sha256": digest(domain), "rows": 379, "train": 384, "protected": 354,
          "gram_upper_products": 29952, "independent_full_gram_products": 55296,
          "linear_products_each_build": 4608})
    save("READOUT_BOUND_FIELDS.private.json",{"old_scales":tuple(old_scales),"pair_masses":tuple(pair_masses),"train_identity":tuple(identities)})
    return {"domain": domain, "objective": objective, "data": data,
            "old_scales":tuple(old_scales),"pair_masses":tuple(pair_masses),"train_identity":tuple(identities),
            "Q": Qmat, "f": linear, "c": constant, "X": X, "b": bias, "y": truth,
            "d": d, "a0": a0, "lambda": LAMBDA, "eta": eta, "rows": domain["rows"]}

def objective_value(problem, point, a, emit, label):
    a.mark("exact_objective_calls_attempted", cap=8)
    a.state(point)
    emit("EXACT_OBJECTIVE_INTENT", {"label": label, "point_sha256": digest(point)})
    residuals = tuple(a.sub(a.add(b, a.dot(x, point)), y)
                      for x, b, y in zip(problem["X"], problem["b"], problem["y"]))
    fit = a.div(a.total(a.mul(v, v) for v in residuals), Q(2*TRAIN_ROWS))
    displacement = tuple(a.sub(x, y) for x, y in zip(point, problem["a0"]))
    physical = a.div(a.total(a.mul(d, a.mul(v, v)) for d, v in zip(problem["d"], displacement)), Q(2))
    regularizer = a.mul(problem["lambda"], physical)
    value = a.add(fit, regularizer)
    expanded = a.add(problem["c"], a.add(a.dot(problem["f"], point),
                        a.div(a.dot(point, tuple(a.dot(row, point) for row in problem["Q"])), Q(2))))
    need(value == expanded, "EXACT_ROW_AND_EXPANDED_OBJECTIVE_AGREE")
    result = {"label": label, "point": point, "half_mean_squared_residual": fit,
              "physical_weighted_posterior_change_squared": physical,
              "regularizer": regularizer, "objective_value": value,
              "rowwise_equals_expanded": True, "NDU_or_financial_reward": False}
    emit("EXACT_OBJECTIVE_RETURN", result)
    a.mark("exact_objective_calls_completed")
    a.mark("exact_objective_train_residuals_completed", TRAIN_ROWS)
    return result
