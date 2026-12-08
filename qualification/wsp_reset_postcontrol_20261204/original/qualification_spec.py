"""Unexecuted fixed specification; this file contains no model or MP import."""
from fractions import Fraction
from reset_kernel_reference import Parameters, FIELDS

SCHEMA = "hcsn-moving-boundary-reset-qualification-v1"
PRECISIONS = ((80, 269), (160, 535))
FD_STEPS = (Fraction(1, 1000000), Fraction(3, 10000000))
KINK_STEPS = (Fraction(1, 100000), Fraction(3, 1000000), Fraction(1, 1000000))
COUNT_PROBES = (0, 1, 2, 8, 64)
Y_OVER_R = (Fraction(1, 4), Fraction(1, 2), Fraction(1), Fraction(3, 2), Fraction(2), Fraction(4))
QUADRATURE_ANCHORS = (0, 7, 8, 15, 16, 23)
KINK_ANCHORS = (5, 13, 21)
QUADRATURE_MAXDEGREE = 6
GATES = {"pointwise_precision_and_equivalence": "1e-40",
         "count_gradient_finite_difference": "2e-7",
         "bin_positive_vs_closed": "1e-12",
         "bin_precision": "1e-12", "partition_mass": "1e-11",
         "one_sided_density_jump": "1e-3", "bin_first_derivative_join": "1e-3",
         "stationary_normalization": "1e-12", "ordered_survival_precision": "1e-12"}
BUDGET = {"work_seconds": 120, "cooperative_seconds": 150, "external_hard_seconds": 180,
          "cpu_count": 1, "memory_bytes": 1024**3, "output_bytes": 16*1024**2,
          "random_draws": 0, "neural_model_forward": 0, "backward": 0, "training": 0}


def primary_matrix():
    rows = []
    for a in (Fraction(-1, 2), Fraction(0), Fraction(1, 2)):
        for sigma in (Fraction(1, 2), Fraction(1)):
            for x, r in ((Fraction(1, 4), Fraction(1, 2)), (Fraction(3, 4), Fraction(1, 4))):
                for t in (Fraction(1, 4), Fraction(1)):
                    index = len(rows)
                    rows.append({"row_id": index, "parameters": Parameters(a, sigma, x, r, t),
                                 "quadrature_anchor": index in QUADRATURE_ANCHORS,
                                 "kink_anchor": index in KINK_ANCHORS})
    assert len(rows) == 24
    return rows


def scheduled_parameters(row):
    nominal = row["parameters"]
    rows = [("nominal", nominal)]
    for name in FIELDS:
        for index, step in enumerate(FD_STEPS):
            for sign in (1, -1):
                rows.append((f"fd/{name}/{index}/{sign:+d}", nominal.shifted(name, sign*step)))
    if row["kink_anchor"]:
        for index, step in enumerate(KINK_STEPS):
            for sign in (1, -1):
                rows.append((f"kink/r/{index}/{sign:+d}", nominal.shifted("r", sign*step)))
    assert len(rows) == (27 if row["kink_anchor"] else 21)
    return rows


def bins(parameters):
    r = parameters.r
    endpoints = (Fraction(0), r/2, r, 3*r/2, 3*r, None)
    return tuple(zip(endpoints[:-1], endpoints[1:]))


def stationary_matrix():
    rows = []
    for a in (Fraction(-1), Fraction(-1, 2), Fraction(-1, 8)):
        for sigma in (Fraction(1, 2), Fraction(1)):
            for r in (Fraction(1, 4), Fraction(1, 2)):
                rows.append({"row_id": len(rows), "parameters": Parameters(a, sigma, Fraction(1, 2), r, Fraction(1)),
                             "powers": (Fraction(0), Fraction(1, 4), Fraction(1))})
    assert len(rows) == 12
    return rows


def ordering_matrix():
    return [{"row_id": i, "sigma": sigma, "x": Fraction(1, 2), "r": Fraction(1),
             "duration_per_piece": Fraction(1), "drift_orders": ((Fraction(1), Fraction(-1)),
                                                                   (Fraction(-1), Fraction(1)))}
            for i, sigma in enumerate((Fraction(1, 4), Fraction(1)))]


def logical_counts():
    return {"primary_rows": 24, "exact_cutoff_parameter_records": 522,
            "density_probe_points_per_precision": 720,
            "nominal_count_and_gradient_aggregations": 48,
            "count_gradient_fd_pairs_at_160_digits": 240,
            "count_gradient_perturbed_aggregations": 480,
            "bin_anchor_rows": 6, "bins_per_anchor": 5, "positive_bin_integrals": 60,
            "kink_anchor_rows": 3, "kink_steps": 3, "kink_comparison_rows": 27,
            "stationary_rows": 12, "stationary_normalization_integrals": 24,
            "stationary_power_classifications": 36,
            "ordering_rows": 2, "ordered_killed_survival_integrals": 8,
            "neural_forward": 0, "BP": 0, "training": 0,
            "scope": "logical observations and top-level integrations, not hidden quadrature node evaluations"}
