"""Hand-fixed rational origin cases; builders are not run during preparation."""
import hashlib
import json

TEST_ORDER = (
    "test_01_anchor_origin_and_ideal_gain",
    "test_02_repeated_centers_real_grid_error",
    "test_03_outer_scale_must_not_disappear",
    "test_04_finite_exp_branches_and_refusals",
    "test_05_original_bytes_and_plan_binding",
    "test_06_zero_weight_rows_and_spent_refusal_budget",
)


def raw(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def rat(numerator, denominator=1):
    return {"n": str(numerator), "d": str(denominator)}


def fixture(kind="anchor"):
    if kind not in ("anchor", "repeat", "outer_scale", "zero_weight", "nonunit_ell"):
        raise ValueError("fixed handwritten origin fixture")
    repeat, outer = kind == "repeat", kind == "outer_scale"
    factor = {"centers": [[rat(0)], [rat(0)]] if repeat else [[rat(0)]],
              "masses": [rat(1, 3), rat(2, 3)] if repeat else [rat(1)]}
    components = [{"mass": rat(1, 2) if outer else rat(1), "factors": [factor]}]
    if outer:
        components.append({"mass": rat(1, 2),
                           "factors": [{"centers": [[rat(2)]], "masses": [rat(1)]}]})
    readout = [["3", "1"], ["1", "3"]] if (repeat or outer) else [["2", "2"]]
    model = {
        "schema": "hepta.binary-heat-circuit.model.v1",
        "family": "decomposable-gaussian-binary-alias-v1",
        "token_map": "binary-lsb-integer-mod-v1", "encoder_sha256": "1" * 64,
        "state_dim": 1, "vocabulary_size": 2, "scopes": [[0]],
        "ell": rat(2 if kind == "nonunit_ell" else 1), "sigma": rat(1), "T": rat(1), "components": components,
        "readout_bits": 2, "floor_numerators": ["1"], "readout": readout,
    }
    examples = [{"id": "origin0", "x": [rat(0)], "token": 0, "weight_num": "1"}]
    if kind == "zero_weight":
        examples.append({"id": "zero1", "x": [rat(5)], "token": 1, "weight_num": "0"})
    data = {"schema": "hepta.binary-heat-circuit.dataset.v1", "partition_id": "origin-" + kind,
            "encoder_sha256": model["encoder_sha256"], "weight_bits": 0, "examples": examples}
    model_bytes, data_bytes = raw(model), raw(data)
    basis = {key: value for key, value in model.items()
             if key not in ("readout_bits", "floor_numerators", "readout")}
    basis_sha = digest(raw(basis))
    pg, time = (3 if repeat else 2), (1 if outer else 0)
    plan = {"schema": "hepta.heat-gate-origin-reader-plan.v1", "exp_bits": 8,
            "max_joint_tv": rat(1, 16 if repeat else 10 if outer else 64)}
    plan_bytes = raw(plan)
    task = {
        "schema": "hepta.binary-heat-circuit.update-task.v1", "kind": "FieldUpdate",
        "family": model["family"], "operation_id": "origin-" + kind,
        "model_sha256": digest(model_bytes), "basis_sha256": basis_sha,
        "dataset_sha256": digest(data_bytes), "training_time": rat(time),
        "grids": {"gate_bits": pg, "posterior_bits": 3, "readout_bits": 2,
                  "gap_bits": 8, "weight_bits": 0},
        "limits": {"input_bits": 256, "core_temporary_bits": 8192,
                   "gate_temporary_bits": 8192, "core_work_units": 2000000,
                   "gate_work_units": 2000000, "audit_events": 100000,
                   "document_bytes": 2097152},
        "backend": {"name": "exact_common_denominator", "parameters": {},
                    "producer_source_sha256": "a" * 64, "reader_source_sha256": "b" * 64},
        "retention": rat(1, 2), "prox_weight": rat(0), "epsilon": rat(1, 100),
        "exponential_width": rat(1, 100),
    }
    task_bytes = raw(task)
    mixture = ["2", "2"] if outer else [str(1 << pg)]
    local = ["3", "5"] if repeat else ["4", "4"] if outer else ["4"]
    gates = {
        "schema": "hepta.heat-dyadic-gate-reference.v1",
        "binding": {"basis_sha256": basis_sha, "encoder_sha256": model["encoder_sha256"],
                    "query_manifest_sha256": digest(data_bytes), "gate_source_sha256": "c" * 64,
                    "gate_reader_sha256": "d" * 64, "precision_plan_sha256": digest(plan_bytes),
                    "gate_bits": pg, "training_time": rat(time)},
        "example_ids": [example["id"] for example in examples],
        "mixture_numerators": [list(mixture) for unused in examples],
        "local_numerators": [list(local) for unused in examples],
        "ideal_gate_tv_upper": [rat(0) for unused in examples],
    }
    gate_bytes = raw(gates)
    z = ["5", "0", "3", "0"] if repeat else ["6", "0", "2", "0"] if outer else ["8", "0"]
    counts = [z[j:j + 2] for j in range(0, len(z), 2)]
    saved = [[z]]
    if kind == "zero_weight":
        saved.append(None)
    record = {
        "schema": "hepta.heat-post-gate-counts.v1", "backend": "exact_common_denominator",
        "task_sha256": digest(task_bytes), "parent_sha256": digest(model_bytes),
        "basis_sha256": basis_sha, "dataset_sha256": digest(data_bytes),
        "gate_table_sha256": digest(gate_bytes), "covered_example_ids": gates["example_ids"],
        "posterior_bits": 3, "weight_bits": 0, "total_weight_numerator": "1",
        "count_numerators": counts, "saved_posteriors": saved,
        "accounting": {"fixture_is_handwritten": True, "producer_executed": False},
        "scope": "conditional_on_supplied_dyadic_gate_rows",
        "ideal_gaussian_source_verified": False, "numeric_precision_plan_verified": False,
        "native_execution": False,
    }
    return {"task_bytes": task_bytes, "parent_bytes": model_bytes,
            "dataset_bytes": data_bytes, "gate_bytes": gate_bytes,
            "reader_plan_bytes": plan_bytes, "count_bytes": raw(record)}


def origin_arguments(data):
    return {key: value for key, value in data.items() if key != "count_bytes"}


def anchor_candidate(parent_bytes, numerator=3):
    model = json.loads(parent_bytes)
    model["readout"] = [[str(numerator), str(4 - numerator)]]
    return raw(model)
