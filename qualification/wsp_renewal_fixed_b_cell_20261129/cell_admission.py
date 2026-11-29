"""Pure two-job admission; continuation never replays an attempted parent."""
import hashlib
import json
import math

FITS = (11, 23, 37, 53, 71)
MAX_JOBS, JOB_CPU, JOB_WALL = 2, 480.0, 540.0
PARENT_CPU, PARENT_CPU_HARD, PARENT_WALL = 120.0, 125, 135.0
SAVE_CPU_RESERVE, SAVE_WALL_RESERVE = 5.0, 15.0
FILE_CAP = 32 << 20


def checked_json(raw, sha256):
    if len(raw) > FILE_CAP or hashlib.sha256(raw).hexdigest() != sha256:
        raise ValueError("prior immutable receipt bytes differ")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate prior JSON key")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError("nonfinite prior JSON constant")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def initial_or_continued(job_index, study_identity, previous=None):
    if type(job_index) is not int:
        raise ValueError("exact integer job index required")
    if job_index == 1:
        if previous is not None:
            raise ValueError("first job cannot have prior input")
        return list(FITS)
    if job_index != MAX_JOBS or previous is None:
        raise ValueError("only the declared second job may continue")
    receipt = checked_json(previous["receipt_bytes"], previous["receipt_sha256"])
    ledger = checked_json(previous["ledger_bytes"], previous["ledger_sha256"])
    if (receipt["job_index"] != 1 or receipt["study_identity"] != study_identity
            or receipt["completion"] != "NORMAL_COMPLETION"
            or receipt["preflight_qualified"] is not True
            or receipt["full_six_score_bit_parity_passes"] != 160
            or receipt["fixed_b_exact_DPs_completed"] != 160
            or receipt["attempt_ledger_sha256"] != previous["ledger_sha256"]
            or ledger["study_identity"] != study_identity or ledger["job_index"] != 1):
        raise ValueError("prior job is not a qualified normally completed continuation source")
    rows = ledger["parents"]
    if [row["fit"] for row in rows] != list(FITS):
        raise ValueError("complete fixed-order prior ledger required")
    eligible, budget_suffix = [], False
    for row in rows:
        if row["state"] == "NOT_RUN":
            if row["reason"] != "BUDGET_BEFORE_START" or row["attempt_started"] is not False:
                raise ValueError("only definite budget-before-start parents may continue")
            budget_suffix = True
            eligible.append(row["fit"])
        else:
            if (budget_suffix or row["attempt_started"] is not True
                    or row["state"] not in ("FINISHED", "FAILED", "UNKNOWN")
                    or row.get("child_reaped") is not True or row.get("cleanup_certain") is not True):
                raise ValueError("prior attempted-prefix ownership or completion is unconfirmed")
    if not eligible:
        raise ValueError("no unattempted budget suffix; no second job allowed")
    return eligible


def may_start_parent(cpu_used, wall_used):
    if (not math.isfinite(cpu_used) or not math.isfinite(wall_used)
            or cpu_used < 0 or wall_used < 0):
        raise ValueError("finite nonnegative whole-job costs required")
    return (cpu_used + PARENT_CPU_HARD + SAVE_CPU_RESERVE <= JOB_CPU
        and wall_used + PARENT_WALL + SAVE_WALL_RESERVE <= JOB_WALL)


def require_all_preflight(records, work):
    if ([row["fit"] for row in records] != list(FITS)
            or any(row.get("full_six_score_bit_parity") is not True
                or row.get("exact_optimal_policy_rebuilt") is not True
                or len(row.get("records", [])) != 32 for row in records)
            or work.get("full_six_score_bit_parity_passes") != 160
            or work.get("fixed_b_exact_DPs_completed") != 160):
        raise ValueError("all160 source/numeric/Bellman preflights must complete before any optimizer")
