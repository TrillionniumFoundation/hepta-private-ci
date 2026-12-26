"""Frozen finite roster. No data selection, parameter search or adaptive cases."""
from wire import Q, MAX_WORD, BIRTH, ADVANCE, READ, INVALID, SHORT_OUTPUT
from wire import FULL, TRANSITION, COUNTER, encode, words, bind_frame

EXPECTED = {"history": 152, "arithmetic": 8, "long_output": 4,
            "native_rejections": 56, "native_total": 220, "host_rejections": 6}


def chain_plan():
    injections = {
        1: [2, 1] + [0] * 14, 2: [-2, -1] + [0] * 14,
        3: [Q // 4] * 16, 4: [-Q // 4] * 16,
        5: [Q // 4, -Q // 4] * 8, 6: [0] * 16,
        7: [1, 0] * 8, 8: [-1, 0] * 8,
    }
    for version in range(1, 9):
        yield {"id": f"chain-v{version}-birth", "op": BIRTH, "b": 0, "g": 0,
               "snapshot": f"v{version}_birth"}
        yield {"id": f"chain-v{version}-fresh-read", "op": READ, "b": 0, "g": Q // 2}
        for tick, b in enumerate(injections[version], 1):
            yield {"id": f"chain-v{version}-tick-{tick:02}", "op": ADVANCE, "b": b, "g": 0,
                   "snapshot": f"v{version}_{tick}"}
        yield {"id": f"chain-v{version}-end-read", "op": READ, "b": 0,
               "g": Q if version % 2 else -Q}


def arithmetic_plan(actual_one_tick_state):
    from wire import pack
    for index, e in enumerate((-Q - 2, -Q, -2, -1, 1, 2, Q, Q + 2)):
        state = words(actual_one_tick_state)
        state[13] = e
        g = Q if abs(e) >= Q else (Q // 2 if abs(e) == 1 else 3 * Q // 4)
        yield {"id": f"arithmetic-{index:02}", "state": pack(state), "op": READ, "b": 0, "g": g,
               "history_claim": False}


def rejection_plan(states):
    # id, actual snapshot, opcode, literal word changes, expected status.
    rows = [
        ("short_input", "v1_1", READ, {}, INVALID),
        ("long_input", "v1_1", READ, {}, INVALID),
        ("workspace_one", "v1_1", READ, {}, INVALID),
        ("short_output", "v1_1", READ, {}, SHORT_OUTPUT),
        ("header_magic", "v1_1", READ, {0: 0}, INVALID),
        ("header_version", "v1_1", READ, {1: 2}, INVALID),
        ("header_slots", "v1_1", READ, {3: 7}, INVALID),
        ("header_fraction", "v1_1", READ, {6: 23}, INVALID),
        ("context_zero", "v1_1", READ, {12: 0, 13: 0, 14: 0, 15: 0}, INVALID),
        ("source_zero", "v1_1", READ, {20: 0, 21: 0, 22: 0, 23: 0}, INVALID),
        ("state_magic", "v1_1", READ, {32: 0}, INVALID),
        ("state_version", "v1_1", READ, {33: 2}, INVALID),
        ("state_profile", "v1_1", READ, {34: 2}, INVALID),
        ("tick_high", "v1_1", READ, {35: 129}, INVALID),
        ("revision_high", "v1_1", READ, {36: 137}, INVALID),
        ("version_high", "v1_1", READ, {37: 9}, INVALID),
        ("kept_high", "v1_1", READ, {38: 8}, INVALID),
        ("retired_high", "v1_1", READ, {39: 8}, INVALID),
        ("kept_mismatch", "v2_birth", READ, {38: 0}, INVALID),
        ("revision_formula", "v1_1", READ, {36: 1}, INVALID),
        ("oldest_birth", "v2_birth", READ, {49: 1}, INVALID),
        ("neighbor_birth", "v2_birth", READ, {41: 17}, INVALID),
        ("retired_sentinel", "v2_birth", READ, {50: MAX_WORD}, INVALID),
        ("retired_age", "v2_birth", READ, {51: 1}, INVALID),
        ("retired_count", "v2_birth", READ, {52: 0}, INVALID),
        ("active_retire", "v1_1", READ, {42: 0}, INVALID),
        ("active_age", "v1_1", READ, {43: 1}, INVALID),
        ("active_count", "v1_1", READ, {44: 17}, INVALID),
        ("slot_version", "v1_1", READ, {40: 0}, INVALID),
        ("slot_kind", "v1_1", READ, {46: 2}, INVALID),
        ("slot_reserved", "v1_1", READ, {47: 1}, INVALID),
        ("unused_slot", "v1_1", READ, {48: 1}, INVALID),
        ("e_high", "v1_1", READ, {45: Q + 3}, INVALID),
        ("zero_count_e", "v1_birth", READ, {45: 1}, INVALID),
        ("control_reserved", "v1_1", READ, {27: 1}, INVALID),
        ("b_high", "v1_1", ADVANCE, {28: Q // 4 + 1}, INVALID),
        ("g_high", "v1_1", READ, {29: Q + 1}, INVALID),
        ("same_tick_birth", "v1_birth", BIRTH, {}, TRANSITION),
        ("full_slots_birth", "v8_1", BIRTH, {}, FULL),
        ("active_step_limit", "v1_16", ADVANCE, {}, COUNTER),
        ("expected_revision", "v1_1", READ, {25: 1}, TRANSITION),
        ("wrong_target", "v1_1", READ, {26: 2}, TRANSITION),
        ("opcode_zero", "v1_1", READ, {24: 0}, INVALID),
        ("target_ten", "v1_1", READ, {26: 10}, INVALID),
        ("birth_b_nonzero", "v1_1", BIRTH, {28: 1}, TRANSITION),
        ("birth_g_nonzero", "v1_1", BIRTH, {29: 1}, TRANSITION),
        ("advance_g_nonzero", "v1_1", ADVANCE, {29: 1}, TRANSITION),
        ("read_b_nonzero", "v1_1", READ, {28: 1}, TRANSITION),
        ("genesis_read", "genesis", READ, {}, TRANSITION),
        ("genesis_advance", "genesis", ADVANCE, {}, TRANSITION),
        ("e_i64_min", "v1_1", READ, {45: -(1 << 63)}, INVALID),
        ("b_i64_min", "v1_1", ADVANCE, {28: -(1 << 63)}, INVALID),
        ("g_i64_min", "v1_1", READ, {29: -(1 << 63)}, INVALID),
        ("reserved_control_tail", "v1_1", READ, {30: 1}, INVALID),
        ("counter_before_full", "v8_16", BIRTH, {}, COUNTER),
        ("total_mismatch", "v2_birth", READ, {39: 0}, INVALID),
    ]
    if len(rows) != EXPECTED["native_rejections"]:
        raise ValueError("frozen refusal roster changed")
    for index, (name, state, operation, replacements, status) in enumerate(rows):
        case_id = f"reject-{index + 1:02}-{name}"
        frame = words(encode(states[state], operation, case_id=case_id))
        for offset, value in replacements.items():
            frame[offset] = value
        if name == "short_input":
            frame = frame[:-1]
        elif name == "long_input":
            frame.append(0)
        yield {
            "id": case_id, "input": bind_frame(frame), "expected_status": status,
            "workspace_length": 1 if name == "workspace_one" else 0,
            "output_capacity": 831 if name == "short_output" else 832,
            "source_snapshot": state,
        }
