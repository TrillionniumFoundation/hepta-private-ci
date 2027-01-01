"""Explicit layout choices for the hosted Linux AArch64 direct producer.

This target-specific plan chooses complete permutations and bounded alignment.
It does not change Core, registers, instructions, effects, or the AAPCS64 ABI.
No x86 plan, executable bytes, native owner, or optimization search is selected.
"""
from __future__ import annotations

from hashlib import sha256
import json

SCHEMA = "hepta.hia.agent.aarch64-machine-plan.v1"
TARGET = "aarch64-unknown-linux-gnu"
LAYOUT_SCHEMA = "hepta.hia.aarch64-machine-layout.v1"
ALIGNMENTS = frozenset({4, 16, 32, 64})
MAX_PLAN_BYTES = 1 << 20


class AArch64MachinePlanRejected(ValueError):
    """A supplied choice is outside the exact AArch64 layout contract."""


def require(condition, message):
    if not condition:
        raise AArch64MachinePlanRejected("E_HIA_AARCH64_MACHINE_PLAN: " + message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _permutation(order, names, label):
    require(type(order) is list and len(order) == len(names)
            and all(type(name) is str for name in order)
            and len(set(order)) == len(order) and set(order) == set(names),
            label + " must name every member exactly once")


def validate_plan(checked, plan):
    """Return one bounded detached snapshot after checking all of its fields."""
    from .hia_program import HIAProgramRejected, _decode
    require(type(plan) is dict, "plan must be an object")
    try:
        plan, _ = _decode(plan)
    except HIAProgramRejected as error:
        raise AArch64MachinePlanRejected(
            "E_HIA_AARCH64_MACHINE_PLAN: plan requires bounded plain JSON") from error
    require(set(plan) == {"schema", "target", "core_sha256", "function_order",
                          "block_order", "function_alignment"},
            "plan has missing or unknown fields")
    require(type(plan["schema"]) is str and plan["schema"] == SCHEMA,
            "only the independent AArch64 layout schema is admitted")
    require(type(plan["target"]) is str and plan["target"] == TARGET,
            "plan requires the explicit Linux AArch64 target")
    require(type(plan["core_sha256"]) is str and plan["core_sha256"] == checked.sha256,
            "plan belongs to a different Core")
    functions = {fn["name"]: fn for fn in checked.as_dict()["functions"]}
    _permutation(plan["function_order"], functions, "function order")
    orders = plan["block_order"]
    require(type(orders) is dict and set(orders) == set(functions),
            "block order must cover every Core function")
    for name, fn in functions.items():
        _permutation(orders[name], [block["id"] for block in fn["blocks"]],
                     "block order for " + name)
    require(type(plan["function_alignment"]) is int
            and plan["function_alignment"] in ALIGNMENTS,
            "alignment must be one of 4, 16, 32 or 64 bytes")
    raw = canonical(plan)
    require(len(raw) <= MAX_PLAN_BYTES, "plan exceeds the 1 MiB byte bound")
    return plan, raw


def captured_plan(raw, expected_sha256):
    """Read only an immutable, exact canonical plan retained by a machine image."""
    require(type(raw) is bytes and 0 < len(raw) <= MAX_PLAN_BYTES,
            "machine image requires bounded immutable plan bytes")
    require(type(expected_sha256) is str and sha256(raw).hexdigest() == expected_sha256,
            "machine image plan digest differs")
    try:
        plan = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise AArch64MachinePlanRejected(
            "E_HIA_AARCH64_MACHINE_PLAN: malformed captured plan") from error
    require(type(plan) is dict and canonical(plan) == raw,
            "machine image requires its exact canonical plan")
    return plan


def preservation_checks():
    """Finite validation statements, not a backend-refinement proof."""
    return [
        {"choice": "target_and_core", "checked": True,
         "rule": "exact Linux AArch64 target and reverified canonical Core digest"},
        {"choice": "function_and_block_layout", "checked": True,
         "rule": "complete permutations; explicit block transfers; stable symbol identities"},
        {"choice": "function_alignment", "checked": True,
         "rule": "bounded 4/16/32/64 alignment; only A64 NOP padding outside function extents"},
        {"choice": "fixed_width_transfers", "checked": True,
         "rule": "B26 and internal CALL26 checked after padding; external CALL26 remains a linker obligation"},
    ]
