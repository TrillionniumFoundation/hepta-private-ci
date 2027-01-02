"""Strict independent reader-plan admission, separate from producer plan claims."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_contract_types import ParsedUpdateTask
from common_dyadic_heat_v1.heat_contract_decode import _load, _keys, _literal, _integer, _rat
from common_dyadic_heat_v1.heat_independent_budget import require_budget
from .origin_rational_exp import MAX_EXP_BITS, qcmp

PLAN_SCHEMA = "hepta.heat-gate-origin-reader-plan.v1"
MAX_PLAN_BYTES = 4096


def decode_reader_plan(raw, task, budget):
    b = require_budget(budget)
    b.require(type(task) is ParsedUpdateTask, "origin_task_type", "task", "decoded actual bytes")
    b.require(b.temporary_bits <= task.limits.gate_temporary_bits and
              b.work_limit <= task.limits.gate_work_units,
              "origin_task_budget", "budget", "respect task gate budgets")
    obj, digest = _load(raw, min(MAX_PLAN_BYTES, task.limits.document_bytes))
    _keys(obj, ("schema", "exp_bits", "max_joint_tv"), "reader_plan")
    _literal(obj["schema"], PLAN_SCHEMA, "reader_plan.schema")
    bits = _integer(obj["exp_bits"], "reader_plan.exp_bits", 1, MAX_EXP_BITS)
    threshold = _rat(obj["max_joint_tv"], "reader_plan.max_joint_tv", task.limits.input_bits)
    b.require(qcmp(threshold, Fraction(0), b) > 0 and
              qcmp(threshold, Fraction(1), b) <= 0,
              "origin_tv_budget", "max_joint_tv", "positive and at most one")
    width = b.ratio(1, b.power_two(bits))
    b.require(qcmp(width, task.exponential_width, b) <= 0,
              "origin_plan_precision", "exp_bits", "exp width exceeds task requirement")
    return {"schema": PLAN_SCHEMA, "exp_bits": bits, "max_joint_tv": threshold,
            "exp_width": width, "actual_reader_plan_sha256": digest,
            "reader_plan_bytes": len(raw), "producer_precision_plan_verified": False}
