"""Whole DAG policy versions and the current complete declared-model path."""
from dataclasses import asdict
from four_modal_joint_v1 import four_contract as old
from h36_p256_fixed_family_v1.selection import encode, sha, need
from h36_p256_fixed_family_v1.policy import FrozenStep, FrozenPolicy, validate
from h36_p256_fixed_family_v1.common import begin

MAX_POLICY_ROW = 512
MAX_POLICY_BYTES = 2*1024*1024
MAX_PATH_BYTES = 32768


def version(node, actions, selected, scope_digest, m, *, slot):
    def make():
        action = actions[selected] if selected is not None else None
        row = dict(scope=scope_digest, node=node.index, slot=slot,
            progress=node.progress, action=action.label if action else "TERMINAL",
            child=action.child if action else None,
            child_version=action.child_version if action else None,
            tail_slots=action.wait_slots if action else 0)
        raw = encode(row, MAX_POLICY_ROW)
        return raw, sha(raw)
    return m.step("policy_node", 2*MAX_POLICY_ROW, make)


def whole_policy(values, scope_digest, m):
    def record():
        rows = [b'{"record":' + v.policy_raw + b',"sha256":"'
                + v.policy_version.encode("ascii") + b'"}' for v in values]
        raw = (b'{"execution_permission":"DENY_ALL",'
            + b'"graph_success_model_only":true,"nodes":[' + b",".join(rows)
            + b'],"schema":"hepta.h36-is-full-graph-lower-policy.v1",'
            + b'"scope_digest":"' + scope_digest.encode("ascii")
            + b'","tail_rule":"WAIT at each actual slot until slot 36"}')
        need(len(raw) <= MAX_POLICY_BYTES, "WHOLE_POLICY_CAP")
        m.p["whole_policy_raw"], m.p["whole_policy_digest"] = raw, sha(raw)
        return raw
    return m.step("policy_bytes", 2*MAX_POLICY_BYTES + 128*len(values), record)

def current_path(nodes, values, ids, view, quality_digest, snapshot_digest, m):
    p = tuple(view["progress"])
    tail_mode = view["tail_mode"]
    start, rows = view["slot"], []
    m.p["path_steps"] = rows
    for slot in range(start, 36):
        def one():
            nonlocal p, tail_mode
            node, value = nodes[ids[p]], values[ids[p]]
            label = "wait" if tail_mode else value.actions[value.selected].label
            if label == "TAIL":
                label = "wait"
            legal = old.ndu_legal_actions(slot, p, old.FULL_PHYSICAL_COST, tail_mode)
            choices = [after for action, after in legal if action == label]
            need(len(choices) == 1, "LOWER_POLICY_DECLARED_LEGAL_PATH")
            after = choices[0]
            row = FrozenStep(slot, p, label, after, label == "wait",
                             old.slot_fee(p, label), old.NEXT_COST[label])
            if label != "wait":
                edge = value.actions[value.selected]
                need(edge.child == ids[after]
                     and edge.child_version == values[edge.child].policy_version,
                     "COMPLETE_CHILD_POLICY_VERSION")
            rows.append(row)
            p, tail_mode = after, label == "wait"
            return row
        m.step("path_slot", 32, one)
    policy = FrozenPolicy(start, tuple(view["progress"]), view["tail_mode"],
        tuple(rows), -nodes[ids[p]].terminal_ticks, view["run"]["objective"],
        quality_digest, snapshot_digest, m.p["whole_policy_digest"])
    local = {}
    m.p["path_validation"] = local
    begin(m.work, local, (policy,))
    validate(policy, m.work, local)

    def record():
        return encode(dict(schema="hepta.h36-is-full-graph-current-path.v1",
            purpose="OFFLINE_REPLAY_SUPERVISION_ONLY", policy=asdict(policy),
            policy_origin="new immutable full DAG lower policy",
            owner_plan_endpoints_used=False, execution_permission="DENY_ALL"),
            MAX_PATH_BYTES)
    raw = m.step("path_record", MAX_PATH_BYTES, record)
    m.p["current_policy"], m.p["current_policy_raw"] = policy, raw
    return policy, raw
