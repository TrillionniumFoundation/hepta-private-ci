"""Predeclared hand-written rational cases. Constructed only by the frozen run."""
import hashlib
import json

TEST_ORDER = (
    "test_01_weighted_exact_counts_and_zero_row",
    "test_02_alias_and_gap",
    "test_03_downward_output_error_without_recipe_trust",
    "test_04_bytes_identity_and_negative_claims",
    "test_05_actual_saved_field_gain_and_retention",
    "test_06_log_intervals_and_independent_budget_refusal",
    "test_07_zero_gates_ties_and_zero_total_weight_refusal",
)


def raw(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def rat(n, d=1):
    return {"n": str(n), "d": str(d)}


def fixture(kind="weighted", backend="exact_common_denominator"):
    if kind not in ("weighted", "alias", "zero_gate"):
        raise ValueError("fixed fixture name")
    alias = kind == "alias"
    groups, vocab = (2, 3) if alias else (1, 2)
    factors = ([{"centers": [[rat(0)]], "masses": [rat(1)]} for unused in range(2)]
               if alias else [{"centers": [[rat(0)], [rat(1)]], "masses": [rat(1, 2)] * 2}])
    model = {
        "schema": "hepta.binary-heat-circuit.model.v1",
        "family": "decomposable-gaussian-binary-alias-v1",
        "token_map": "binary-lsb-integer-mod-v1", "encoder_sha256": "1" * 64,
        "state_dim": groups, "vocabulary_size": vocab, "scopes": [[g] for g in range(groups)],
        "ell": rat(1), "sigma": rat(1), "T": rat(1),
        "components": [{"mass": rat(1), "factors": factors}],
        "readout_bits": 2, "floor_numerators": ["1"] * groups,
        "readout": [["3", "1"], ["2", "2"]] if alias else [["3", "1"], ["1", "3"]],
    }
    examples = ([{"id": "alias0", "x": [rat(0), rat(0)], "token": 0, "weight_num": "1"}]
                if alias else [
                    {"id": "row0", "x": [rat(0)], "token": 0, "weight_num": "1"},
                    {"id": "row1", "x": [rat(1)], "token": 1, "weight_num": "3"},
                    {"id": "zero2", "x": [rat(2)], "token": 1, "weight_num": "0"},
                ])
    pw = 0 if alias else 2
    data = {"schema": "hepta.binary-heat-circuit.dataset.v1", "partition_id": "hand-" + kind,
            "encoder_sha256": model["encoder_sha256"], "weight_bits": pw, "examples": examples}
    model_bytes, data_bytes = raw(model), raw(data)
    basis = {k: v for k, v in model.items() if k not in
             ("readout_bits", "floor_numerators", "readout")}
    basis_sha = digest(raw(basis))
    parameters = ({} if backend == "exact_common_denominator" else
                  {"mantissa_bits": 16, "sum_bits": 16, "exponent_bits": 16})
    task = {
        "schema": "hepta.binary-heat-circuit.update-task.v1", "kind": "FieldUpdate",
        "family": model["family"], "operation_id": "hand-" + kind + "-" + backend,
        "model_sha256": digest(model_bytes), "basis_sha256": basis_sha,
        "dataset_sha256": digest(data_bytes), "training_time": rat(0),
        "grids": {"gate_bits": 2, "posterior_bits": 3, "readout_bits": 2,
                  "gap_bits": 8, "weight_bits": pw},
        "limits": {"input_bits": 256, "core_temporary_bits": 8192,
                   "gate_temporary_bits": 8192, "core_work_units": 2000000,
                   "gate_work_units": 2000000, "audit_events": 100000,
                   "document_bytes": 2097152},
        "backend": {"name": backend, "parameters": parameters,
                    "producer_source_sha256": "a" * 64, "reader_source_sha256": "b" * 64},
        "retention": rat(1, 2), "prox_weight": rat(0), "epsilon": rat(1, 100),
        "exponential_width": rat(1, 100),
    }
    task_bytes = raw(task)
    local = [["4", "4"]] if alias else [["3", "1"], ["1", "3"], ["2", "2"]]
    if kind == "zero_gate":
        local[0] = ["4", "0"]
    gate = {
        "schema": "hepta.heat-dyadic-gate-reference.v1",
        "binding": {
            "basis_sha256": basis_sha, "encoder_sha256": model["encoder_sha256"],
            "query_manifest_sha256": digest(data_bytes), "gate_source_sha256": "c" * 64,
            "gate_reader_sha256": "d" * 64, "precision_plan_sha256": "e" * 64,
            "gate_bits": 2, "training_time": rat(0),
        },
        "example_ids": [x["id"] for x in examples],
        "mixture_numerators": [["4"] for unused in examples],
        "local_numerators": local,
        "ideal_gate_tv_upper": [rat(0) for unused in examples],
    }
    gate_bytes = raw(gate)
    saved = [[["6", "2"], ["6", "2"]]] if alias else [
        [["7", "0", "1", "0"]], [["0", "1", "0", "7"]], None]
    counts = [["6", "2"], ["6", "2"]] if alias else [["7", "3"], ["1", "21"]]
    if kind == "zero_gate":
        saved[0] = [["8", "0", "0", "0"]]
        counts = [["8", "3"], ["0", "21"]]
    record = {
        "schema": "hepta.heat-post-gate-counts.v1", "backend": backend,
        "task_sha256": digest(task_bytes), "parent_sha256": digest(model_bytes),
        "basis_sha256": basis_sha, "dataset_sha256": digest(data_bytes),
        "gate_table_sha256": digest(gate_bytes), "covered_example_ids": gate["example_ids"],
        "posterior_bits": 3, "weight_bits": pw, "total_weight_numerator": "1" if alias else "4",
        "count_numerators": counts, "saved_posteriors": saved,
        "accounting": {"fixture_is_handwritten": True, "producer_executed": False},
        "scope": "conditional_on_supplied_dyadic_gate_rows",
        "ideal_gaussian_source_verified": False, "numeric_precision_plan_verified": False,
        "native_execution": False,
    }
    return {"task_bytes": task_bytes, "parent_bytes": model_bytes,
            "dataset_bytes": data_bytes, "gate_bytes": gate_bytes, "count_bytes": raw(record)}


def candidate_fixture(parent_bytes, probability_numerator=3):
    model = json.loads(parent_bytes)
    model["readout"][1] = [str(probability_numerator), str(4 - probability_numerator)]
    return raw(model)
