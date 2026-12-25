"""Retain every implied policy change, including changes between safe actions.

Input is the new compiler's complete per-state winning half-line. This module
never reads an old inverse answer, evaluates a head, computes a value, chooses
a candidate or expands a full319-vector for every policy cell.
"""
import struct
from planning_contracts import need, MAX_RANK

MAGIC = b"S147POL1"
MAX_BYTES = 524288


class PolicySwitchStructure:
    def __init__(self, problem, work):
        self.problem, self.work = problem, work
        self.next_state = 0
        self.initial = {f.coordinate: [] for f in problem.families if f.geometric is not None}
        self.changes = {coordinate: [] for coordinate in self.initial}

    def observe_state(self, record):
        state = record["state"]
        need(state == self.next_state and 0 <= state < 319,
             "one complete state observation in original order")
        need([r["coordinate"] for r in record["families"]] == list(self.initial),
             "every original nonempty family is present in canonical order")
        for result in record["families"]:
            self.work.check()
            coordinate = result["coordinate"]
            family = self.problem.families[coordinate]
            domain = family.geometric
            row = record["shared_rows"][coordinate // 49]
            target, other = row["target"], row["fixed_winner"]
            winning = result["target_winning_interval"]
            need(result["original_domain"] == [domain.lower, domain.upper],
                 "policy segmentation uses the complete original family")
            if winning is None:
                need(other is not None, "some fixed competitor wins when target never does")
                initial, change = other, None
            else:
                lo, hi = winning
                need(domain.lower <= lo <= hi <= domain.upper and
                     (lo == domain.lower or hi == domain.upper),
                     "a single winning half-line, not an unexplained middle segment")
                if lo == domain.lower:
                    initial = target
                    change = None if hi == domain.upper else (hi + 1, state, target, other)
                else:
                    initial, change = other, (lo, state, other, target)
            need(type(initial) is int and record["mask"] & (1 << initial),
                 "initial action is original-mask legal")
            self.initial[coordinate].append(initial)
            self.work.hit("policy_state_family_records_observed")
            if change is not None:
                rank, original_state, before, after = change
                need(domain.lower < rank <= domain.upper and original_state == state and
                     type(before) is int and type(after) is int and before != after and
                     record["mask"] & (1 << before) and record["mask"] & (1 << after),
                     "one legal nontrivial change at a representable domain boundary")
                self.changes[coordinate].append(change)
                self.work.hit("policy_switch_records_retained")
        self.next_state += 1

    def complete(self):
        need(self.next_state == 319 and all(len(v) == 319 for v in self.initial.values()),
             "do not call a partial state prefix a complete policy partition")
        raw = bytearray(MAGIC + struct.pack("<HHI", 1, 147, 319))
        summaries = []
        for family in self.problem.families:
            coordinate, domain = family.coordinate, family.geometric
            if domain is None:
                raw.extend(struct.pack("<HBBIII", coordinate, 0, 0, 0, 0, 0))
                summaries.append({"coordinate": coordinate,
                    "status": "ORIGINAL_GEOMETRIC_EMPTY_NO_POLICY_QUERY"})
                continue
            changes = sorted(self.changes[coordinate], key=lambda x: (x[0], x[1]))
            need(len(changes) <= 319 and len({c[1] for c in changes}) == len(changes),
                 "each state changes at most once in this independent family")
            boundaries = sorted({c[0] for c in changes})
            raw.extend(struct.pack("<HBBIII", coordinate, 1, 0,
                                   domain.lower, domain.upper, len(changes)))
            raw.extend(bytes(self.initial[coordinate]))
            for rank, state, before, after in changes:
                raw.extend(struct.pack("<IHBB", rank, state, before, after))
            self.work.hit("policy_families_completed")
            self.work.hit("policy_atomic_boundary_groups", len(boundaries))
            summaries.append({"coordinate": coordinate, "original_domain": [domain.lower, domain.upper],
                "complete_states": 319, "switching_states": len(changes),
                "atomic_boundary_groups": len(boundaries), "policy_cells": len(boundaries) + 1,
                "all_changes_retained_including_safe_to_safe": True,
                "boundaries_are_not_selected_parameter_candidates": True,
                "policy_vector_representatives_evaluated": 0,
                "value_DP_calls": 0})
        need(len(raw) <= MAX_BYTES, "complete lossless policy structure byte cap")
        decoded = decode_structure(bytes(raw))
        for record in decoded:
            coordinate = record["coordinate"]
            family = self.problem.families[coordinate]
            if family.geometric is None:
                need(record["empty"] is True, "original empty family round trip")
            else:
                need(record["empty"] is False and record["domain"] ==
                     [family.geometric.lower, family.geometric.upper] and
                     record["initial"] == self.initial[coordinate] and record["changes"] ==
                     sorted(self.changes[coordinate], key=lambda x: (x[0], x[1])),
                     "all original policy actions and switch words round trip")
            self.work.hit("policy_codec_family_roundtrips")
        return bytes(raw), {"schema": "hepta.shared147.policy-switch-structure.v1",
            "numeric_semantics": "qualified literal sequential RN64 Q with original saved H and fixed terminals",
            "families": summaries, "input_parent_is_common563a_not_e6": True,
            "cell_order": "increasing rank; all changes at one rank apply atomically",
            "full319_policies_reconstructible_from_initial_and_changes": True,
            "original_BLAS_all_family_equivalence_claimed": False,
            "new_weights_or_checkpoint_or_value_selected": False}


def decode_structure(raw):
    """Byte-only inverse format for retained output, not a head/DP evaluator."""
    need(type(raw) is bytes and 16 <= len(raw) <= MAX_BYTES and raw[:8] == MAGIC,
         "bounded exact policy format")
    version, families, states = struct.unpack_from("<HHI", raw, 8)
    need((version, families, states) == (1, 147, 319), "fixed policy schema axes")
    position, output = 16, []
    for coordinate in range(147):
        need(position + 16 <= len(raw), "complete family header")
        index, active, reserved, lo, hi, count = struct.unpack_from("<HBBIII", raw, position)
        position += 16
        need(index == coordinate and active in (0, 1) and reserved == 0, "canonical family header")
        if not active:
            need((lo, hi, count) == (0, 0, 0), "empty-family canonical encoding")
            output.append({"coordinate": coordinate, "empty": True})
            continue
        need(0 <= lo <= hi <= MAX_RANK and count <= 319 and position + 319 + 8 * count <= len(raw),
             "complete original domain, initial policy and changes")
        initial = raw[position:position+319]
        position += 319
        need(all(a < 6 for a in initial), "six-action initial policy")
        changes = []
        for _ in range(count):
            change = struct.unpack_from("<IHBB", raw, position)
            position += 8
            rank, state, before, after = change
            need(lo < rank <= hi and state < 319 and before < 6 and after < 6 and
                 before != after and initial[state] == before, "valid single-switch record")
            changes.append(change)
        need(changes == sorted(changes, key=lambda x: (x[0], x[1])) and
             len({c[1] for c in changes}) == count, "canonical atomic switch order")
        output.append({"coordinate": coordinate, "empty": False,
                       "domain": [lo, hi], "initial": list(initial), "changes": changes})
    need(position == len(raw), "no omitted or appended policy bytes")
    return output
