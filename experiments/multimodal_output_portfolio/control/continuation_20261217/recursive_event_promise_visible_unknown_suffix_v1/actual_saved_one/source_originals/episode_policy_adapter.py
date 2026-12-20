"""Fixed-677d episode-column adapter; actual observations precede every next action.
No model, target, entropy source, optimizer, or recursive utility evaluator is called here.
"""
from dataclasses import dataclass, replace
import hashlib

import dyadic64_controller as D

PROFILE = "fixed677d-dyadic64-real-tree-v1"
PLAN_SHA256 = "e120d48fd227a108d1c7f597425738d80a5243380ad476ab058f268e694c91ab"
PLAN_ID = "2822b5d26937267563e28107b0663f3f173c4db52ecab4c45c39061822418214"
CHECKPOINT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR_CHECKPOINT = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
MASK = bytes.fromhex("0000803f" * 4)
FRAME_SCHEMA = "hepta.fixed677d.observable-event.v1"


def need(ok, reason):
    if not ok:
        raise D.Unknown(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def frame(parts):
    need(type(parts) is tuple and all(type(p) is bytes for p in parts), "event_bytes")
    need(sum(len(p) + 8 for p in parts) <= 384 << 10, "bounded_event_frame")
    return D.framed(parts)


def output_word(output):
    # No target-derived quality is part of a public output word.
    need(type(output) is tuple and len(output) == 5, "output_word_shape")
    mode, raw, valid, status, complete = output
    need(type(mode) is int and 0 <= mode < 4 and type(raw) is bytes
         and len(raw) <= 32768 and type(valid) is bool and type(complete) is bool
         and type(status) is str and len(status.encode("utf-8")) <= 256,
         "bounded_actual_output")
    need(not complete or valid, "complete_output_is_valid")
    return frame((b"OUTPUT", bytes([mode]), raw, bytes([valid]),
                  status.encode("utf-8"), bytes([complete])))


def outputs_word(outputs):
    need(type(outputs) is tuple and len(outputs) == 4
         and all(type(v) is tuple and len(v) == 5 and v[0] == i
                 for i, v in enumerate(outputs)), "four_ordered_outputs")
    return frame(tuple(output_word(v) for v in outputs))


@dataclass(frozen=True)
class EpisodeState:
    owner: str
    native: tuple
    phase: str
    h0: bytes
    mask: bytes
    h: bytes
    remaining: int
    public_key: str
    feature_key: str
    event_frame: bytes
    current: tuple
    pending_action: object = None


class EpisodePolicyAdapter:
    def __init__(self, plan_raw, domain):
        need(type(plan_raw) is bytes and len(plan_raw) == 1576511
             and digest(plan_raw) == PLAN_SHA256, "actual_dyadic_plan_bytes")
        plan = D.parse(plan_raw)
        need(plan["controller_id"] == PLAN_ID
             and plan["generator_checkpoint_sha256"] == CHECKPOINT
             and plan["original_floor_checkpoint_sha256"] == FLOOR_CHECKPOINT
             and plan["global_prior"] == ["1", "8"], "fixed_kernel_and_original_floors")
        self.controller = D.EpisodeController(plan, domain)
        self.plan, self.domain = plan, domain
        self.owner = PROFILE + ":" + PLAN_ID + ":" + domain
        self.public_rows = plan["domains"]["public_history"]
        self.feature_rows = plan["domains"]["actor_feature"]
        need(len(self.public_rows) == len(self.feature_rows) == 8
             and set(self.public_rows) == set(self.feature_rows), "same_eight_public_roots")

    def native(self, state):
        need(type(state) is EpisodeState and state.owner == self.owner, "episode_owner")
        native = dict(state.native)
        need(native["plan"] == PLAN_ID and native["domain"] == self.domain
             and native["root"] in self.controller.roots, "persistent_plan_root")
        row = self.controller.roots[native["root"]]
        need(type(native["column"]) is int and 0 <= native["column"] < len(row["columns"])
             and native["column_id"] == row["columns"][native["column"]]["id"],
             "persistent_column")
        return native

    def begin(self, h0, mask, outputs, source_result):
        need(type(h0) is bytes and len(h0) == 64 and mask == MASK, "fixed_root_words")
        if type(source_result) is not tuple or len(source_result) != 3:
            source_result = (-1, 0, 0)
        packed = outputs_word(outputs)
        need(all(v[4] for v in outputs), "complete_fixed_root")
        root = D.public_key(h0, mask)
        native = self.controller.begin(root, *source_result)
        observed = frame((FRAME_SCHEMA.encode(), b"ROOT", h0, mask, b"\x02", packed))
        state = EpisodeState(self.owner, tuple(sorted(native.items())), "READY",
                             h0, mask, h0, 2, root, D.feature_key(h0, 2, mask),
                             observed, outputs)
        self.counts(state, h0, 2, mask, (True,) * 4, tuple(range(5)))
        return state

    def counts(self, state, h, remaining, mask, complete, legal):
        native = self.native(state)
        need(state.phase == "READY" and state.pending_action is None
             and type(h) is bytes and len(h) == 64 and h == state.h
             and remaining == state.remaining and mask == state.mask,
             "ready_actual_state")
        need(type(complete) is tuple and complete == (True,) * 4
             and all(type(v) is bool for v in complete)
             and type(legal) is tuple and legal == tuple(range(5)),
             "fixed_positive_legal_menu")
        need(type(native["stage"]) is int and native["stage"] in (0, 1), "nonterminal_native_stage")
        if native["stage"] == 1:
            need(type(native["first_action"]) is int and 0 <= native["first_action"] < 4,
                 "observed_first_action")
        candidates = [0] if native["stage"] == 0 else [
            1 + 2 * native["first_action"], 2 + 2 * native["first_action"]]
        root = native["root"]
        feature = D.feature_key(h, remaining, mask)
        matches = [i for i in candidates
                   if self.public_rows[root]["observations"][i] == state.public_key
                   and self.feature_rows[root]["observations"][i] == feature]
        need(matches, "actual_public_and_feature_successor")
        row = self.controller.roots[root]
        key = state.public_key if self.domain == "public_history" else feature
        need(all(row["observations"][i] == key for i in matches), "declared_action_information")
        column = row["columns"][native["column"]]
        counts = tuple(column["counts"][matches[0]])
        need(all(tuple(column["counts"][i]) == counts for i in matches), "public_alias_counts")
        need(len(counts) == 5 and all(type(k) is int and 1 <= k <= 10 for k in counts)
             and sum(counts) == 16
             and all(2 * counts[a] + counts[b] <= 22
                     for a in range(5) for b in range(5) if a != b), "exact_D16_P50_counts")
        return counts

    def act(self, state, h, remaining, mask, complete, legal, ticket):
        counts = self.counts(state, h, remaining, mask, complete, legal)
        native = self.native(state)
        key = state.public_key if self.domain == "public_history" else state.feature_key
        action, nxt = self.controller.act(native, key, ticket)
        need(D.bucket(ticket, list(counts)) == action
             and nxt["column_id"] == native["column_id"], "same_count_action_and_column")
        phase = "WAIT_TERMINAL" if action == 4 or remaining == 1 else "WAIT_OBSERVE"
        return action, replace(state, native=tuple(sorted(nxt.items())),
                               phase=phase, pending_action=action)

    def branch(self, state, h, remaining, mask, complete, legal, action):
        # Full-tree enumeration: this representative ticket is not a random sample.
        counts = self.counts(state, h, remaining, mask, complete, legal)
        need(type(action) is int and 0 <= action < 5, "enumerated_action")
        got, pending = self.act(state, h, remaining, mask, complete, legal,
                                sum(counts[:action]))
        need(got == action, "enumerated_action_matches_original_act")
        return pending

    def observe(self, state, h1, mask, output):
        native = self.native(state)
        need(state.phase == "WAIT_OBSERVE" and state.remaining == 2
             and native["stage"] == 1 and type(h1) is bytes and len(h1) == 64
             and mask == state.mask, "first_real_observation_phase")
        packed = output_word(output)
        action = state.pending_action
        need(type(action) is int and 0 <= action < 4 and output[0] == action,
             "observation_matches_pending_action")
        current = list(state.current)
        current[action] = output
        observed = frame((FRAME_SCHEMA.encode(), b"AFTER_GENERATION",
                          state.event_frame, bytes([action]), packed, b"\x01"))
        nxt = replace(state, phase="READY", h=h1, remaining=1,
                      public_key=D.public_key(state.h0, mask, action, output[1]),
                      feature_key=D.feature_key(h1, 1, mask), event_frame=observed,
                      current=tuple(current), pending_action=None)
        self.counts(nxt, h1, 1, mask, tuple(v[4] for v in current), tuple(range(5)))
        return nxt

    def observe_terminal(self, state, current, output=None):
        native = self.native(state)
        need(state.phase == "WAIT_TERMINAL" and native["stage"] == 2, "terminal_phase")
        action = state.pending_action
        if action == 4:
            need(output is None and current == state.current, "STOP_has_no_new_emission")
            kind, packed, remaining = b"STOP", b"", state.remaining
        else:
            need(state.remaining == 1 and type(action) is int and 0 <= action < 4
                 and output is not None and output[0] == action, "last_actual_emission")
            packed = output_word(output)
            wanted = list(state.current)
            wanted[action] = output
            need(current == tuple(wanted), "terminal_current_media_matches_history")
            kind, remaining = b"BUDGET_EXHAUSTED", 0
        current_bytes = outputs_word(current)
        observed = frame((FRAME_SCHEMA.encode(), kind, state.event_frame,
                          bytes([action]), packed, bytes([remaining]), current_bytes))
        return replace(state, phase="DONE", remaining=remaining, event_frame=observed,
                       current=current, pending_action=None)

    def metadata(self, state):
        native = self.native(state)
        return {"profile": PROFILE, "plan_id": PLAN_ID, "domain": self.domain,
                "policy_root_key_hex": native["root"], "private_column_id": native["column_id"],
                "phase": state.phase, "remaining_refines": state.remaining,
                "pending_action": state.pending_action,
                "policy_public_key_hex": state.public_key,
                "actor_feature_key_hex": state.feature_key,
                "public_event_schema": FRAME_SCHEMA,
                "public_event_sha256": digest(state.event_frame),
                "preaction_source_outcome": native["preaction_source_outcome"],
                "preaction_source_call_cap": native["preaction_source_call_cap"],
                "promise_value": None, "promise_value_not_yet_installed": True,
                "actual_source_cost": None}
