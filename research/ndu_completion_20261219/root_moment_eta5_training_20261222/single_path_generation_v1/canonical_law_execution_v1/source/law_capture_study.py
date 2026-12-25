"""Fixed three-policy capture adapter for the existing v4 owner; no new owner or selection."""
import hashlib
import io
import time
import numpy as np
import torch
from model import JointLowCost, BUDGET, FEE
from rescore_arrays import need, decode, data_gate, table_gate, compare, pin
from capture_internal_law import ORDER, capture_policy, finish_capture, new_capture_work
from law_snapshot_decode import new_decode_work, decode_snapshot

OUTPUT_NAMES = tuple(name + suffix for name in ORDER for suffix in
                     (".P1078.npz", ".C512.npz", ".law_snapshot.npz", ".old_field_words.npz"))


def new_record():
    return dict(capture=new_capture_work(), decode=dict(archives=[], members=0,
        reserved_bytes=0, returned_bytes=0), comparison=dict(compared_elements=0, comparisons={}),
        snapshot_decode=new_decode_work(), serialization=[], context_copy_bytes=0,
        snapshot_hash_bytes=0, data_join=None, complete_cost=None, completed=[],
        training_updates=0, reverse_calls=0, random_draws=0, root_log_calls=0,
        physical_qplus="not_executed", hard_constraints="not_evaluated",
        source_scope="same three fixed checkpoints; continuous F64 full-tree snapshots")


def prepare(raw, inputs, record):
    need(tuple(inputs["policies"]) == ORDER and inputs["seed"] == 1103
         and inputs["original_data_gate_common"]["eta"] == 5
         and inputs["original_data_gate_common"]["fee"] == FEE == 5e-6 and BUDGET == 18000,
         "fixed_three_capture_design")
    decoded = {name: decode(value, name, record["decode"]) for name, value in raw.items()}
    data, cohort = decoded["train"], decoded["cohort"]
    indices = data_gate(data, cohort, {"common": inputs["original_data_gate_common"]})
    need(data["id"].tolist() == inputs["train_ids"]
         and cohort["id"].tolist() == inputs["constraint_ids"], "exact_P1078_C512_ID_lists")
    models, old_tables = {}, {}
    for column in inputs["expected_columns"]:
        name = column["name"]
        generator, actor = decoded[column["generator"]], decoded[column["actor"]]
        need(all(v.dtype.kind == "f" and np.isfinite(v).all()
                 for v in (*generator.values(), *actor.values())), "finite_retained_weight_arrays")
        models[name] = JointLowCost(generator, actor)
        models[name].set_arm("joint")
        old, old_c = decoded[name + ".P1078"], decoded[name + ".C512"]
        table_gate(old, data["id"], True)
        need(set(old_c) == set(old)
             and all(old_c[k].dtype == old[k].dtype and old_c[k].shape == old[k][:512].shape
                     and old_c[k].tobytes(order="C") == old[k][:512].tobytes(order="C")
                     for k in old), "old_C512_is_exact_P1078_projection")
        old_tables[name] = old
    need(tuple(models) == ORDER, "three_models_in_fixed_order")
    record["data_join"] = dict(P_ids=pin(data["id"]), C_ids=pin(cohort["id"]),
        labels=pin(data["label"]), C_row_indices=indices.tolist(),
        known_training_domain=True, independent_holdout=False)
    return data, cohort, indices, models, old_tables


def capture(prepared, inputs, deadline, record, artifacts):
    data, cohort, indices, models, old_tables = prepared
    for column in inputs["expected_columns"]:
        name = column["name"]
        table, snapshot = capture_policy(name, models[name], data, column["parameter_identity"],
                                          column["buffers"], deadline, record["capture"])
        table_gate(table, data["id"], True)
        artifacts[name + ".P1078.npz"] = table
        count = sum(value[:512].nbytes for value in table.values())
        need(record["context_copy_bytes"] + count <= 3 * 512 * 120, "fixed_C512_copy_cap")
        record["context_copy_bytes"] += count
        projected = {k: value[:512].copy(order="C") for k, value in table.items()}
        need(projected["id"].tobytes() == cohort["id"].tobytes(), "captured_true_C512_order")
        artifacts[name + ".C512.npz"] = projected
        artifacts[name + ".law_snapshot.npz"] = snapshot
        differences, report = compare(old_tables[name], table, name, record["comparison"])
        artifacts[name + ".old_field_words.npz"] = differences
        record["capture"]["endpoints"][name]["old_comparison"] = report
        record["completed"].append(name)
    record["complete_cost"] = finish_capture(record["capture"])
    need(tuple(artifacts) == OUTPUT_NAMES and tuple(record["completed"]) == ORDER
         and record["context_copy_bytes"] == 3 * 512 * 120, "complete_twelve_snapshot_outputs")


class FiniteBuffer(io.BytesIO):
    """Only limits the original np.savez_compressed memory sink before every write."""
    def __init__(self, cap):
        super().__init__()
        self.cap, self.reserved, self.returned = cap, 0, 0

    def write(self, raw):
        size = len(raw)
        need(self.tell() >= 0 and self.tell() + size <= self.cap
             and self.reserved + size <= 2 * self.cap, "bounded_NPZ_serialization_before_write")
        self.reserved += size
        returned = super().write(raw)
        self.returned += returned
        need(returned == size, "complete_NPZ_buffer_write")
        return returned


def serialize(name, arrays, record, deadline):
    need(name in OUTPUT_NAMES and name not in [r["name"] for r in record["serialization"]],
         "one_serialization_per_fixed_artifact")
    need(time.monotonic() < deadline, "serialization_deadline")
    is_snapshot = name.endswith(".law_snapshot.npz")
    stream = FiniteBuffer((24 if is_snapshot else 4) << 20)
    row = dict(name=name, raw_array_bytes=sum(v.nbytes for v in arrays.values()),
               reserved=0, returned=0, output_bytes=0, validated=False, error=None)
    record["serialization"].append(row)
    try:
        np.savez_compressed(stream, **arrays)
        raw = stream.getvalue()
        row["output_bytes"] = len(raw)
        if is_snapshot:
            decoded = decode_snapshot(raw, arrays["id"].tobytes(order="C"),
                                      arrays["label"].tobytes(order="C"), record["snapshot_decode"])
            for key, payload in decoded.items():
                need(record["snapshot_hash_bytes"] + 2 * len(payload) <= 2 * 56201664,
                     "three_snapshot_payload_hash_budget")
                record["snapshot_hash_bytes"] += 2 * len(payload)
                need(dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest()) == pin(arrays[key]),
                     "serialized_snapshot_exact_original_payload:" + key)
        row["validated"] = True
        need(time.monotonic() < deadline, "serialization_complete_deadline")
        return raw
    except BaseException as error:
        row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
    finally:
        row["reserved"], row["returned"] = stream.reserved, stream.returned
        stream.close()


def outputs_complete(record):
    return (len(record["serialization"]) == 12
            and all(r["validated"] and r["error"] is None for r in record["serialization"])
            and record["snapshot_hash_bytes"] == 2 * 56201664
            and record["snapshot_decode"]["member_count"] == 42
            and record["snapshot_decode"]["first_error"] is None
            and all(r["complete"] for r in record["snapshot_decode"]["archives"]))

def partial_cost(record):
    keys = ("linear_attempted_mac", "linear_returned_mac", "moment_exp_attempted_elements",
            "moment_exp_returned_elements", "metric_scalar_attempted", "metric_scalar_returned")
    return {key: sum(row["work"][key] for row in record["capture"]["full_score_calls"]) for key in keys}
