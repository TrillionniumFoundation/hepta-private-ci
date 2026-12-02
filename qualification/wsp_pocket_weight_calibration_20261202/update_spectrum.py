"""Reproduce the descriptive F64 SVD from the original effective-weight audit.

The exact rank is certified separately. SVD values are not interval bounds.
"""
import json
from pathlib import Path

import numpy as np

from audit_parameters import ba, difference, tensor

ROOT = Path(__file__).resolve().parent


def main():
    source = json.loads((ROOT / "INPUT.private.json").read_bytes())
    candidate, parent = source["adapters"]
    name = "model.scorer.1"
    after = ba(tensor(candidate["tensors"][name + ".A"]),
               tensor(candidate["tensors"][name + ".B"]), "exact_dyadic")
    before = ba(tensor(parent["tensors"][name + ".A"]),
                tensor(parent["tensors"][name + ".B"]), "exact_dyadic")
    matrix = np.asarray([[float(x) for x in row] for row in difference(after, before)], dtype=np.float64)
    singular = np.linalg.svd(matrix, compute_uv=False)
    energy = singular ** 2
    result = {"schema": "hepta.pocket4.price-update-spectrum.v1",
              "method": "NumPy float64 SVD of exact dyadic delta rounded to F64",
              "numpy_version": np.__version__, "singular_values": singular.tolist(),
              "best_rank1_discarded_energy_fraction": float(energy[1:].sum() / energy.sum()),
              "best_rank2_discarded_energy_fraction": float(energy[2:].sum() / energy.sum()),
              "exact_rank_already_certified": 4, "interval_singular_value_certificate": False,
              "new_model_forwards": 0, "optimizer_calls": 0}
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
