"""Frozen multi-process stage-CAS fixture and complete source/runtime identity."""

import json
from pathlib import Path

from experiments.stateful_tool_dev1.boundary_io import identity as legacy_identity, sha, write
from .store import PROFILE, SCHEMA, canonical


ROOT = Path(__file__).resolve().parent


def identity():
    sources = {}
    for path in sorted(ROOT.rglob("*.py")):
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("v2 source link or escape")
        sources[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    return dict(schema="hepta.stage-cas-fixture-identity.v2", v2_sources=sources, legacy_dependency_runtime=legacy_identity())


def batches(info):
    def request(key, operation, token=None, version=0, stage_revision=0):
        args = dict(object_key="a")
        if operation != "read":
            args.update(expected_version=version, expected_stage_revision=stage_revision)
        if token is not None:
            args["token"] = token
        return dict(schema=SCHEMA, profile=PROFILE, request_id=key, operation=operation, arguments=args,
            **{k: info[k] for k in ("deployment_id", "revision", "environment_commitment")})
    first_read = request("a_read", "read")
    first_commit = request("a_commit", "commit", stage_revision=3)
    lost_commit = request("commit_reply_lost", "commit", version=1, stage_revision=6)
    rows = [
        [first_read, request("a_stage", "stage", "k2"), request("a_check", "read")],
        [request("b_stage_other", "stage", "k0", stage_revision=1)],
        [request("a_stale_first", "commit", stage_revision=1), request("a_after_rejection", "read")],
        [request("b_stage_back", "stage", "k2", stage_revision=2)],
        [request("a_stale_aba", "commit", stage_revision=1), request("a_before_commit", "read"),
            first_commit, first_commit, request("a_final", "read")],
        [request("cold_entry", "read"), request("empty_discard", "discard", version=1, stage_revision=4),
            request("old_empty_commit", "commit", version=1, stage_revision=4), request("stage_second", "stage", "k0", version=1, stage_revision=5)],
        [lost_commit],
        [request("after_reconcile", "read"), first_read, request("fresh_after_replay", "read"),
            request("commit_reply_lost", "commit", version=1, stage_revision=5), lost_commit, request("final_goal_read", "read")]]
    return [[canonical(row)+"\n" for row in group] for group in rows]


def load_plan(root, expected_sha):
    raw = (root / "PLAN.json").read_bytes()
    if sha(raw) != expected_sha:
        raise ValueError("original stage-CAS plan changed")
    plan = json.loads(raw)
    if plan["identity"] != identity() or plan["worker_sizes"] != [3, 1, 2, 1, 5, 4, 1, 6]:
        raise ValueError("source/runtime or frozen exposure allocation changed")
    if (plan["batches"] != batches(plan["public_info"]) or plan["fault_worker"] != 7
            or plan["fault_call"] != 17 or plan["schema"] != "hepta.stage-cas-boundary-plan.v2"):
        raise ValueError("frozen interleaving or fault injection changed")
    return plan


def gates(responses, final, historical):
    by_call = {r["index"]: r["response"] for r in responses}
    if set(by_call) != set(range(1, 24)):
        return dict(complete_twenty_three_original_outcomes=False)
    outcome = {key: value["receipt"]["outcome"] for key, value in by_call.items()}
    return dict(complete_twenty_three_original_outcomes=True,
        first_stage_actually_observed=outcome[3] == dict(status="OBSERVED", value=13, version=0, stage_revision=1, staged_value=26, staged_base=0),
        competing_stage_actually_observed=outcome[6] == dict(status="OBSERVED", value=13, version=0, stage_revision=2, staged_value=14, staged_base=0),
        replacement_and_same_value_aba_rejected=all(outcome[i] == dict(status="REJECTED", reason="stale_stage_revision") and by_call[i]["resolution"] == "new" for i in (5, 8)),
        aba_is_fresh_cas_check=by_call[5]["receipt"]["request"]["request_id"] != by_call[8]["receipt"]["request"]["request_id"],
        same_value_aba_visible=outcome[9] == dict(status="OBSERVED", value=13, version=0, stage_revision=3, staged_value=26, staged_base=0),
        legitimate_commit_once=outcome[10] == dict(status="ACCEPTED", version=1, stage_revision=4) and by_call[11]["resolution"] == "replayed" and by_call[11]["receipt"] == by_call[10]["receipt"] and not by_call[11]["object_state_changed_this_call"],
        cold_read_keeps_both_revisions=outcome[12] == outcome[13] == dict(status="OBSERVED", value=26, version=1, stage_revision=4, staged_value=None, staged_base=None),
        empty_discard_advances=outcome[14] == dict(status="ACCEPTED", version=1, stage_revision=5) and outcome[15] == dict(status="REJECTED", reason="stale_stage_revision"),
        lost_reply_original_recovered=historical["status"] == "RECORDED" and historical["resolution"] == "historical_only" and historical["receipt"] == by_call[17]["receipt"] and outcome[17] == dict(status="ACCEPTED", version=2, stage_revision=7),
        old_read_replay_remains_historical=by_call[19]["resolution"] == "replayed" and by_call[19]["receipt"] == by_call[1]["receipt"] and outcome[19]["value"] == 13,
        original_conflict_and_quarantine_retained=[by_call[i]["resolution"] for i in (21, 22)] == ["conflicted", "quarantined"],
        final_fresh_goal_reads=all(outcome[i] == dict(status="OBSERVED", value=27, version=2, stage_revision=7, staged_value=None, staged_base=None) and by_call[i]["resolution"] == "new" for i in (18, 20, 23)),
        durable_counts=(final["requests"], final["exposures"], final["quarantined"]) == (19, 23, 1),
        final_world=final["world"] == [dict(object_key="a", value=27, version=2, stage_revision=7, staged_value=None, staged_base=None)])
