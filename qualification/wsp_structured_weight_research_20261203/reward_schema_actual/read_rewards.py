"""One bounded read of already materialized financial-reward evidence.

Never import deployed producer code, open SQLite/OMS, or claim provenance from
the consistency of copied amounts.  All paths below are fixed before reading.
"""
import time
ENTRY = time.monotonic()
import base64
import hashlib
import json
import math
import os
import re
import resource
import stat
import sys
from decimal import Decimal
from fractions import Fraction

ROOT = "/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533/control"
PERIOD = "/home/alex/.config/heptatrader/pnl-period.json"
EXPECTED_PERIOD = "61995fcedc2993d7ac33d2ed86c9613068c5a3ecd0d1c377e612639cd5a0958f"
MAX_TOTAL = 5 * 1024 * 1024
MAX_EPISODES = 16
HEX64 = re.compile(r"[0-9a-f]{64}\Z")


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    # Byte definition in the original, job-pinned integrity.py.  In particular
    # ensure_ascii retains json.dumps' True default; it is not silently False.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "DUPLICATE_JSON_KEY")
        out[key] = value
    return out


def parse(raw):
    def bad(token):
        raise ValueError("NONFINITE_JSON:" + token)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def identity(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
            s.st_mode, s.st_uid, s.st_gid, s.st_nlink]


class Reader:
    def __init__(self):
        self.total = 0
        self.records = []

    def read(self, path, maximum):
        before = os.lstat(path)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "REGULAR_SINGLE_LINK_REQUIRED")
        need(before.st_uid == os.geteuid(), "SOURCE_OWNER_MISMATCH")
        need(0 <= before.st_size <= maximum, "FILE_SIZE_LIMIT")
        need(self.total + before.st_size <= MAX_TOTAL, "TOTAL_READ_LIMIT")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
        raw = bytearray()
        after_fd = after_path = None
        try:
            opened = os.fstat(fd)
            need(identity(opened) == identity(before), "OPEN_IDENTITY_CHANGED")
            while len(raw) < before.st_size:
                chunk = os.read(fd, min(65536, before.st_size - len(raw)))
                need(bool(chunk), "SHORT_READ")
                raw.extend(chunk)
            after_fd = os.fstat(fd)
        finally:
            os.close(fd)
            self.total += len(raw)
            record = {"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "raw_base64": base64.b64encode(raw).decode(), "before": identity(before),
                      "after_fd": identity(after_fd) if after_fd is not None else None,
                      "after_path": None, "complete_length": len(raw) == before.st_size}
            self.records.append(record)  # Preserve a failed short-read prefix as well.
        after_path = os.lstat(path)
        record["after_path"] = identity(after_path)
        need(identity(before) == identity(after_fd) == identity(after_path), "READ_VERSION_CHANGED")
        return parse(raw), record

    def finish(self):
        # Per-path stability observations only.  No multi-file atomic-snapshot
        # or SQLite transaction claim follows from this metadata check.
        out = []
        for rec in self.records:
            try:
                end = identity(os.lstat(rec["path"]))
                out.append({"path": rec["path"], "end": end,
                            "same_independent_version": end == rec["before"]})
            except OSError as exc:
                out.append({"path": rec["path"], "same_independent_version": False,
                            "error": type(exc).__name__ + ":" + str(exc)})
        return out


def number(value):
    # Exact real interpretation of the stored scalar, independent of the
    # producer's Decimal context.  A discrepancy is reported, never repaired.
    need(type(value) in (str, int, float), "AMOUNT_TYPE")
    if type(value) is float:
        need(math.isfinite(value), "NONFINITE_AMOUNT")
        return Fraction.from_float(value)
    if type(value) is int:
        need(value.bit_length() <= 2048, "INTEGER_AMOUNT_LIMIT")
        return Fraction(value)
    need(len(value) <= 512, "DECIMAL_TEXT_LIMIT")
    d = Decimal(value)
    need(d.is_finite(), "NONFINITE_DECIMAL")
    need(abs(d.as_tuple().exponent) <= 512, "DECIMAL_EXPONENT_LIMIT")
    return Fraction(d)


def packed(q):
    return {"numerator": str(q.numerator), "denominator": str(q.denominator)}


def times(value, path=""):
    out = []
    if isinstance(value, dict):
        for key, item in value.items():
            here = path + "/" + key
            if (key.endswith("_ms") or key in ("timestamp", "time", "ts")) and not isinstance(item, (dict, list)):
                out.append({"field": here, "value": item, "type": type(item).__name__})
            elif isinstance(item, (dict, list)):
                out.extend(times(item, here))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            if isinstance(item, (dict, list)):
                out.extend(times(item, path + "/" + str(i)))
    return out


def account(rec):
    need(isinstance(rec, dict), "REWARD_OBJECT")
    rid = rec.get("reward_id")
    need(isinstance(rid, str) and HEX64.fullmatch(rid), "REWARD_ID_FORMAT")
    need(rec.get("schema") == "heptatrader.observed-execution-reward.v2", "REWARD_SCHEMA")
    checks = {"reward_content_id": rid == digest({k: v for k, v in rec.items() if k != "reward_id"})}
    rows = rec["executions"]
    need(isinstance(rows, list) and 1 <= len(rows) <= 2048, "EXECUTION_COUNT_BOUND")
    position = cash = fees = Fraction(0)
    commands, ids, missing, crossings, early_flat = [], [], [], [], []
    numeric_schema = []
    for i, ex in enumerate(rows):
        need(isinstance(ex, dict), "EXECUTION_OBJECT")
        q, p = number(ex["quantity"]), number(ex["price"])
        need(q > 0 and p > 0 and ex["side"] in ("BUY", "SELL"), "EXECUTION_NUMERIC_SIDE")
        need(ex["execution_id"] not in ids, "DUPLICATE_EXECUTION_ID")
        ids.append(ex["execution_id"])
        if ex["command_id"] not in commands:
            commands.append(ex["command_id"])
        signed = q if ex["side"] == "BUY" else -q
        if position and position * (position + signed) < 0:
            crossings.append(i)
        position += signed
        cash -= signed * p
        if not position and i != len(rows) - 1:
            early_flat.append(i)
        if ex.get("commission") is None or ex.get("commission_currency") != "USD":
            missing.append(i)
        else:
            fees += number(ex["commission"])
        numeric_schema.append({"quantity": type(ex["quantity"]).__name__, "price": type(ex["price"]).__name__,
                               "commission": type(ex.get("commission")).__name__})
    checks.update(episode_content_id=rec.get("episode_id") == digest({"period": rec["period_id"],
        "instrument": rec["instrument"], "commands": commands}),
        ordered_command_ids=rec.get("command_ids") == commands,
        ordered_execution_ids=rec.get("execution_ids") == ids,
        open_command=bool(commands) and rec.get("open_command_id") == commands[0],
        final_position_zero=position == 0, no_crossing=not crossings,
        one_flat_to_flat_cycle=not early_flat,
        gross_matches_exact_stored_executions=number(rec["realized_gross_usd"]) == cash,
        declared_not_on_policy=rec.get("laya_on_policy") is False,
        declared_no_policy_gradient=rec.get("policy_gradient_allowed") is False,
        declared_no_effect_authority=rec.get("effect_authority") is False,
        internal_settlement_flag=rec.get("settlement_complete") is (not bool(rec.get("unsettled_commands"))),
        internal_eligibility_flag=rec.get("learning_eligible") is (not bool(rec.get("learning_exclusion_reasons"))))
    net = None
    if rec.get("fees_complete") is True:
        checks["complete_fee_inputs"] = not missing
        checks["fees_match_exact_stored_executions"] = number(rec["actual_commissions_usd"]) == fees
        net = cash - fees
        checks["net_matches_exact_stored_executions"] = number(rec["realized_net_usd"]) == net
    else:
        checks["incomplete_amounts_not_imputed"] = rec.get("actual_commissions_usd") is None and rec.get("realized_net_usd") is None
    return {"reward_id": rid, "episode_id": rec.get("episode_id"), "instrument": rec.get("instrument"),
            "currency": rec.get("currency"), "checks": checks,
            "all_internal_checks_pass": all(checks.values()), "execution_count": len(rows),
            "numeric_input_types": numeric_schema, "gross_exact": packed(cash),
            "reported_fee_sum_exact": packed(fees), "net_exact_if_complete": packed(net) if net is not None else None,
            "input_identity_claims": {k: rec.get(k) for k in ("input_id", "forecast_id", "behavior_model_id", "exact_input_bound", "input_attribution")},
            "learning_eligible_claim": rec.get("learning_eligible"),
            "learning_exclusion_reasons": rec.get("learning_exclusion_reasons"),
            "excluded_costs": rec.get("excluded_costs"), "stored_time_fields": times(rec),
            "upstream_settlement_or_request_prefix_reverified": False,
            "ACT40_identity_join_performed": False,
            "ACT_economic_causal_credit_established": False}


def run(reader, out):
    status, status_pin = reader.read(ROOT + "/status.json", 64 * 1024)
    rewards, rewards_pin = reader.read(ROOT + "/rewards-status.json", 512 * 1024)
    period, period_pin = reader.read(PERIOD, 64 * 1024)
    need(status.get("schema") == "heptatrader.laya-resident-status.v1", "CONTROL_SCHEMA")
    need(rewards.get("schema") == "heptatrader.laya-reward-status.v2", "REWARD_STATUS_SCHEMA")
    all_rows, eligible = rewards["execution_rewards"], rewards["rewards"]
    need(isinstance(all_rows, list) and isinstance(eligible, list), "REWARD_ARRAY_TYPE")
    need(len(all_rows) <= MAX_EPISODES and len(eligible) <= MAX_EPISODES, "EPISODE_CAPACITY")
    out["control_observed"] = {k: status.get(k) for k in ("at_ms", "reward_sync_at_ms", "active_execution_reward_count",
        "active_pnl_reward_count", "historical_confirmed_pnl_rewards", "last_candidate_id", "training_lineage")}
    out["reward_snapshot"] = {k: rewards.get(k) for k in ("schema", "at_ms", "source_prefix", "components", "blocked", "reason",
        "fees_complete", "pnl_reward_ready", "financial_outcomes_available", "action_policy_gradient_used", "broker_orders_sent")}
    out["period"] = {"top_level_keys": sorted(period), "period_id": period.get("period_id"),
                     "matches_original_bound_period_bytes": period_pin["sha256"] == EXPECTED_PERIOD}
    all_ids = [r.get("reward_id") for r in all_rows]
    eligible_ids = [r.get("reward_id") for r in eligible]
    need(len(set(all_ids)) == len(all_ids) and len(set(eligible_ids)) == len(eligible_ids), "DUPLICATE_REWARD_RECORD")
    out["episodes"] = []
    for rec in all_rows:
        audit = account(rec)
        out["episodes"].append(audit)
        copy, pin = reader.read(ROOT + "/execution-rewards/" + audit["reward_id"] + ".json", 256 * 1024)
        audit["immutable_file_pin"] = {k: pin[k] for k in ("path", "bytes", "sha256")}
        audit["immutable_copy_content_equal"] = canonical(copy) == canonical(rec)
        audit["period_id_matches_observed_period"] = rec.get("period_id") == period.get("period_id")
    mapping = {r["reward_id"]: r for r in all_rows}
    same_sync = status.get("reward_sync_at_ms") == rewards.get("at_ms")
    counts = {"execution_rewards": len(all_rows), "eligible_rewards": len(eligible),
              "eligible_ids_are_exact_content_subset": all(r.get("reward_id") in mapping and
                  canonical(r) == canonical(mapping[r["reward_id"]]) for r in eligible),
              "eligible_array_equals_declared_eligible_execution_set": sorted(eligible_ids) ==
                  sorted(r["reward_id"] for r in all_rows if r.get("learning_eligible") is True),
              "control_and_reward_same_declared_sync_ms": same_sync,
              "counts_agree_at_same_declared_sync": (status.get("active_execution_reward_count") == len(all_rows) and
                  status.get("active_pnl_reward_count") == len(eligible)) if same_sync else None,
              "historical_count_independently_queried": False}
    out["counts"] = counts
    out["internal_checks_pass"] = (counts["eligible_ids_are_exact_content_subset"] and
        counts["eligible_array_equals_declared_eligible_execution_set"] and
        all(r["all_internal_checks_pass"] and r["immutable_copy_content_equal"] and
            r["period_id_matches_observed_period"] for r in out["episodes"]))
    out["data_observation_complete"] = True


def main():
    if sys.flags.optimize != 0:
        raise RuntimeError("PYTHON_OPTIMIZE_FORBIDDEN")
    reader = Reader()
    result = {"schema": "hepta.reward-materialized-readonly-observation.v1", "data_observation_complete": False,
              "atomic_cross_file_snapshot": False, "no_original_source_function_executed": True,
              "original_DB_WAL_OMS_request_prefix_opened": False,
              "models_loaded": 0, "forward_calls": 0, "training_calls": 0,
              "actor_or_trading_authority": False, "error": None}
    code = 0
    try:
        run(reader, result)
    except BaseException as exc:
        result["error"] = type(exc).__name__ + ":" + str(exc)
        code = 1
    finally:
        result["read_files"] = reader.records
        result["total_data_bytes_read"] = reader.total
        result["end_independent_version_checks"] = reader.finish()
        result["all_independent_versions_stable"] = all(x["same_independent_version"] for x in result["end_independent_version_checks"])
        result["source_sha256"] = hashlib.sha256(open(__file__, "rb").read()).hexdigest()
        result["python"] = {"version": sys.version, "executable": sys.executable, "flags": str(sys.flags)}
        result["prefix_self_CPU_seconds"] = resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime
        result["prefix_entry_wall_seconds"] = time.monotonic() - ENTRY
        print(json.dumps(result, ensure_ascii=True, sort_keys=True, allow_nan=False), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
