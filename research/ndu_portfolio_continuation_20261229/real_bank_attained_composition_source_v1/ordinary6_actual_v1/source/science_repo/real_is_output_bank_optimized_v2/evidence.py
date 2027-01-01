"""New bank evidence from real committed words; no old replay-schema coercion."""
from dataclasses import asdict
import math
import struct

import torch
from durable_state_v1.budget_types import action_set_digest
from joint_state_v1.joint_owner import CONTROL_ACTIONS
from state_codec import tree_digest

from h36_is_quality_replay_v1.quality_contract import score_pair
from .common import canonical, digest, parse_canonical
from .contract import (need, VERSION, PURPOSE, MEMBERS, KINDS, BATCHES, AXES, INITIAL,
    INPUTS, MANIFEST_SHA, CHECKPOINTS, EDIT_RULE, EDIT_NAME, ELEMENTS,
    BANK_CAP, EDIT_CAP, RECEIPT_CAP, resource_record)
from .model_words import tensor_words


def safe_records(records):
    rows = []
    for record in records:
        row = {}
        for key, value in record.items():
            if type(value) is float:
                need(math.isfinite(value), "FINITE_OBSERVED_SECONDS")
                row[key + "_binary64_le"] = struct.pack("<d", value).hex()
            else:
                row[key] = value
        rows.append(row)
    need(len(canonical(rows)) <= 32768, "BOUNDED_BATCH_OBSERVATIONS")
    return rows


def summarize(view):
    return dict(
        frontiers=view["frontiers"], initial_frontiers=view["initial_frontiers"],
        bindings=view["bindings"], operations=view["view"]["operations"],
        batches=[dict(batch_id=row["batch_id"], outcome=row["outcome"])
                 for row in view["view"]["joint_batches"]],
        snapshots=[{k: v for k, v in row.items() if k != "payload"}
                   for row in view["view"]["snapshots"]],
        outboxes=[{k: v for k, v in row.items() if k != "emission"}
                  for row in view["view"]["outbox"]],
        snapshot_bytes=view["snapshot_bytes"], retained_output_bytes=view["output_bytes"])


def _score(kind, target, output, n, m):
    child = {}
    m.trace.setdefault("score_traces", []).append(child)
    def compute():
        value = score_pair(kind, target, output, n, work=m.work, trace=child)
        return [value.numerator, value.denominator]
    return m.step("score", 256, compute)


def make_bank(registry, observed, bridge, source, m):
    def body():
        targets = {}
        for kind in ("image", "speech"):
            value = registry.private.values[kind]
            if kind == "speech":
                value = value["waveforms"]
            raw = tensor_words(value, kind)
            targets[kind] = dict(words_hex=raw.hex(), bytes=len(raw), sha256=digest(raw),
                input_digest=INPUTS[kind],
                valid_count=784 if kind == "image" else registry.private.valid_count)
        components = []
        outboxes = {r["process_id"]: r for r in observed["view"]["outbox"]
                    if r["operation_id"] == BATCHES[2] + ":" + r["process_id"]
                    and r["process_id"] in MEMBERS}
        for index in (0, 1):
            row = dict(component=index, outputs={})
            for kind in ("image", "speech"):
                name = kind + str(index)
                raw = observed["words"][name]
                target = bytes.fromhex(targets[kind]["words_hex"])
                loss = _score(kind, target, raw, targets[kind]["valid_count"], m)
                row["outputs"][kind] = dict(member=name, words_hex=raw.hex(),
                    bytes=len(raw), sha256=digest(raw), normalized_offline_loss=loss,
                    parameter_tree_digest=registry.parameters[name]["tree_digest"],
                    outbox_sha256=outboxes[name]["emission_digest"],
                    operation_id=BATCHES[2] + ":" + name)
            components.append(row)
        counts = [0, 0, 0, 0]
        batches = []
        for row in bridge.history:
            need(row["outcome"] == "committed", "ALL_PRIOR_BATCHES_COMMITTED")
            for record in row["records"]:
                for i, axis in enumerate(AXES):
                    counts[i] += record["observed_cost"][axis]
            batches.append(dict(batch_id=row["batch_id"], outcome=row["outcome"],
                                records=safe_records(row["records"])))
        need(tuple(counts) == INITIAL
             and m.trace["model_attempts"] == m.trace["model_returns"] == 8,
             "ACTUAL_EIGHT_CALLS_AND_FOUR_AXES")
        return dict(schema=VERSION, purpose=PURPOSE, run_id=registry.request.run_id,
            objective_digest=registry.objective, bank_generation=registry.generation,
            source_generation=registry.request.expected_source_generation,
            identity=registry.identity, source_readback=source,
            bindings={k: asdict(v) for k, v in registry.bindings.items()},
            edit_sha256=digest(registry.edit_raw), targets=targets, components=components,
            actual_resource_counts=dict(zip(AXES, counts)), resource_profile=resource_record(),
            batch_observations=batches, readout=summarize(observed),
            close_intent=dict(batch_id=BATCHES[3], operation_id=BATCHES[3] + ":controller",
                pre_frontier=observed["frontiers"]["controller"],
                expected_revision=observed["frontiers"]["controller"]["revision"] + 1,
                cost=dict(zip(AXES, (0, 0, 0, 0))), outcome_not_yet_observed=True),
            same_context_multimodal=False, physical_joint_law=None, full_monetary_fee=None,
            future_h36_admission=None, bank_contains_postclose_snapshot=False)
    value = m.step("bank_encode", BANK_CAP, body)
    return m.encode("bank_encode", "preclose-bank", value, BANK_CAP)


def checked_bindings(bank, objective, generation):
    identity = bank["identity"]
    need(digest(canonical(identity["objective"])) == objective
         and identity["objective"]["generation"] == identity["generation"]
         and identity["generation"]["source_generation"] == generation,
         "EXPECTED_BANK_OBJECTIVE")
    models = identity["objective"]["targets"]["selected_models"]
    params = identity["generation"]["parameters"]
    need(set(models) == {"image", "speech"} and set(params) == set(MEMBERS),
         "COMPLETE_PARAMETER_IDENTITIES")
    model_generation = digest(canonical(identity["generation"]))
    need(model_generation == bank["bank_generation"], "MODEL_GENERATION")
    resource = digest(canonical(resource_record()))
    bindings = {}
    for name, kind in zip(MEMBERS, KINDS):
        support = dict(member=name, kind=kind, component=int(name[-1]),
            input_digest=INPUTS[kind], parameter=params[name]["tree_digest"],
            manifest=models[kind], source_generation=generation)
        bindings[name] = dict(model_generation=model_generation,
            objective_digest=objective,
            legal_actions_digest=action_set_digest(("initialize", "readout", "stop")),
            support_digest=digest(canonical(support)), resource_profile_digest=resource)
    bindings["controller"] = dict(model_generation=model_generation, objective_digest=objective,
        legal_actions_digest=action_set_digest(CONTROL_ACTIONS),
        support_digest=digest(canonical(dict(schema=VERSION, members=MEMBERS,
                                             bank_generation=model_generation))),
        resource_profile_digest=resource)
    need(bank["bindings"] == bindings, "DERIVED_ALL_FIVE_BINDINGS")
    return bindings


def check_targets(bank, m):
    def check():
        need(set(bank["targets"]) == {"image", "speech"}, "EXACT_TARGET_AXES")
        target = bank["targets"]
        image = bytes.fromhex(target["image"]["words_hex"])
        speech = bytes.fromhex(target["speech"]["words_hex"])
        n = target["speech"]["valid_count"]
        need(type(n) is int and 1 <= n <= 4096
             and target["image"]["valid_count"] == 784
             and len(image) == 3136 and len(speech) == 16384
             and bank["identity"]["objective"]["targets"]["valid_count"] == n,
             "ORIGINAL_TARGET_SHAPES")
        values = dict(image=torch.frombuffer(bytearray(image), dtype=torch.float32).reshape(1, 28, 28),
            speech=dict(waveforms=torch.frombuffer(bytearray(speech), dtype=torch.float32).reshape(1, 4096),
                        lengths=torch.tensor((n,), dtype=torch.int64)))
        need(all(tree_digest(values[k]) == INPUTS[k] for k in INPUTS),
             "ACTUAL_FROZEN_TARGET_WORDS")
    m.step("inputs", 65536, check)


def check_bank(raw, edit_raw, run, objective, generation, observed, m):
    bank = parse_canonical(raw, BANK_CAP)
    edit = parse_canonical(edit_raw, EDIT_CAP)
    need(bank.get("schema") == VERSION and bank.get("purpose") == PURPOSE
         and bank.get("run_id") == run and bank.get("objective_digest") == objective
         and bank.get("source_generation") == generation
         and bank.get("same_context_multimodal") is False
         and bank.get("bank_contains_postclose_snapshot") is False
         and bank.get("physical_joint_law") is None and bank.get("full_monetary_fee") is None
         and bank.get("future_h36_admission") is None, "NEW_BANK_SCOPE")
    identity = bank["identity"]
    need(digest(canonical(identity["objective"])) == objective
         and digest(canonical(identity["generation"])) == bank["bank_generation"]
         and identity["objective"]["generation"] == identity["generation"]
         and identity["generation"]["source_generation"] == generation
         and identity["generation"]["parents"] == CHECKPOINTS
         and identity["objective"]["targets"]["manifest_sha256"] == MANIFEST_SHA
         and identity["objective"]["resource_profile"] == resource_record()
         and bank["resource_profile"] == resource_record(), "BANK_IDENTITY_AND_COST")
    need(digest(edit_raw) == bank["edit_sha256"]
         == identity["generation"]["edit_sha256"]
         and edit.get("rule") == EDIT_RULE and edit.get("training_calls") == 0
         and edit.get("quality_selection") is False and len(edit["records"]) == 2,
         "EXACT_EDIT_BINDING")
    for row, kind in zip(edit["records"], ("image", "speech")):
        need(row["kind"] == kind and row["member"] == kind + "1"
             and row["parameter"] == EDIT_NAME and row["elements"] == ELEMENTS[kind]
             and row["parent"] == CHECKPOINTS[kind], "EDIT_COMPONENT")
        a, b = bytes.fromhex(row["before_hex"]), bytes.fromhex(row["after_hex"])
        need(len(a) == len(b) == 4 * ELEMENTS[kind] and a != b, "EDIT_RAW_WORDS")
        params = identity["generation"]["parameters"]
        left = {p["name"]: p for p in params[kind + "0"]["tensors"]}
        right = {p["name"]: p for p in params[kind + "1"]["tensors"]}
        need(len(left) == len(right) == 22 and set(left) == set(right)
             and all(left[n] == right[n] for n in left if n != EDIT_NAME)
             and left[EDIT_NAME]["sha256"] == digest(a)
             and right[EDIT_NAME]["sha256"] == digest(b), "EDIT_PARAMETER_RECORDS")
    need(bank["bindings"] == observed["bindings"]
         and bank["actual_resource_counts"] == dict(zip(AXES, INITIAL)), "BANK_OWNER_BINDINGS")
    need(bank["source_readback"]["generation"] == generation
         and digest(canonical(bank["source_readback"]["own"])) == generation,
         "SOURCE_READBACK_GENERATION")
    check_targets(bank, m)
    pre = bank["close_intent"]
    actual = observed["frontiers"]["controller"]
    need(pre["batch_id"] == BATCHES[3]
         and pre["operation_id"] == BATCHES[3] + ":controller"
         and pre["pre_frontier"] == bank["readout"]["frontiers"]["controller"]
         and pre["expected_revision"] == 4 and actual["revision"] == 4
         and pre["cost"] == dict(zip(AXES, (0, 0, 0, 0)))
         and pre["outcome_not_yet_observed"] is True, "NONCIRCULAR_CLOSE_INTENT")
    close = next(r for r in observed["view"]["operations"]
                 if r["operation_id"] == pre["operation_id"])
    from .owner_validate import owner_json
    need(owner_json(close["ticket"])["frontier"]
         == dict(pre["pre_frontier"], revision=4), "CLOSE_PREDECESSOR")
    need(type(bank["components"]) is list and len(bank["components"]) == 2,
         "TWO_COMPLETE_COMPONENTS")
    for index, component in enumerate(bank["components"]):
        need(type(component["component"]) is int and component["component"] == index
             and set(component["outputs"]) == {"image", "speech"}, "COMPLETE_IS_AXES")
        for kind in ("image", "speech"):
            target, row = bank["targets"][kind], component["outputs"][kind]
            raw_target, raw_output = bytes.fromhex(target["words_hex"]), bytes.fromhex(row["words_hex"])
            need(len(raw_target) == len(raw_output) == 4 * ELEMENTS[kind]
                 and target["bytes"] == len(raw_target) and row["bytes"] == len(raw_output)
                 and target["sha256"] == digest(raw_target) and row["sha256"] == digest(raw_output)
                 and target["input_digest"] == INPUTS[kind]
                 and row["member"] == kind + str(index)
                 and raw_output == observed["words"][row["member"]]
                 and row["operation_id"] == BATCHES[2] + ":" + row["member"]
                 and row["parameter_tree_digest"] ==
                     identity["generation"]["parameters"][row["member"]]["tree_digest"],
                 "COMPLETE_COMMITTED_WORDS")
            output = next(r for r in observed["view"]["outbox"]
                          if r["operation_id"] == row["operation_id"])
            need(row["outbox_sha256"] == output["emission_digest"], "EXACT_OUTBOX_REFERENCE")
            need(_score(kind, raw_target, raw_output, target["valid_count"], m)
                 == row["normalized_offline_loss"], "BANK_OFFLINE_LOSS")
    return bank


def make_receipt(bank_raw, edit_raw, observed, m):
    value = dict(schema="hepta.real-is-bank-postclose-receipt.optimized.v2",
        bank_sha256=digest(bank_raw), edit_sha256=digest(edit_raw),
        run_id=observed["view"]["run"]["run_id"],
        objective=observed["view"]["run"]["objective"], status="OBSERVED_CLOSED",
        whole_owner_readonly_transaction=True, restore_calls=0, acknowledge_calls=0,
        dispatch_calls=0, observation=summarize(observed),
        raw_run=observed["view"]["run"], logical_retention=observed["view"]["retention"],
        producer_prior_exit_status_not_rewritten=True,
        work_snapshot_before_receipt_encoding=m.work.snapshot(),
        wall_cpu_observation_prefix=[{k: row[k] for k in
            ("kind", "reserved_units", "returned", "wall_ns", "cpu_ns")}
            for row in m.trace["operations"]],
        outer_transaction_and_final_return_not_yet_measured=True)
    raw = m.encode("receipt_encode", "postclose-receipt", value, RECEIPT_CAP)
    m.trace["validated_receipt_document"] = value
    m.trace["validated_receipt_raw_identity"] = raw
    return raw
