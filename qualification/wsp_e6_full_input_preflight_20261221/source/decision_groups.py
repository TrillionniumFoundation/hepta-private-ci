"""Exact saved-input grouping; no model, floating arithmetic, or optimization."""
import hashlib
import struct


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def decision_key(hidden48, mask, terminal_scores):
    require(type(hidden48) is bytes and len(hidden48) == 384, "48 original F64 words")
    require(type(mask) is list and len(mask) == 6 and all(type(v) is bool for v in mask)
            and any(mask), "complete six-action legal mask")
    require(type(terminal_scores) is bytes and len(terminal_scores) == 16,
            "two original terminal F64 words")
    words = struct.unpack("<48Q", hidden48)
    require(all((w & 0x7fffffffffffffff) <= 0x3ff0000000000000 for w in words),
            "same-call tanh words in [-1,1], no canonicalization")
    require(all(w & 0x7ff0000000000000 != 0x7ff0000000000000
                for w in struct.unpack("<2Q", terminal_scores)), "finite terminal scores")
    return hidden48 + bytes(mask) + terminal_scores


def group_closure(records, keys):
    require(len(records) == len(keys), "same complete ordered state axis")
    groups = {}
    for i, key in enumerate(keys):
        groups.setdefault(key, []).append(i)  # Full bytes, never digest-only equality.
    conflicts, closures, baseline_conflicts, current_conflicts, protected_conflicts = [], [], [], [], []
    extra, reverted, selected_groups = 0, 0, 0
    for key, members in groups.items():
        rows = [records[i] for i in members]
        old = {r["old_action"] for r in rows}
        current = {r["e6_action"] for r in rows}
        target = {r["target"] for r in rows}
        identity = hashlib.sha256(key).hexdigest()
        base = {"group_sha256": identity, "members": [[r["case_id"], r["state"]] for r in rows]}
        if len(old) != 1:
            baseline_conflicts.append(dict(base, actions=sorted(old)))
        if len(current) != 1:
            current_conflicts.append(dict(base, actions=sorted(current)))
        if len(target) != 1:
            conflicts.append(dict(base, targets=sorted(target),
                                  witness=[rows[0], next(r for r in rows if r["target"] != rows[0]["target"])]))
        if not any(r["unsafe"] for r in rows):
            continue
        selected_groups += 1
        if len(old) != 1 or len(current) != 1:
            continue
        action = next(iter(old))
        changed = [r for r in rows if r["e6_action"] != action]
        additional = [r for r in changed if not r["unsafe"]]
        extra += len(additional)
        reverted += len(changed)
        closures.append(dict(base, target=action, action_reversions=len(changed),
                             additional_reversions=len(additional),
                             additional_members=[[r["case_id"], r["state"]] for r in additional]))
        for r in rows:
            if action not in r["required_allowed"]:
                protected_conflicts.append(dict(group_sha256=identity, row=r, closure_action=action))
    return dict(groups=len(groups), same_input_target_conflicts=conflicts,
                baseline_same_input_action_conflicts=baseline_conflicts,
                e6_same_input_action_conflicts=current_conflicts,
                unsafe_touched_groups=selected_groups, closure=closures,
                closure_action_reversions=reverted, extra_action_reversions=extra,
                original_contract_conflicts=protected_conflicts,
                closure_is_valid=not (baseline_conflicts or current_conflicts or protected_conflicts),
                parameter_feasibility_proved=False)
