"""Two fixed training contexts, nine preset shared-cache policies; inherited I/O is supplied by caller."""
import hashlib
import json
import time
import torch
import interval_math as im
from canonical_reward_math import EXP_COUNTS
from path_comparison_study import (CONTEXTS, prepare, identity_pass, new_record as preparation_record)
from rescore_arrays import pin as array_pin
from single_path_support import ORDER, CAPS, need
from shared_ti_state import PROFILE, TABLES
from shared_ti_catalog import new_catalog_work, build_catalog
from shared_ti_score import new_score_work, score_catalog, compare_all

ACTUAL_PIN = dict(bytes=4313955, sha256="a363004fbe84ad26d1fbc66f29ee4d7626fda76cd562b6c59a8eaecbcc3bdc49")
MEAN_PINS = (
    dict(bytes=1221057, sha256="035762e6d6c03b52392d9f96acbf61636e7913bac566241e9b5690b043379e40"),
    dict(bytes=1221388, sha256="dcdd8c0f86038cea532205b93961588110cc09ac82ac4c72a9dbc6042c82dbc8"))
FILE_KEYS = ("LAW_mean600_P0.json", "LAW_mean600_P1.json", "REWARD_RESULT.json")


def new_record():
    return dict(schema="hepta.shared-TI.actual-study.v1", profile=PROFILE,
        preparation=preparation_record(), prepared=False, completed=False, passed=False,
        input_hash_reserved=0, input_hash_returned=0, first_error=None, final_errors=[],
        groups=[dict(index=i, identity=v, status="not_run", catalog=None, catalog_pin=None,
            construction=None, score_work=None, scores=None, error=None) for i, v in CONTEXTS],
        comparisons=[], artifacts={}, totals=None, interval_delta={},
        training_updates=0, reverse_calls=0, full_tree_calls=0, random_draws=0,
        prior_qualifications_replayed=0, new_LP_calls=0, new_CE_log_calls=0,
        original_negative_reference_unchanged=True, selection_by_observed_token_only=True,
        full_P1078_C512_certificate=None, heldout_certificate=None,
        physical_budget_pass=None, loading_residency_decoder_prices=None)


def raw_pin(value):
    return dict(bytes=len(value), sha256=hashlib.sha256(value).hexdigest())


def admit(raw, inputs, record):
    expected = {n: {k: p[k] for k in ("bytes", "sha256")}
                for n, p in inputs["weight_inputs"].items()}
    expected.update(dict(zip(FILE_KEYS, (*MEAN_PINS, ACTUAL_PIN))))
    need(type(raw) is dict and set(raw) == set(expected) and len(raw) == 11,
         "eight_original_NPZs_two_mean_laws_and_one_reward_result")
    for name, wanted in expected.items():
        value = raw[name]
        need(type(value) is bytes and len(value) == wanted["bytes"]
             and len(value) <= 8 << 20 and record["input_hash_reserved"] + len(value) <= 16 << 20,
             "bounded_actual_shared_input")
        record["input_hash_reserved"] += len(value)
        actual = raw_pin(value)
        record["input_hash_returned"] += len(value)
        need(actual == wanted, "complete_original_input:" + name)
    old = json.loads(raw["REWARD_RESULT.json"])
    need(old["schema"] == "hepta.canonical-reward.study.v1" and old["completed"] is True
         and old["passed"] is True and old["first_error"] is None and len(old["groups"]) == 6
         and len(old["targets"]) == 2, "Root_accepted_original_six_reward_groups")
    for pos, row in enumerate(old["groups"]):
        need(row["name"] == "LAW_" + ORDER[pos // 2] + "_P" + str(pos % 2) + ".json"
             and row["status"] == "complete" and row["error"] is None
             and (row["result"]["policy"], row["result"]["index"], row["result"]["identity"])
                 == (ORDER[pos // 2], *CONTEXTS[pos % 2]), "original_reward_group_order")
    groups = [json.loads(raw[name]) for name in FILE_KEYS[:2]]
    for pos, group in enumerate(groups):
        prior, target = old["groups"][2 + pos]["result"], old["targets"][pos]
        need((group["policy"], group["index"], group["identity"]) == ("mean600", *CONTEXTS[pos])
             and prior["binding"]["law_sha256"] == MEAN_PINS[pos]["sha256"]
             and prior["binding"]["input_archive_sha256"] == expected["train"]["sha256"]
             and target["index"] == CONTEXTS[pos][0] and target["identity"] == CONTEXTS[pos][1]
             and target["label"] == prior["label"], "actual_mean_law_score_target_join")
    return groups, old


def aggregate(record):
    construction = [r["construction"] for r in record["groups"] if r["construction"] is not None]
    score = [r["score_work"]["context_work"] for r in record["groups"]
             if r["score_work"] is not None and r["score_work"]["context_work"] is not None]
    return dict(
        path_calls_started=sum(len(w["probes"]) for w in construction),
        path_calls_returned=sum(p["path_work"]["completed"] for w in construction for p in w["probes"]),
        suffix_calls_started=sum(len(p["extension"]["counterfactuals"]) for w in construction
            for p in w["probes"] if p["extension"] is not None),
        suffix_calls_returned=sum(b["status"] == "completed" for w in construction
            for p in w["probes"] if p["extension"] is not None for b in p["extension"]["counterfactuals"]),
        network_attempted={k: sum(w["network_attempted"][k] for w in construction) for k in CAPS},
        network_returned={k: sum(w["network_returned"][k] for w in construction) for k in CAPS},
        reward_exp_started=sum(w["reward_moment_exp_started"] for w in score),
        reward_exp_returned=sum(w["reward_moment_exp_returned"] for w in score),
        score_expression_units_reserved=sum(w["attempted"]["integer_expression_units_reserved"] for w in score),
        compare_expression_units_reserved=sum(r["work"]["integer_expression_units_reserved"]
            for r in record["comparisons"] if r["work"] is not None),
        columns_completed=sum(len(r["scores"]) for r in record["groups"] if r["scores"] is not None))


@torch.no_grad()
def run(raw, inputs, *, record, deadline, emit):
    """emit(name, raw_bytes) is the existing bounded create-only put plus whole-byte readback."""
    need(type(record) is dict and record == new_record(), "fresh_two_context_shared_study")
    prepared, old, groups = None, None, None
    before = dict(im.COUNTS)
    try:
        need(time.monotonic() < deadline and callable(emit), "fixed_shared_study_deadline")
        groups, old = admit(raw, inputs, record)
        prepared = prepare({n: raw[n] for n in inputs["weight_inputs"]}, inputs, record["preparation"])
        record["prepared"] = True
        identity_pass(prepared, record["preparation"], "before")
        models, publics, _ = prepared
        for pos, row in enumerate(record["groups"]):
            need(time.monotonic() < deadline, "shared_actual_deadline")
            prior, target = old["groups"][2 + pos]["result"], old["targets"][pos]
            need(record["preparation"]["public_before"][pos]["pin"] == target["public"]
                 and prior["binding"]["public_sha256"] == target["public"]["sha256"],
                 "same_actual_public_tensor")
            row["status"], row["construction"] = "constructing", new_catalog_work()
            try:
                catalog = build_catalog(models, publics[pos], groups[pos],
                                        work=row["construction"], deadline=deadline)
                row["catalog"] = catalog
                data = (json.dumps(catalog, sort_keys=True, allow_nan=False) + "\n").encode()
                need(len(data) <= 1 << 20, "bounded_complete_shared_catalog")
                name = "SHARED_CATALOG_P" + str(pos) + ".json"
                row["catalog_pin"] = raw_pin(data)
                emit(name, data)
                record["artifacts"][name] = row["catalog_pin"]
                row["status"], row["score_work"] = "scoring", new_score_work()
                row["scores"] = score_catalog(catalog, groups[pos], prior,
                    target["target_hex"], target["label"], catalog_sha256=row["catalog_pin"]["sha256"],
                    work=row["score_work"], deadline=deadline)
                row["status"] = "complete"
            except BaseException as error:
                row["status"] = "failed"
                row["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
                raise
        compare_all([r["result"] for r in old["groups"][:2]],
                    [r["result"] for r in old["groups"][2:4]],
                    [r["scores"] for r in record["groups"]],
                    records=record["comparisons"], deadline=deadline)
        record["totals"] = aggregate(record)
        t = record["totals"]
        need((t["path_calls_started"], t["path_calls_returned"],
              t["suffix_calls_started"], t["suffix_calls_returned"]) == (20, 20, 40, 40)
             and t["network_attempted"] == t["network_returned"]
             and t["network_returned"]["linear_mac"] == 487040
             and t["reward_exp_started"] == t["reward_exp_returned"] == 40
             and t["score_expression_units_reserved"] == 6578176
             and t["compare_expression_units_reserved"] == 487424
             and t["columns_completed"] == 18 and len(record["comparisons"]) == 18,
             "complete_fixed_shared_catalog_cost")
        record["completed"] = True
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:2000])
    finally:
        if prepared is not None:
            try:
                identity_pass(prepared, record["preparation"], "after")
            except BaseException as error:
                record["final_errors"].append(dict(type=type(error).__name__, message=str(error)[:2000]))
            for pos, public in enumerate(prepared[1]):
                try:
                    need(record["preparation"]["public_hash_bytes"] + 1024 <= 4096,
                         "two_original_public_hash_passes")
                    record["preparation"]["public_hash_bytes"] += 1024
                    p = dict(index=CONTEXTS[pos][0], identity=CONTEXTS[pos][1],
                             pin=array_pin(public.detach().numpy()))
                    record["preparation"]["public_after"].append(p)
                    need(p == record["preparation"]["public_before"][pos], "actual_public_unchanged")
                except BaseException as error:
                    record["final_errors"].append(dict(type=type(error).__name__, message=str(error)[:2000]))
        record["interval_delta"] = {k: im.COUNTS.get(k, 0) - before.get(k, 0)
            for k in set(im.COUNTS) | set(before) if im.COUNTS.get(k, 0) != before.get(k, 0)}
        record["totals"] = aggregate(record)
    record["passed"] = (record["completed"] and record["first_error"] is None
        and not record["final_errors"] and record["interval_delta"] == {k: 40*v for k, v in EXP_COUNTS.items()}
        and record["preparation"]["identity_reserved"] == record["preparation"]["identity_returned"] == 719184
        and record["preparation"]["public_before"] == record["preparation"]["public_after"])
    record["favorable_outcome_required_for_execution_success"] = False
    return record
