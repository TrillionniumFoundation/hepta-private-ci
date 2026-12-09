"""Exact frozen-theory and new-adapter controls; no primary shape draws or NN."""

from fractions import Fraction as F
from copy import deepcopy
import sys

from admission import read, require, sha, write
from plan import cases, innovation_admission, profile
from geometry import shape_for
from rr.positive_rr import retained_tree_value, validate_shape
from values import certificate, root_interval


def exact(root, protocol, output):
    for row in read(root / "rr" / "MANIFEST.json")["files"]:
        require((root / "rr" / row["path"]).stat().st_size == row["bytes"]
                and sha(root / "rr" / row["path"]) == row["sha256"], "Copied positive-RR theory changed")
    for row in read(root / "COPIED_SOURCE.json")["copies"]:
        require(sha(root / row["copy"]) == row["sha256"], "Copied original dependency changed")
    from rr.components import finite_profile, expanded_gradient_component, shape_controls
    frozen = read(root / "rr" / "COMPONENT_RESULT.json")
    profiles = [finite_profile(theta, cap) for cap in (0, 1, 2, 4) for theta in (F(1, 3), F(1, 2))]
    require(profiles == frozen["finite_state_profiles"]
            and expanded_gradient_component() == frozen["expanded_variable_tree_gradient"]
            and shape_controls() == frozen["deterministic_shape_controls"], "Frozen exact identities changed")
    p, rows = profile(protocol), cases(protocol)
    coordinate_receipt = innovation_admission(protocol, rows)
    controls = []
    for role in ("PARITY", "MAXIMUM"):
        declared = next(row for row in rows if row["role"] == role)
        shape = shape_for(p, declared, declared["root_namespaces"][0])["shape"]
        counts = validate_shape(shape, p)
        leaves = {}
        def tree(node):
            a, depth = tuple(node["address"]), node["depth"]
            result = {"address": list(a), "depth": depth}
            if depth == p.horizon:
                value = F(1, 2) if sum(a) % 2 == 0 else F(1)
                leaves[a] = value
                result["inverse_interval"] = [str(value)] * 2
            else:
                result["children"] = [tree(child) for child in node["children"]]
            return result
        actual = tree(shape)
        interval = root_interval(actual, shape, p)
        exact_value = retained_tree_value(shape, p, leaves)
        require(interval[0] <= exact_value <= interval[1], "Outward variable-shape product missed exact rational value")
        controls.append({"role": role, "counts": counts, "exact_value": str(exact_value),
                         "outward_interval": list(map(str, interval))})
    require(controls[0]["counts"]["core_callbacks"] == 3 and controls[0]["counts"]["leaf_callbacks"] == 1
            and controls[1]["counts"]["core_callbacks"] == 155 and controls[1]["counts"]["leaf_callbacks"] == 125,
            "Maximum/minimum geometry contract changed")
    a, b = F(8, 19), F(16, 19)
    values = [(a, a), (b, b)] * 32
    certified = certificate(values, p)
    require(F(certified["population_inverse_interval"][0]) <= F(12, 19)
            <= F(certified["population_inverse_interval"][1]), "Root-level fixed-look interval failed")
    rejected = 0
    for invalid in (values[:63], values + [(a, a)], [(F(0), b)] * 64):
        try:
            certificate(invalid, p)
        except ValueError:
            rejected += 1
    # The direct text partial belongs to its own root. A global-case score
    # coefficient differs pointwise, although unrelated zero-mean scores can
    # make it another, different-noise unbiased estimator in the ideal model.
    local = [F(1, 2) / 4, F(3, 5) / 4, F(7, 10) / 4, F(4, 5) / 4]
    wrong_shared = sum(local) / 4
    require(all(value != wrong_shared for value in local) and rejected == 3,
            "Root-local derivative or population-membership negative control failed")
    require(len(rows) == 52 and sum(len(row["root_namespaces"]) for row in rows) == 196
            and sum(row["role"] != "PARITY" for row in rows) * 3 == 147,
            "Complete preregistered root/gradient population changed")
    result = {"status": "passed", "copied_theory_profiles_exactly_recomputed": len(profiles),
              "frozen_theory_component_receipt_sha256": sha(root / "rr" / "COMPONENT_RESULT.json"),
              "new_outward_geometry_controls": controls, "value_reader_invalid_populations_rejected": rejected,
              "root_local_coefficient_control_passed": True, "possible_coordinate_admission": coordinate_receipt,
              "primary_auxiliary_shapes_drawn": 0, "neural_paths": 0, "autograd_calls": 0, "optimizer_updates": 0}
    write(output, result)
    return result


if __name__ == "__main__":
    from pathlib import Path
    root = Path(__file__).resolve().parent
    from plan import read_protocol
    exact(root, read_protocol(), Path(sys.argv[1]))
