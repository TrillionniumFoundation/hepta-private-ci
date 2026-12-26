"""Export frozen fitted Call/Put coefficients and exact binary64 drift input bytes."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import time
import numpy as np
from codec import encode

HERE = Path(__file__).resolve().parent
HCSN = HERE.parent
sys.path.insert(0, str(HCSN/"coupled_force_20261225"))
from fit import generate, model, digest


def run():
    output = HERE/"EXPORTED_VECTORS.json"
    if output.exists():
        raise FileExistsError("refusing to replace the frozen exported vector menu")
    started = time.perf_counter()
    panel_path = HCSN/"fisher_update_20261225"/"RESULTS_CPU2.json"
    panel = json.loads(panel_path.read_text())
    if not panel["complete"] or len(panel["runs"]) != 32:
        raise ValueError("complete original 32-fit panel required")
    for name, expected in panel["source_sha256"].items():
        if hashlib.sha256((HCSN/name).read_bytes()).hexdigest() != expected:
            raise ValueError("original fitted source changed: "+name)
    spec = importlib.util.spec_from_file_location("independent_rn64_reference", HERE/"upstream"/"reference.py")
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    cases, vectors = [], []
    sentinel = bytes.fromhex("dcadbeef01234567")
    cache = {}
    for fit_index, fit in enumerate(panel["runs"]):
        key = fit["seed"], fit["n"]
        if key not in cache:
            data = generate(*key)
            if digest(data) != fit["data_sha256"]["train"]:
                raise ValueError("reconstructed training data differ from the fitted panel")
            cache[key] = model(data)
        current = cache[key]
        coefficients = np.asarray(fit["parameters"])
        actual = current.drift(coefficients)
        locations = [(0, 0, 0), (1, 1, 3), (2, 2, 7)] if fit["method"] == "explicit_fisher" else [(0, 0, 0)]
        for observation, window, node in locations:
            fields = current.F[observation, window, node].tolist()
            raw, ordered = encode(fields, coefficients.tolist())
            case_id = f"fit{fit_index:02d}-n{observation}-t{window}-x{node}"
            case = {"id": case_id, "function": "f64_dot53_rne",
                    "arguments": [{"bytes_hex": raw.hex()}, {"bytes_hex": sentinel.hex()}]}
            word = reference.expected(case)
            if reference.result_status(word) != 0 or struct.pack("<d", ordered) != word.to_bytes(8, "little"):
                raise ArithmeticError("host ordered arithmetic and independent rational oracle differ")
            case["expected"] = reference.observation(case, word)
            cases.append(case)
            vectors.append({"id": case_id, "fit_index": fit_index, "method": fit["method"],
                "seed": fit["seed"], "train_count": fit["n"], "initialization": fit["initialization"],
                "data_sha256": fit["data_sha256"]["train"], "location": [observation, window, node],
                "fields": fields, "coefficients": coefficients.tolist(), "ordered_drift": ordered,
                "independent_output_hex": word.to_bytes(8, "little").hex(),
                "numpy_drift": float(actual[observation, window, node]),
                "numpy_absolute_difference": abs(float(actual[observation, window, node])-ordered)})
    if len(vectors) != 64:
        raise AssertionError("fixed 64 fitted-vector cases required")
    base = bytearray(bytes.fromhex(cases[0]["arguments"][0]["bytes_hex"]))
    rejects = [("short-input", bytes(base[:-1]), sentinel), ("short-output", bytes(base), sentinel[:-1])]
    for name, byte_offset, word in [("nan-first-field", 0, 0x7ff8000000000001),
                                   ("infinite-coefficient", 424+16, 0x7ff0000000000000),
                                   ("nan-padding-field", 52*8, 0x7ff8000000000001)]:
        raw = base.copy()
        raw[byte_offset:byte_offset+8] = word.to_bytes(8, "little")
        rejects.append((name, bytes(raw), sentinel))
    overflow = base.copy()
    overflow[:8] = struct.pack("<d", 1e308)
    overflow[424:432] = struct.pack("<d", 1e308)
    rejects.append(("finite-overflow", bytes(overflow), sentinel))
    for name, raw, initial in rejects:
        case = {"id": name, "function": "f64_dot53_rne",
                "arguments": [{"bytes_hex": raw.hex()}, {"bytes_hex": initial.hex()}]}
        word = reference.expected(case)
        if reference.result_status(word) == 0:
            raise AssertionError("declared refusal unexpectedly succeeded")
        case["expected"] = reference.observation(case, word)
        cases.append(case)
    sources = [panel_path, HERE/"codec.py", HERE/"export_vectors.py", HERE/"upstream"/"reference.py",
               HCSN/"coupled_force_20261225"/"CURVES.json"]
    report = {"schema": "hcsn.hia_coupled_drift.exported_vectors.v1", "synthetic_training_panel": True,
              "valid_cases": len(vectors), "refusal_cases": len(rejects), "vectors": vectors, "cases": cases,
              "source_sha256": {str(p.relative_to(HCSN)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
              "parameter_source": "actual completed 32-fit panel; no new fits",
              "max_numpy_order_difference": max(row["numpy_absolute_difference"] for row in vectors),
              "export_seconds": time.perf_counter()-started}
    output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: report[k] for k in ("valid_cases", "refusal_cases", "max_numpy_order_difference", "export_seconds")}, indent=2))


if __name__ == "__main__":
    run()
