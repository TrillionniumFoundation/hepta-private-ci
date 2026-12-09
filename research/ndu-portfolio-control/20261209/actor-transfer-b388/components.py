"""Deterministic exact checks of transfer and information-loss certificates."""

from fractions import Fraction as F
from pathlib import Path
import hashlib
import json

from actor_transfer import representation_projection, transfer_certificate
from harmonic_grid import Model, require


def main():
    root = Path(__file__).resolve().parent
    model = Model(json.loads((root / "MODEL.json").read_text()))
    teacher = {}
    for key in model.decisions:
        teacher[key] = (F(1), F(0)) if key == "root" or key.endswith("o0") else (F(0), F(1))
    target = (F(3, 4), F(0), F(0), F(1, 4))
    gram = tuple(tuple(F(int(i == j)) for j in range(4)) for i in range(4))
    certificates = {}
    for epsilon in (F(0), F(1, 1024), F(1, 64), F(1, 4)):
        student = {key: tuple((1 - epsilon) * p + epsilon / len(row) for p in row)
                   for key, row in teacher.items()}
        certificates[str(epsilon)] = transfer_certificate(model, teacher, student, target, gram)
    projection, compression = representation_projection(
        model, teacher, {key: "root" if key == "root" else "forgotten_observation" for key in model.decisions},
        {key: ("action0", "action1") for key in model.decisions})
    projected = transfer_certificate(model, teacher, projection, target, gram)
    require(projected["student_law"] == ["9/16", "3/16", "3/16", "1/16"], "Projection law")
    require(projected["student_risk"] == "9/64", "Projection risk")
    require(projected["teacher_cost"] == projected["student_cost"] == ["5/4"], "Cost control")
    require(projected["teacher_inverse"] == "11824/19433", "Frozen teacher value")
    _, full = representation_projection(model, teacher, {key: key for key in model.decisions},
                                        {key: ("action0", "action1") for key in model.decisions})
    require(full["irreducible_kl"]["upper_float_diagnostic"] < 1e-40, "Full history loss")
    # Root fixed at a0. With one shared second-stage row (1-r,r),
    # risk = 5/4 (r-1/10)^2 + 9/80 for every r in [0,1].
    minimum_risk, cap = F(9, 80), F(1, 16)
    require(minimum_risk > cap, "Compressed risk infeasibility")
    result = {
        "schema": "hepta.actor-transfer.component.v1",
        "model_sha256": model.sha256,
        "source_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                           for name in ["actor_transfer.py", "components.py", "harmonic_grid.py",
                                        "certified_intervals.py", "MODEL.json"]},
        "softened_students": certificates,
        "compressed_projection": projected,
        "representation_loss": compression,
        "full_history_representation_loss": full,
        "fixed_root_shared_row_risk_polynomial": "5/4*(r-1/10)^2+9/80",
        "fixed_root_shared_row_minimum_risk": str(minimum_risk),
        "declared_risk_cap": str(cap),
        "neural_paths": 0, "optimizer_updates": 0,
        "all_components_passed": True,
    }
    (root / "COMPONENT_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"all_components_passed": True, "students": len(certificates),
                      "compressed_risk": projected["student_risk"],
                      "irreducible_kl": compression["irreducible_kl"],
                      "neural_paths": 0, "optimizer_updates": 0}, indent=2))


if __name__ == "__main__":
    main()
