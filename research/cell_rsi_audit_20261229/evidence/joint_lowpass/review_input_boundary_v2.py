"""Independent rerun of the three input defects found in the initial candidate."""
from pathlib import Path
import hashlib
import json
import warnings

import numpy as np

from tools.hcsn.hx_feedback_admission_20261229_r2.joint_lowpass_admission import joint_lowpass_admission


def main():
    target = Path(__file__).resolve().parent
    root = target.parents[3]
    manifest_path = target / "colab_payload_manifest.v2.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    assert hashlib.sha256(manifest_bytes).hexdigest() == "81c16dadb70717cc8034f3ab20203e03eca7eeedf982a2a2f53b8c46ad15709f"
    def identities():
        return {entry["path"]: hashlib.sha256((root / entry["path"]).read_bytes()).hexdigest()
                for entry in manifest["files"]}
    before = identities()
    assert before == {entry["path"]: entry["sha256"] for entry in manifest["files"]}
    observations = []
    for label, value in [("numpy_int64_rounding", np.int64(2**53 + 1)),
                         ("numpy_complex64_imaginary_loss", np.complex64(1 + 2j)),
                         ("numpy_bool_admission", np.bool_(True))]:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                joint_lowpass_admission([[0.]], [value], [[1.]])
            except ValueError as error:
                observations.append({"case": label, "rejected": True,
                                     "error": str(error), "warnings": len(caught)})
            else:
                raise AssertionError(f"Initial defect remains: {label}")
        assert not caught
    after = identities()
    assert before == after
    result = {"schema": "hepta.hcsn.joint-lowpass-root-boundary-review.v2",
              "checks": 3, "passed": True, "observations": observations,
              "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
              "source_before": before, "source_after": after,
              "source_unchanged": before == after,
              "scope": "Three targeted reproductions; not a second full 15-test run or a cloud execution."}
    (target / "input_boundary_review_v2.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"checks": 3, "passed": True, "source_unchanged": before == after}))


if __name__ == "__main__":
    main()
