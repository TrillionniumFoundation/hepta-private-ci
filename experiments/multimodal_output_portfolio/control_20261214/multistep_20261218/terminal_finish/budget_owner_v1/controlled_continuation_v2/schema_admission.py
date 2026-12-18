"""Validate frozen RESULT and NPZ data before loading Torch."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np


def verify_prefix_data(prefix, equal_sources, protocol):
    if any(name == "torch" or name.startswith("torch.") for name in sys.modules):
        raise RuntimeError("Legacy schema admission must precede Torch/model loading")
    raw = (Path(equal_sources) / "PROTOCOL.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != protocol["equal_protocol_sha256"]:
        raise ValueError("The final frozen equal-NFE protocol is required")
    legacy = json.loads(raw)
    root = Path(prefix).resolve()
    def checked(name):
        path = (root / name).resolve()
        if not path.is_relative_to(root) or name not in legacy["prefix_files"]:
            raise ValueError("Reference outside the frozen prefix manifest")
        value = path.read_bytes()
        if hashlib.sha256(value).hexdigest() != legacy["prefix_files"][name]:
            raise ValueError("Legacy reference bytes changed: " + name)
        return value
    result_bytes = checked("results/RESULT.json")
    result = json.loads(result_bytes)
    keys = [f"seed{s}_{posterior}_{context}_steps25"
            for s in legacy["cohorts"]["seeds"]
            for posterior in legacy["cohorts"]["posteriors"]
            for context in legacy["cohorts"]["contexts"]]
    if not result["complete"] or result["failures"] or [case["key"] for case in result["cases"]] != keys or len(keys) != 12:
        raise ValueError("The exact twelve successful original cohorts are required")
    records = []
    for case in result["cases"]:
        rows = [row for row in case["checkpoints"] if row["step"] in (1, 7)]
        if [row["step"] for row in rows] != [1, 7]:
            raise ValueError("One ordered k1/k7 pair per original cohort is required")
        for row in rows:
            if set(row) != {"file", "bytes", "sha256", "step", "state_sha256", "u"}:
                raise ValueError("RESULT checkpoint summaries use the registered flat schema")
            payload = checked("results/" + row["file"])
            if type(row["bytes"]) is not int or len(payload) != row["bytes"] or hashlib.sha256(payload).hexdigest() != row["sha256"]:
                raise ValueError("Checkpoint manifest identity differs")
            with np.load(BytesIO(payload), allow_pickle=False) as arrays:
                if set(arrays.files) != {"state", "metadata"}:
                    raise ValueError("The original two-member NPZ is required")
                state, packed = arrays["state"].copy(), arrays["metadata"]
                if packed.shape != () or packed.dtype.kind != "U":
                    raise ValueError("NPZ metadata must be a Unicode scalar")
                metadata = json.loads(packed.item())
            k = row["step"]
            digest = hashlib.sha256(np.ascontiguousarray(state).tobytes()).hexdigest()
            if (type(k) is not int or type(row["u"]) is not float
                    or state.dtype != np.float32 or state.shape != (8, 1, 768)
                    or not np.isfinite(state).all()
                    or digest != row["state_sha256"] or digest != metadata["state_sha256"]
                    or metadata["schema"] != "muni-fixed-grid-prefix-v1"
                    or metadata["step"] != k or metadata["u"] != row["u"]
                    or metadata["total_nfe_budget"] != 50 or metadata["spent_nfe"] != 2 * k
                    or metadata["remaining_nfe"] != 50 - 2 * k or metadata["terminal"] is not False
                    or metadata["binding"]["context_sha256"] != case["context_sha256"]
                    or metadata["binding"]["initial_noise_sha256"] != case["initial_noise_sha256"]):
                raise ValueError("Legacy flat summary, NPZ geometry or metadata disagree")
            records.append({"cohort_key": case["key"], "file": row["file"], "file_sha256": row["sha256"],
                            "step": k, "u": row["u"], "state_sha256": digest, "shape": list(state.shape),
                            "dtype": str(state.dtype), "metadata_source": "verified NPZ member"})
    if len(records) != 24:
        raise ValueError("Incomplete old data contract admission")
    return {"schema": "muni-legacy-prefix-data-admission-v1", "complete": True,
            "model_loaded": False, "model_calls": 0, "torch_imported": False,
            "numpy": np.__version__, "old_cohorts": 12, "old_k1_k7_checkpoints": 24,
            "result_sha256": hashlib.sha256(result_bytes).hexdigest(),
            "summary_state_sha256_is_flat": True, "records": records}
