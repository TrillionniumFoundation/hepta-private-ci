"""One full arithmetic H36 policy point; no controller or owner is called."""
from four_modal_joint_v1 import four_contract as old
from h36_p256_full_graph_v1 import numeric
from h36_p256_full_graph_v1.policy import version
from .binding import admit_weights
from .common import Meter, S, T, canonical, digest, ceildiv, need
from .contract import PointEvidence, MAX_POINTS, _issue, require_family
from .terminals import terminal_masks, compile_terminals


def _pair(value):
    return [value.lo, value.hi]


def _numeric_document(nodes, values, scope, m):
    rows = []
    m.p["numeric_record_prefix"] = rows
    for node, value in zip(nodes, values):
        actions = [[a.label, a.child, a.fee_ticks, _pair(a.fee),
                    _pair(a.raw_lower), _pair(a.raw_upper), _pair(a.value),
                    a.child_version, a.wait_slots] for a in value.actions]
        rows.append([node.index, _pair(value.value), value.selected,
                     value.policy_raw.decode("ascii"), value.policy_version, actions])
    tables = m.p["tables"]
    table = lambda source: [[_pair(power), _pair(total)] for power, total in source]
    return dict(schema="hepta.h36-weight-numeric-point.v1", point_digest=scope,
        rows=rows, minus=table(tables.minus), plus=table(tables.plus),
        raw_action_intervals_preserved=True, execution_permission="DENY_ALL")


def _path(family, nodes, values, m):
    binding = family.binding
    p, tail = binding.progress, binding.tail_mode
    rows = []
    m.p["complete_path_prefix"] = rows
    for slot in range(binding.slot, 36):
        def one():
            nonlocal p, tail
            node = nodes[family.ids[p]]
            value = values[node.index]
            label = "wait" if tail else value.actions[value.selected].label
            if label == "TAIL":
                label = "wait"
            legal = old.ndu_legal_actions(slot, p, old.FULL_PHYSICAL_COST, tail)
            choices = [after for action, after in legal if action == label]
            need(len(choices) == 1, "COMPLETE_DECLARED_POLICY_LEGALITY")
            after = choices[0]
            if label == "wait":
                fee = node.wait_ticks
            else:
                action = value.actions[value.selected]
                need(action.child == family.ids[after]
                     and action.child_version == values[action.child].policy_version,
                     "MATCHED_COMPLETE_CHILD_POLICY")
                fee = action.fee_ticks
            row = (slot, p, label, after, fee, old.NEXT_COST[label])
            rows.append(row)
            p, tail = after, label == "wait"
            return row
        m.step("path_slot", 2048, one)
    need(len(rows) == 36-binding.slot, "ALL_REMAINING_REAL_SLOTS")
    return tuple(rows), nodes[family.ids[p]].terminal_ticks


def evaluate_point(family, weights, *, expected_family_digest, work, trace):
    m = Meter(work, trace, (family, weights, expected_family_digest))
    try:
        def check():
            require_family(family, work)
            digest(expected_family_digest)
            need(family.digest == expected_family_digest, "EXPECTED_FAMILY")
            need(family.journal.point_attempts < MAX_POINTS, "POINT_ATTEMPT_CAP")
            family.journal.point_attempts += 1
            return family.journal.point_attempts
        number = m.step("family_check", 128, check)
        prefix = "point."+str(number)+"."
        m.p["point_attempt_number"] = number
        before = work._before()
        integers, denominator = m.step("weights", 512, lambda:
            admit_weights(family.binding, weights, m))
        masks = terminal_masks(family, integers, denominator, m)
        nodes, ticks = compile_terminals(family, masks, m)
        terminal = dict(schema="hepta.h36-weight-terminal-point.v1",
            family_digest=family.digest, binding_digest=family.binding.digest,
            evidence_kind=family.binding.evidence_kind, point_attempt=number,
            weights=[[w.numerator, w.denominator] for w in weights],
            common_denominator=denominator, integer_weights=integers,
            masks=masks, ordered_terminal_ticks=ticks,
            raw_rule="(base_terminal_ticks*mask_den-mask_extra_num)/(T*mask_den)",
            tick_rule="base_terminal_ticks-ceil(mask_extra_num/mask_den)",
            raw_and_tick_box=[-4, 0], ticks_per_unit=T,
            model="same fixed original deterministic successful service graph",
            source_generation_is_external_claim=True,
            actual_owner_admission=None, physical_bank_cost=None)
        terminal_raw, point_digest = family.journal.record(
            prefix+"terminal.json", terminal, 262144, m)
        values = numeric.sweep(nodes, point_digest, m)
        index = family.ids[family.binding.progress]
        def current():
            if family.binding.tail_mode:
                action = numeric.tail(nodes[index], family.binding.slot, m.p["tables"], m)
                raw, key = version(nodes[index], (action,), 0, point_digest,
                                   m, slot=family.binding.slot)
                return action.value, raw, key
            value = values[index]
            return value.value, value.policy_raw, value.policy_version
        tick_value, current_raw, current_version = m.step("current", 64, current)
        path, terminal_ticks = _path(family, nodes, values, m)
        remaining = 36-family.binding.slot
        cn_hi = m.p["tables"].minus[remaining][0].hi
        need(0 <= cn_hi <= S, "OUTWARD_CONTRACTION_POWER")
        raw_upper = min(0, tick_value.hi + ceildiv(cn_hi, T))
        need(tick_value.lo <= raw_upper <= 0, "ORDERED_RAW_POINT_INTERVAL")
        numeric_raw, numeric_digest = family.journal.build_record(
            prefix+"numeric.json", lambda: _numeric_document(
                nodes, values, point_digest, m), 12 << 20, m)
        def result_document():
            return dict(schema="hepta.h36-weight-point-result.v1",
                family_digest=family.digest, point_digest=point_digest,
                numeric_digest=numeric_digest, binding_digest=family.binding.digest,
                weights=[[w.numerator, w.denominator] for w in weights],
                tick_value=_pair(tick_value), raw_lower_units=tick_value.lo,
                raw_upper_units=raw_upper, cn_upper_units=cn_hi,
                denominator_bits=256, terminal_rounding_denominator=T,
                current_node=index, actual_slot=family.binding.slot,
                current_policy_raw=current_raw.decode("ascii"),
                current_policy_digest=current_version, complete_path=path,
                final_terminal_ticks=terminal_ticks, all_nodes=len(values),
                service_actions=m.p["service_actions"], tail_actions=m.p["tail_actions"],
                entry_units_before=trace["entry_units_before"],
                work_before=trace["work_before"], work_after=work.snapshot(),
                work_snapshot_stage="inside result encoding before hash/final return",
                originals_before_result=family.journal.snapshot(),
                source_authenticity=None, actual_owner_admission=None,
                physical_bank_cost=None, natural_calibration_error=None,
                execution_permission="DENY_ALL")
        result_raw, unused_key = family.journal.build_record(
            prefix+"result.json", result_document, 262144, m)
        def finish():
            need(work._before() == before, "NO_UNDECLARED_ORIGINAL_NUMERIC_CALLS")
            out = _issue(PointEvidence, family=family, point_digest=point_digest,
                weights=weights, common_denominator=denominator,
                integer_weights=integers, tick_value=tick_value,
                cn_upper_units=cn_hi, raw_upper_units=raw_upper,
                complete_policy=tuple((v.index, v.selected, v.policy_raw,
                                       v.policy_version) for v in values),
                current_path=path, terminal_record=terminal_raw,
                numeric_record=numeric_raw, result_record=result_raw,
                originals=family.journal.snapshot(), work_snapshot=work.snapshot())
            trace["provisional"] = out
            return out
        out = m.step("point_return", 32768, finish)
        trace["returned"] = True
        return out
    except BaseException as error:
        m.failed(error)
        raise
