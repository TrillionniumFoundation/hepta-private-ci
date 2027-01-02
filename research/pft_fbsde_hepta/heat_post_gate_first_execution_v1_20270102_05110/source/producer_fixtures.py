"""Hand-authored tiny artifacts. No physical Gaussian gate provenance is asserted."""
import hashlib
import json


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def identity(raw):
    return hashlib.sha256(raw).hexdigest()


def rational(numerator, denominator=1):
    return {"n": str(numerator), "d": str(denominator)}


def make_artifacts(backend="exact_common_denominator", prox=0, c=(1, 2),
                   inactive=False, gate_bits=4, work=2_000_000, core_bits=256):
    """Construct literals only; no producer, evaluator, or reader is called."""
    encoder = identity(b"synthetic fixed encoder identifier: two supplied coordinates")
    declared_source = identity(b"synthetic post-gate fixture; not authenticated source")
    factors = []
    for group in range(2):
        centers = [[rational(0)]]
        masses = [rational(1)]
        if inactive:
            centers.append([rational(1)])
            masses = [rational(1, 2), rational(1, 2)]
        factors.append({"centers": centers, "masses": masses})
    readout = [["4", "12"], ["8", "8"]]
    if inactive:
        readout = [["4", "12"], ["6", "10"], ["8", "8"], ["9", "7"]]
    model = {
        "schema": "hepta.binary-heat-circuit.model.v1",
        "family": "decomposable-gaussian-binary-alias-v1",
        "token_map": "binary-lsb-integer-mod-v1",
        "encoder_sha256": encoder, "state_dim": 2, "vocabulary_size": 3,
        "scopes": [[0], [1]], "ell": rational(1), "sigma": rational(1), "T": rational(1),
        "components": [{"mass": rational(1), "factors": factors}],
        "readout_bits": 4, "floor_numerators": ["1", "1"], "readout": readout,
    }
    basis = {name: value for name, value in model.items()
             if name not in ("readout_bits", "floor_numerators", "readout")}
    model_raw = canonical(model)
    data = {
        "schema": "hepta.binary-heat-circuit.dataset.v1",
        "partition_id": "synthetic-complete-v1", "encoder_sha256": encoder,
        "weight_bits": 0, "examples": [
            {"id": "alias-zero", "x": [rational(0), rational(0)], "token": 0, "weight_num": "3"},
            {"id": "single-one", "x": [rational(1), rational(0)], "token": 1, "weight_num": "1"},
            {"id": "weight-zero", "x": [rational(0), rational(1)], "token": 2, "weight_num": "0"},
        ],
    }
    data_raw = canonical(data)
    parameters = {}
    if backend == "downward_dyadic":
        parameters = {"mantissa_bits": 16, "sum_bits": 16, "exponent_bits": 16}
    task = {
        "schema": "hepta.binary-heat-circuit.update-task.v1", "kind": "FieldUpdate",
        "family": "decomposable-gaussian-binary-alias-v1",
        "operation_id": "synthetic-hand-fixture-v1",
        "model_sha256": identity(model_raw), "basis_sha256": identity(canonical(basis)),
        "dataset_sha256": identity(data_raw), "training_time": rational(0),
        "grids": {"gate_bits": gate_bits, "posterior_bits": 4, "readout_bits": 4,
                  "gap_bits": 6, "weight_bits": 0},
        "limits": {"input_bits": 64, "core_temporary_bits": core_bits,
                   "gate_temporary_bits": 512, "core_work_units": work,
                   "gate_work_units": 2_000_000, "audit_events": 100_000,
                   "document_bytes": 2 * 1024 * 1024},
        "backend": {"name": backend, "parameters": parameters,
                    "producer_source_sha256": declared_source,
                    "reader_source_sha256": declared_source},
        "retention": rational(*c), "prox_weight": rational(prox),
        "epsilon": rational(1, 8), "exponential_width": rational(1, 2),
    }
    qg = str(1 << gate_bits)
    local = [qg, qg] if not inactive else [qg, "0", qg, "0"]
    gate = {
        "schema": "hepta.heat-dyadic-gate-reference.v1",
        "binding": {"basis_sha256": task["basis_sha256"], "encoder_sha256": encoder,
                    "query_manifest_sha256": identity(data_raw),
                    "gate_source_sha256": declared_source, "gate_reader_sha256": declared_source,
                    "precision_plan_sha256": declared_source, "gate_bits": gate_bits,
                    "training_time": rational(0)},
        "example_ids": [row["id"] for row in data["examples"]],
        "mixture_numerators": [[qg], [qg], [qg]],
        "local_numerators": [list(local), list(local), list(local)],
        # A zero declaration is deliberately not evidence that Gaussian error is zero.
        "ideal_gate_tv_upper": [rational(0), rational(0), rational(0)],
    }
    return canonical(task), model_raw, data_raw, canonical(gate)


EXPECTED_COUNTS = ((12, 52), (28, 36))
EXPECTED_POSTERIORS = (((4, 12), (4, 12)), ((0, 16), (16, 0)), None)
EXPECTED_UPDATED_KAPPA_ZERO = ((3, 13), (7, 9))
EXPECTED_GAP_NUMERATOR_AT_BITS_SIX = 11

