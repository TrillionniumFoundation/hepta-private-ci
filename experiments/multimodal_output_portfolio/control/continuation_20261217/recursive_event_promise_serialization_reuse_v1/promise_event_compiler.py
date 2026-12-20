"""Prepared fixed-677d event/promise compiler. No import-time work or file I/O.
The caller must pin the two imported source modules and the complete actual graph set.
No model, entropy source, optimizer, CE/exp/log, or target scorer is invoked here.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from types import MappingProxyType
import hashlib
import json

import episode_policy_adapter as A
import recursive_event_ndu as R

PROFILE = "fixed677d-recursive-promise-event-v2"
SCHEMA = "hepta.fixed677d.recursive-promise-catalog.v2"
PREPARATION_SCHEMA = "hepta.fixed677d.promise-dataset-preparation.v1"
DEPENDENCY_GITS = {
    "episode_policy_adapter": "6523f1269da702d8f3be54c7b53662bae7cb89f9",
    "recursive_event_ndu": "b46b2c5f8a9c17018ce0b915d0dccca0d517f8cf",
}
AUDIT_SHA256 = "402c0f3e37a9d999d5d6a28957d9a1425d6e73203f31b6963978b64cc095c7b2"
MODES = ("text", "image", "audio", "video")
VISIBILITIES = ("hidden_J", "J_visible_at_first_continuation")
PROFILES = {
    "mean": {"alpha": F(), "beta": F(), "cubic": F(), "dt": F(1, 8)},
    "recursive_mean_variance": {"alpha": F(1, 4), "beta": F(), "cubic": F(), "dt": F(1, 8)},
    "implicit_cubic_q8over9": {"alpha": F(1, 4), "beta": F(1), "cubic": F(1, 8), "dt": F(1, 8)},
}


WORK_GUARD = None


def need(ok, reason):
    if WORK_GUARD is not None:
        WORK_GUARD()
    if not ok:
        raise A.D.Unknown(reason)


def bounded(q):
    need(type(q) is F and max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= 8192,
         "bounded_exact_fraction")
    return q


def rat(value):
    q = A.D.rat(value)
    need(max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= 512,
         "input_fraction_512_bits")
    return q


def pair(value):
    bounded(value)
    return [str(value.numerator), str(value.denominator)]


def identity(raw):
    return A.D.identity(raw)


def pinned(raw, pin, cap):
    need(type(raw) is bytes and len(raw) <= cap
         and identity(raw) == {k: pin[k] for k in ("bytes", "sha256", "git_blob")},
         "complete_input_bytes")
    return A.D.parse(raw)


def freeze(rows):
    return MappingProxyType(dict(rows))


class BytePool:
    def __init__(self):
        self.rows, self.size = {}, 0

    def intern(self, raw):
        need(type(raw) is bytes and len(raw) <= 384 << 10, "bounded_public_frame")
        old = self.rows.get(raw)
        if old is not None:
            return old
        need(self.size + len(raw) <= 64 << 20, "public_frame_pool_cap")
        self.rows[raw] = raw
        self.size += len(raw)
        return raw


def state_key(kind, public_frame, action=None, disclosed_column=None):
    need(kind in ("BEGIN", "ACTION", "OBSERVE", "TERMINAL"), "known_event_kind")
    need((kind == "ACTION" and type(action) is int and 0 <= action <= 4)
         or (kind != "ACTION" and action is None), "action_phase_key")
    return (kind, public_frame, action, disclosed_column)


@dataclass(frozen=True)
class Atom:
    mass: F
    path: tuple
    quality: tuple
    reward: F


@dataclass(frozen=True)
class Column:
    column_id: str
    frames: tuple
    events: tuple
    atoms: tuple
    root_frame: bytes
    input_identity: tuple
    physical_record: tuple


def decode_column(wrapper, raw_identity, row, domain, root, pool):
    """Decode the frozen T schema; ordinals are internal traversal indices only."""
    need(wrapper["domain"] == domain and wrapper["policy_root_key_hex"] == root, "graph_family")
    tree = wrapper["tree"]
    need(tree["schema"] == "neural-media-episode-column-tree-v1"
         and tree["policy_route"] == A.PROFILE and tree["decoder_route"] == "text-initial-memory-v1"
         and tree["all_canonical_paths_constructed"] is True
         and tree["payloads_fully_saved"] is True and tree["integer_total"] == 1024
         and tree["failure_probability_count"] == 0
         and tree["promise_values_installed"] is False, "complete_original_graph_profile")
    ctl = tree["controller"]
    cid = ctl["private_column_id"]
    selected = [c for c in row["columns"] if c["id"] == cid]
    need(len(selected) == 1 and ctl["plan_id"] == A.PLAN_ID
         and ctl["domain"] == domain and ctl["policy_root_key_hex"] == root, "column_identity")
    payloads, nodes, leaves, events = (tree[k] for k in
                                      ("payloads", "policy_nodes", "leaves", "controller_events"))
    need((len(payloads), len(nodes), len(leaves), len(events)) == (76, 9, 73, 127),
         "bounded_complete_column")
    outputs, qualities = [], []
    for payload in payloads:
        mode = MODES.index(payload["mode"])
        hx = payload["raw_hex"]
        need(type(hx) is str and len(hx) <= 65536, "payload_hex_bound")
        raw = bytes.fromhex(hx)
        need(hx == raw.hex() and len(raw) == payload["bytes"]
             and A.digest(raw) == payload["sha256"], "actual_payload_identity")
        item = (mode, raw, payload["decoded_valid"], payload["decode_status"],
                payload["structural_complete"])
        A.output_word(item)
        need(item[2] is True and item[4] is True, "complete_fixed_payload")
        q = rat(payload["quality"])
        need(0 <= q <= 1, "quality_domain")
        outputs.append(item)
        qualities.append(q)

    def current(ids):
        need(type(ids) is list and len(ids) == 4
             and all(type(i) is int and 0 <= i < 76 for i in ids), "four_payload_ids")
        value = tuple(outputs[i] for i in ids)
        A.outputs_word(value)
        return value

    h0 = bytes.fromhex(nodes[0]["state_f32_hex"])
    mask = bytes.fromhex(tree["root_mask_f32_hex"])
    need(len(h0) == 64 and mask == A.MASK and A.D.public_key(h0, mask) == root,
         "actual_root_is_lookup_key")
    initial = current([0, 1, 2, 3])
    root_frame = pool.intern(A.frame((A.FRAME_SCHEMA.encode(), b"ROOT", h0, mask, b"\x02",
                                     A.outputs_word(initial))))
    frames = []
    for event in events:
        need(event["profile"] == A.PROFILE and event["plan_id"] == A.PLAN_ID
             and event["domain"] == domain and event["private_column_id"] == cid
             and event["initial_payload_ids"] == [0, 1, 2, 3], "event_identity")
        kind, history = event["kind"], event["history_action_payload_ids"]
        need(kind in ("BEGIN", "ACTION", "OBSERVE", "TERMINAL")
             and type(history) is list and len(history) <= 2, "public_event_shape")
        now, public = list(initial), root_frame
        for index, item in enumerate(history):
            need(type(item) is list and len(item) == 2 and type(item[0]) is int
                 and 0 <= item[0] < 4 and type(item[1]) is int and 0 <= item[1] < 76,
                 "public_action_payload_reference")
            action, payload_id = item
            out = outputs[payload_id]
            need(out[0] == action, "actual_output_matches_action")
            now[action] = out
            if index == 0:
                public = pool.intern(A.frame((A.FRAME_SCHEMA.encode(), b"AFTER_GENERATION",
                                             root_frame, bytes([action]), A.output_word(out), b"\x01")))
        need(current(event["current_payload_ids"]) == tuple(now), "current_matches_full_history")
        action = event["action"]
        previous_frame = root_frame if kind == "OBSERVE" else public
        need(event["before_public_event_sha256"] ==
             (None if kind == "BEGIN" else A.digest(previous_frame)), "framed_public_preimage")
        if kind == "TERMINAL":
            if action == 4:
                need(len(history) <= 1 and event["terminal_kind"] == "STOP", "STOP_frame")
                public = A.frame((A.FRAME_SCHEMA.encode(), b"STOP", public, b"\x04", b"",
                                  bytes([2-len(history)]), A.outputs_word(tuple(now))))
            else:
                need(len(history) == 2 and action == history[1][0]
                     and event["terminal_kind"] == "BUDGET_EXHAUSTED", "budget_terminal_frame")
                public = A.frame((A.FRAME_SCHEMA.encode(), b"BUDGET_EXHAUSTED", public,
                                  bytes([action]), A.output_word(outputs[history[1][1]]), b"\x00",
                                  A.outputs_word(tuple(now))))
            need(event["phase"] == "DONE" and event["pending_action"] is None, "terminal_phase")
        elif kind == "ACTION":
            need(len(history) <= 1 and type(action) is int and 0 <= action <= 4
                 and event["pending_action"] == action
                 and event["phase"] == ("WAIT_TERMINAL" if action == 4 or history else "WAIT_OBSERVE"),
                 "pending_action_phase")
        else:
            need((kind == "BEGIN" and not history and action is None)
                 or (kind == "OBSERVE" and len(history) == 1 and action == history[0][0]),
                 "decision_observation_frame")
            need(event["phase"] == "READY" and event["pending_action"] is None, "ready_phase")
        public = pool.intern(public)
        need(A.digest(public) == event["public_event_sha256"], "full_public_bytes_match_index")
        frames.append(public)
    need(events[0]["kind"] == "BEGIN" and frames[0] == root_frame, "unique_root_event")
    graph = tree["event_graph"]
    need(graph["schema"] == "hepta.fixed677d.public-event-graph.v1"
         and graph["root_observation_event"] == 0
         and graph["conditional_on_private_column"] is True
         and (len(graph["decision_edges"]), len(graph["physical_edges"]),
              len(graph["terminal_leaf_links"])) == (45, 81, 73), "graph_shape")
    children = [[] for _ in events]
    parent = [None] * 127
    observed = set()
    action_expectations = {}
    for n, node in enumerate(nodes):
        obs = node["observation_event"]
        need(type(obs) is int and 0 <= obs < 127 and obs not in observed
             and events[obs]["kind"] in ("BEGIN", "OBSERVE"), "unique_decision_event")
        observed.add(obs)
        counts = node["integer_counts"]
        need(counts == selected[0]["counts"][n] and len(counts) == 5
             and all(type(k) is int and 1 <= k <= 10 for k in counts) and sum(counts) == 16
             and all(2*counts[a]+counts[b] <= 22 for a in range(5) for b in range(5) if a != b),
             "same_exact_D16_P50_column")
        need(len(node["action_events"]) == 5 and node["remaining_refines"] in (1, 2), "decision_menu")
        for action, act in enumerate(node["action_events"]):
            need(type(act) is int and 0 <= act < 127 and act not in action_expectations,
                 "unique_action_event")
            need(events[act]["kind"] == "ACTION" and events[act]["action"] == action
                 and frames[act] == frames[obs], "action_public_history")
            action_expectations[act] = (obs, action, F(counts[action], 16), node["remaining_refines"])

    def edge(src, dst, mass):
        need(type(src) is int and type(dst) is int and 0 <= src < 127 and 0 < dst < 127
             and src != dst and parent[dst] is None and 0 < mass <= 1, "tree_edge_domain")
        parent[dst] = src
        children[src].append((dst, mass))
        need(events[dst]["before_phase"] == events[src]["phase"]
             and events[dst]["before_public_event_sha256"] == A.digest(frames[src]), "event_preimage")

    consumed = set()
    for entry in graph["decision_edges"]:
        src, dst = entry["from_observation_event"], entry["to_action_event"]
        need(dst in action_expectations and dst not in consumed, "all_decision_edges_once")
        obs, action, mass, _ = action_expectations[dst]
        need((src, entry["action"], rat(entry["physical_probability"])) == (obs, action, mass),
             "original_physical_action_mass")
        consumed.add(dst)
        edge(src, dst, mass)
    need(consumed == set(action_expectations), "complete_action_edges")
    for entry in graph["physical_edges"]:
        src, dst = entry["from_action_event"], entry["to_observation_or_terminal_event"]
        need(src in action_expectations, "physical_action_source")
        _, action, _, remaining = action_expectations[src]
        mass = F(1) if action == 4 else F(1, 2)
        # Match the original T wire format: second-refine fee is deliberately [4,64].
        fee_words = ["0", "1"] if action == 4 else [str(5 if remaining == 2 else 4), "64"]
        need(rat(entry["physical_probability"]) == mass and entry["right_fee"] == fee_words
             and entry["action_step"] == ("STOP" if action == 4 else "GENERATION")
             and entry["duration_seconds_measured"] is None, "original_chance_fee_time")
        need(events[dst]["parent_action_event"] == src and events[dst]["action"] == action
             and events[dst]["kind"] == ("OBSERVE" if action != 4 and remaining == 2 else "TERMINAL"),
             "physical_observation_destination")
        edge(src, dst, mass)
    need(parent[0] is None and all(p is not None for p in parent[1:]), "connected_declared_tree")
    for i, event in enumerate(events):
        expected = 5 if event["kind"] in ("BEGIN", "OBSERVE") else (
            (1 if event["action"] == 4 else 2) if event["kind"] == "ACTION" else 0)
        need(len(children[i]) == expected
             and (not expected or sum((p for _, p in children[i]), F()) == 1),
             "complete_outgoing_physical_mass")
    paths, reaches = {0: (0,)}, {0: F(1)}
    stack = [0]
    while stack:
        src = stack.pop()
        for dst, mass in children[src]:
            need(dst not in paths and len(paths[src]) < 5, "finite_H2_acyclic")
            paths[dst] = paths[src] + (dst,)
            reaches[dst] = bounded(reaches[src]*mass)
            stack.append(dst)
    need(len(paths) == 127, "all_events_reached")
    terminal = {}
    for entry in graph["terminal_leaf_links"]:
        event, leaf = entry["terminal_event"], entry["leaf"]
        need(type(event) is int and event in paths and events[event]["kind"] == "TERMINAL"
             and type(leaf) is int and 0 <= leaf < 73 and event not in terminal,
             "terminal_link")
        terminal[event] = leaf
    need(len(terminal) == len(set(terminal.values())) == 73, "all_terminals_once")
    atoms = []
    for event, index in sorted(terminal.items()):
        leaf = leaves[index]
        need(leaf["terminal_event"] == event and leaf["structural_complete"] is True
             and leaf["terminal_status"] == "complete"
             and leaf["payload_ids"] == events[event]["current_payload_ids"], "terminal_actual_state")
        need(type(leaf["count"]) is int and 0 < leaf["count"] <= 1024
             and reaches[event] == F(leaf["count"], 1024), "complete_terminal_probability")
        q = tuple(qualities[i] for i in leaf["payload_ids"])
        gross = sum(q, F())/8 + min(q)/2
        depth = len(events[event]["history_action_payload_ids"])
        fee = F((10, 15, 19)[depth], 64)
        reward = gross-fee
        raw = leaf["reward_q32_raw"]
        need(leaf["depth"] == depth and rat(leaf["quality"]) == gross
             and rat(leaf["fee"]) == fee and rat(leaf["reward"]) == reward
             and type(raw) is int and 0 <= raw <= 1 << 32
             and abs(F(raw, 1 << 32)-reward) <= F(1, 1 << 33), "same_net_Q32_terminal")
        atoms.append(Atom(reaches[event], paths[event], q, F(raw, 1 << 32)))
    need(sum((a.mass for a in atoms), F()) == 1, "complete_column_law")
    physical = (
        tuple((out, payload["feedback_f64_hex"], payload["emission_public_state_f32_hex"],
               payload["model_head_argument_state_f32_hex"]) for out, payload in zip(outputs, payloads)),
        tuple((node["state_f32_hex"], node["reference_policy_f32_hex"],
               node["remaining_refines"], tuple(node["completed_modalities"])) for node in nodes),
        tuple((atom.quality, atom.reward) for atom in atoms))
    return Column(cid, tuple(frames), tuple((e["kind"], e["action"]) for e in events),
                  tuple(atoms), root_frame, tuple(sorted(raw_identity.items())), physical)


@dataclass(frozen=True)
class PromiseRow:
    reach: F
    quality: tuple
    posterior: tuple
    children: tuple
    terminal_support: tuple
    recursive_values: tuple = ()


@dataclass(frozen=True)
class Family:
    domain: str
    root: str
    root_frame: bytes
    columns: tuple
    saved_column_bindings: tuple
    probability_A: F
    original_kappa: tuple
    visibility: str
    public: object
    private: object
    root_key: tuple
    root_values: tuple
    identity: str


def keyed_path(column, atom, visibility, private=False):
    revealed = private
    result = []
    for event in atom.path:
        kind, action = column.events[event]
        if kind == "OBSERVE" and visibility == "J_visible_at_first_continuation":
            revealed = True
        result.append(state_key(kind, column.frames[event],
                                action if kind == "ACTION" else None,
                                column.column_id if revealed else None))
    return tuple(result)


def add_path(totals, edges, path, mass, quality, reward, column_id):
    need(0 < mass <= 1, "positive_physical_atom")
    for i, key in enumerate(path):
        item = totals.setdefault(key, [F(), [F()]*4, {}, {}])
        item[0] = bounded(item[0]+mass)
        item[1] = [bounded(x+mass*y) for x, y in zip(item[1], quality)]
        item[2][column_id] = bounded(item[2].get(column_id, F())+mass)
        if i+1 < len(path):
            edge = (key, path[i+1])
            edges[edge] = bounded(edges.get(edge, F())+mass)
        else:
            atom_key = (quality, reward)
            item[3][atom_key] = bounded(item[3].get(atom_key, F())+mass)


def finish_rows(totals, edges):
    children = {}
    for (src, dst), mass in edges.items():
        children.setdefault(src, []).append((dst, mass/totals[src][0]))
    result = {}
    for key, (reach, qmass, posterior, terminal) in totals.items():
        q = tuple(bounded(x/reach) for x in qmass)
        descendants = tuple(children.get(key, ()))
        need(all(0 <= x <= 1 for x in q), "promise_in_quality_domain")
        if descendants:
            need(sum((p for _, p in descendants), F()) == 1, "public_physical_transition_mass")
            for mode in range(4):
                rhs = sum((p*totals[child][1][mode]/totals[child][0]
                           for child, p in descendants), F())
                need(rhs == q[mode], "four_physical_martingale_equalities")
        else:
            need(key[0] == "TERMINAL" and sum(terminal.values(), F()) == reach,
                 "complete_conditional_settlement_support")
        result[key] = PromiseRow(reach, q,
            tuple((j, bounded(v/reach)) for j, v in sorted(posterior.items())),
            descendants, tuple((bounded(v/reach), quality, reward)
                               for (quality, reward), v in terminal.items()))
    return result


@dataclass(frozen=True)
class PreparedFamily:
    preparation_id: str
    domain: str
    root: str
    columns: tuple
    original_kappa: tuple
    probability_A_min: F
    public_paths: tuple
    private: object


def immutable_tuple_value(value):
    if type(value) is tuple:
        return all(immutable_tuple_value(item) for item in value)
    return type(value) in (F, bytes, str, int, bool, type(None))


def prepare_family(columns, domain, root, floors, p64, preparation_id):
    """The sole constructor; private accumulation excludes mixture and visibility."""
    columns = tuple(columns)
    need(all(type(c) is Column and immutable_tuple_value((
        c.column_id, c.frames, c.events, c.root_frame, c.input_identity, c.physical_record,
        tuple((a.mass, a.path, a.quality, a.reward) for a in c.atoms))) for c in columns),
        "prepared_columns_have_no_mutable_nested_payload_or_JSON_alias")
    need(1 <= len(columns) <= 2
         and len({c.column_id for c in columns}) == len(columns)
         and len({c.root_frame for c in columns}) == 1
         and all(c.physical_record == columns[0].physical_record for c in columns),
         "one_observed_family_and_same_physical_kernel")
    need(0 < p64 <= 1 and (len(columns) == 2 or p64 == 1)
         and len(floors) == 4 and all(0 <= x <= 1 for x in floors),
         "declared_physical_probability_and_original_floors")
    totals, edges = {}, {}
    for column in columns:
        for atom in column.atoms:
            path = keyed_path(column, atom, VISIBILITIES[0], True)
            add_path(totals, edges, path, atom.mass, atom.quality, atom.reward, column.column_id)
    private = freeze(finish_rows(totals, edges))
    public_paths = tuple((visibility, tuple(
        tuple(keyed_path(column, atom, visibility) for atom in column.atoms)
        for column in columns)) for visibility in VISIBILITIES)
    return PreparedFamily(preparation_id, domain, root, columns, tuple(floors), p64,
                          public_paths, private)


def compile_family(prepared, probability_A, visibility):
    need(type(prepared) is PreparedFamily and visibility in VISIBILITIES,
         "prepared_family_and_exact_visibility_cache_key")
    columns, domain, root, floors = (prepared.columns, prepared.domain,
                                     prepared.root, prepared.original_kappa)
    need(prepared.probability_A_min <= probability_A <= 1
         and (len(columns) == 2 or probability_A == 1), "declared_error_to_A_family")
    paths_by_column = dict(prepared.public_paths)[visibility]
    weights = (F(1),) if len(columns) == 1 else (probability_A, 1-probability_A)
    public_totals, public_edges = {}, {}
    continuation_atoms, root_stop = {}, []
    mean_net = F()
    for column, weight, paths in zip(columns, weights, paths_by_column):
        need(len(paths) == len(column.atoms), "prepared_complete_atom_paths")
        for atom, path in zip(column.atoms, paths):
            if not weight:
                continue
            mass = bounded(weight*atom.mass)
            add_path(public_totals, public_edges, path, mass,
                     atom.quality, atom.reward, column.column_id)
            mean_net = bounded(mean_net+mass*atom.reward)
            observations = [key for key in path if key[0] == "OBSERVE"]
            need(len(observations) <= 1, "one_H2_continuation")
            if observations:
                continuation_atoms.setdefault(observations[0], []).append((mass, atom.reward, atom.reward))
            else:
                root_stop.append((mass, atom.reward, atom.reward))
    public = finish_rows(public_totals, public_edges)
    private = prepared.private
    begin = state_key("BEGIN", columns[0].root_frame)
    need(begin in public and public[begin].reach == 1
         and all(q >= k for q, k in zip(public[begin].quality, floors)), "original_per_root_four_floors")
    economic = {}
    root_values = []
    for name, profile in PROFILES.items():
        root_children = list(root_stop)
        for key, atoms in continuation_atoms.items():
            reach = sum((mass for mass, _, _ in atoms), F())
            rows = [(mass/reach, lo, hi) for mass, lo, hi in atoms]
            need(1 <= len(rows) <= 128, "bounded_local_recursive_atoms")
            value = R.aggregate(rows, profile)
            economic.setdefault(key, []).append((name, value))
            root_children.append((reach, *value))
        need(1 <= len(root_children) <= 128, "bounded_root_recursive_atoms")
        value = R.aggregate(root_children, profile)
        if name == "mean":
            need(value == (mean_net, mean_net), "same_physical_tower_for_mean")
        root_values.append((name, value))
    economic[begin] = root_values
    for key, values in economic.items():
        old = public[key]
        public[key] = PromiseRow(old.reach, old.quality, old.posterior, old.children,
                                 old.terminal_support, tuple(values))
    # ACTION receives no recursive value and does not introduce a third aggregation layer.
    need(all(not row.recursive_values for key, row in public.items()
             if key[0] in ("ACTION", "TERMINAL")), "economic_steps_not_bookkeeping_phases")
    binding = {"schema": SCHEMA, "domain": domain, "root": root, "visibility": visibility,
               "probability_A": pair(probability_A), "original_kappa": list(map(pair, floors)),
               "columns": [dict(c.input_identity) for c in columns],
               "checkpoint": A.CHECKPOINT, "controller_id": A.PLAN_ID,
               "dependencies": DEPENDENCY_GITS,
               "payoff": "original_net_reward_q32_no_fee_subtracted_again"}
    fid = A.digest(A.D.canonical(binding))
    return Family(domain, root, columns[0].root_frame, tuple(c.column_id for c in columns),
                  tuple(c.input_identity for c in columns), probability_A, tuple(floors), visibility, freeze(public), private,
                  begin, tuple(root_values), fid)


@dataclass(frozen=True)
class Catalog:
    identity: str
    visibility: str
    families: object
    root_frames: object
    summary: object


@dataclass(frozen=True)
class CatalogPreparation:
    identity: str
    original_bindings: tuple
    carrier_bindings: tuple
    graph_identities: tuple
    families: object
    public_frame_pool_bytes: int


def prepare_catalog_inputs(plan_raw, audit_raw, graph_inputs, carrier_bindings=None):
    """Validate all original bytes once; no evaluation, probability selection or replay.
    All retained fields are frozen dataclasses, tuples, bytes, Fractions or private
    mapping copies. No mutable decoded JSON/controller/BytePool is retained.
    """
    need(type(graph_inputs) is list and len(graph_inputs) == 22, "all_22_columns_once")
    need(type(audit_raw) is bytes and len(audit_raw) == 189110
         and A.digest(audit_raw) == AUDIT_SHA256, "original_actual_audit")
    audit = A.D.parse(audit_raw)
    need(audit["status"] == "VERIFIED_DYADIC64_SAVED_LAWS" and audit["deployment"] is False,
         "saved_law_not_deployment")
    adapters = {d: A.EpisodePolicyAdapter(plan_raw, d) for d in ("public_history", "actor_feature")}
    floor_rows = {(r["domain"], r["root_public_key"]): tuple(map(rat, r["original_kappa"]))
                  for r in audit["roots"]}
    need(len(floor_rows) == 16 and len(audit["roots"]) == 16, "all_original_32_per_domain_rows")
    need(sum(len(raw) for raw, _ in graph_inputs) <= 88 << 20, "all_graph_raw_bytes_cap")
    original_bindings = [("controller", tuple(sorted(identity(plan_raw).items()))),
                         ("audit", tuple(sorted(identity(audit_raw).items())))]
    for index, (raw, pin) in enumerate(graph_inputs):
        name = "graphs/column_"+str(index).zfill(2)+".json"
        need(pin.get("path", name) == name, "ordered_original_graph_path")
        original_bindings.append((name, tuple(sorted(identity(raw).items()))))
    context = ()
    if carrier_bindings is not None:
        expected = {"driver", "input", "real_tree_manifest", "dyadic64_controller",
                    "episode_policy_adapter", "recursive_event_ndu", "promise_event_compiler",
                    "promise_event_adapter", "promise_event_replay"}
        need(type(carrier_bindings) is dict and set(carrier_bindings) == expected,
             "all_admitted_carrier_and_manifest_identities")
        for role, pin in carrier_bindings.items():
            need(type(pin) is dict and set(pin) == {"bytes", "sha256", "git_blob"}
                 and type(pin["bytes"]) is int and 0 < pin["bytes"] <= 2 << 20
                 and all(type(pin[field]) is str and len(pin[field]) == size
                         and all(c in "0123456789abcdef" for c in pin[field])
                         for field, size in (("sha256", 64), ("git_blob", 40))),
                 "complete_carrier_identity_words")
        need(all(carrier_bindings[name]["git_blob"] == git
                 for name, git in DEPENDENCY_GITS.items()), "same_pinned_semantic_dependencies")
        context = tuple((name, tuple(sorted(pin.items())))
                        for name, pin in sorted(carrier_bindings.items()))
    original_bindings = tuple(original_bindings)
    key = {"schema": PREPARATION_SCHEMA, "semantic_profile": PROFILE,
           "original_bindings": [[role, dict(pin)] for role, pin in original_bindings],
           "carrier_bindings": [[role, dict(pin)] for role, pin in context],
           "dependencies": DEPENDENCY_GITS, "public_path_visibilities": list(VISIBILITIES)}
    preparation_id = A.digest(A.D.canonical(key))
    pool, grouped, identities = BytePool(), {}, []
    for raw, pin in graph_inputs:
        wrapper = pinned(raw, pin, 4 << 20)
        domain, root = wrapper["domain"], wrapper["policy_root_key_hex"]
        need((domain, root) in floor_rows, "observed_public_root_not_context_oracle")
        raw_identity = identity(raw)
        row = adapters[domain].controller.roots[root]
        column = decode_column(wrapper, raw_identity, row, domain, root, pool)
        grouped.setdefault((domain, root), []).append(column)
        identities.append(tuple(sorted(raw_identity.items())))
    need(set(grouped) == set(floor_rows), "complete_two_domains_eight_roots")
    prepared = {}
    for key in sorted(floor_rows):
        domain, root = key
        row = adapters[domain].controller.roots[root]
        saved = {c.column_id: c for c in grouped[key]}
        need(len(saved) == len(grouped[key]) == len(row["columns"])
             and set(saved) == {c["id"] for c in row["columns"]}, "complete_original_support")
        columns = tuple(saved[c["id"]] for c in row["columns"])
        prepared[key] = prepare_family(columns, domain, root, floor_rows[key],
                                       rat(row["success_probability_A"]), preparation_id)
    return CatalogPreparation(preparation_id, original_bindings, context, tuple(identities),
                              freeze(prepared), pool.size)


def prepared_record(prepared):
    need(type(prepared) is CatalogPreparation and len(prepared.families) == 16,
         "complete_immutable_preparation")
    need(all(type(family) is PreparedFamily and family.preparation_id == prepared.identity
             and (family.domain, family.root) == key for key, family in prepared.families.items()),
         "all_family_cache_keys_include_same_dataset_identity")
    return {"schema": PREPARATION_SCHEMA, "preparation_id": prepared.identity,
            "original_bindings": [[role, dict(pin)] for role, pin in prepared.original_bindings],
            "carrier_bindings": [[role, dict(pin)] for role, pin in prepared.carrier_bindings],
            "columns": sum(len(f.columns) for f in prepared.families.values()),
            "families": len(prepared.families), "public_path_visibilities": list(VISIBILITIES),
            "private_flow_probability_or_visibility_parameter": None,
            "private_states": sum(len(f.private) for f in prepared.families.values()),
            "public_frame_pool_bytes": prepared.public_frame_pool_bytes,
            "retained_decoded_mutable_JSON_or_controller": False,
            "immutability_basis": "frozen dataclasses, immutable values, private mapping copies",
            "prior_partial_output_used_as_input": False}


def compile_prepared_catalog(prepared, visibility, probabilities=None):
    """Each law gets fresh public flow, floors and all original recursive evaluations."""
    need(type(prepared) is CatalogPreparation and visibility in VISIBILITIES,
         "prepared_dataset_and_exact_visibility")
    if probabilities is not None:
        need(type(probabilities) is dict and set(probabilities) == set(prepared.families),
             "one_predeclared_exact_probability_per_family")
    families, lookup, summary = {}, {}, []
    for key, item in prepared.families.items():
        domain, root = key
        need(item.preparation_id == prepared.identity, "dataset_owned_prepared_family")
        p = item.probability_A_min if probabilities is None else rat(probabilities[key])
        family = compile_family(item, p, visibility)
        families[key] = family
        observed_key = (domain, family.root_frame)
        need(observed_key not in lookup, "full_observed_root_unique")
        lookup[observed_key] = key
        summary.append({"domain": domain, "policy_root_key_hex": root, "family_id": family.identity,
            "probability_A": pair(p), "original_kappa": list(map(pair, family.original_kappa)),
            "root_quality": list(map(pair, family.public[family.root_key].quality)),
            "root_values": {name: list(map(pair, interval)) for name, interval in family.root_values},
            "public_states": len(family.public), "private_states": len(family.private)})
    binding = {"schema": SCHEMA, "visibility": visibility, "plan_id": A.PLAN_ID,
               "families": [families[k].identity for k in sorted(families)]}
    cid = A.digest(A.D.canonical(binding))
    cohort = {}
    for domain in ("public_history", "actor_feature"):
        cohort[domain] = {}
        for name in PROFILES:
            vals = [dict(f.root_values)[name] for (d, _), f in families.items() if d == domain]
            need(len(vals) == 8, "eight_input_conditional_recursive_values")
            cohort[domain][name] = [pair(sum((v[side] for v in vals), F())/8) for side in (0, 1)]
    record = {"schema": SCHEMA, "catalog_id": cid, "families": summary,
              "cohort_arithmetic_one_eighth_no_extra_R": cohort,
              "input_graphs": [dict(pin) for pin in prepared.graph_identities], "global_prior": ["1", "8"],
              "source_uniformity_verified": False, "terminal_truth_observed": False,
              "saved_quality_provenance_only": True, "physical_clock_or_source_cost_measured": False,
              "new_policy_optimization_or_adoption": False, "permissions": "DENY_ALL",
               "catalog_identity_is_not_complete_runtime_or_source_identity": True,
               "source_status_and_source_word_are_not_evaluator_observations": True,
              "error_terms": {"model": None, "critic": None, "population": None, "owner": None}}
    return Catalog(cid, visibility, freeze(families), freeze(lookup), freeze(record))


def compile_catalog(plan_raw, audit_raw, graph_inputs, visibility, probabilities=None):
    """Compatibility entry; fresh preparation each call. The new driver prepares once."""
    prepared = prepare_catalog_inputs(plan_raw, audit_raw, graph_inputs)
    return compile_prepared_catalog(prepared, visibility, probabilities)


def public_promise_envelope(lower_catalog, all_A_catalog, state):
    """Read-only parameterized-process view for one fixed but unknown error rate.
    This is not one exact martingale selected independently at each visited node.
    The same unobserved q in [p64,1] must apply throughout this input's episode law.
    """
    need(type(lower_catalog) is Catalog and type(all_A_catalog) is Catalog
         and lower_catalog.visibility == all_A_catalog.visibility, "same_information_for_envelope")
    key = state.family_key
    low, high = lower_catalog.families[key], all_A_catalog.families[key]
    need(low.columns == high.columns and low.saved_column_bindings == high.saved_column_bindings
         and low.root_frame == high.root_frame
         and low.original_kappa == high.original_kappa
         and low.probability_A <= high.probability_A == 1, "one_declared_two_column_family")
    public_key = state.public_key_for_evaluation
    a = low.public[public_key]
    b = high.public.get(public_key)
    if b is None:
        # A revealed B state has zero reach at q=1; use its q -> 1 conditional limit.
        need(public_key[-1] is not None and public_key in high.private,
             "unreachable_endpoint_requires_declared_revealed_column")
        b = high.private[public_key]
    pa, pb = dict(a.posterior), dict(b.posterior)
    need(low.private[state.private_key_for_promise].quality ==
         high.private[state.private_key_for_promise].quality,
         "private_conditional_quality_independent_of_mixture_parameter")
    return {
        "posterior_intervals": [[j, pair(min(pa.get(j, F()), pb.get(j, F()))),
                                 pair(max(pa.get(j, F()), pb.get(j, F())))]
                                for j in low.columns],
        "quality_intervals": [[pair(min(x, y)), pair(max(x, y))]
                              for x, y in zip(a.quality, b.quality)],
        "exact_public_promise_value": None,
        "one_fixed_input_conditional_probability_interval": [pair(low.probability_A), ["1", "1"]],
        "endpoint_martingales_cannot_be_switched_per_state": True,
        "recursive_value_for_unknown_probability": None,
        "requires_success_conditional_uniformity_and_preserved_future_kernels": True}


def catalog_record(catalog):
    """Private audit serialization; full framed keys remain the runtime lookup keys.
    Serialized hashes are indices into the pinned original graphs, not observations
    that can replace those full bytes. No new R call is made by serialization.
    """
    need(type(catalog) is Catalog, "catalog_record_type")
    tokens, encoded = {}, {}

    def encode(key):
        cached = encoded.get(key)
        if cached is not None:
            return cached
        kind, raw, action, column = key
        description = {
            "kind": kind, "public_frame_bytes": len(raw),
            "public_frame_sha256": A.digest(raw),
            "action": action, "disclosed_column": column}
        token = A.digest(A.D.canonical(description))
        old = tokens.setdefault(token, key)
        need(old == key, "serialized_key_hash_is_an_unambiguous_index")
        encoded[key] = (token, description)
        return encoded[key]

    families = []
    for (domain, root), family in sorted(catalog.families.items()):
        tables = {}
        for scope in ("public", "private"):
            table = getattr(family, scope)
            rows = []
            for key, row in table.items():
                token, description = encode(key)
                rows.append({
                    "state_id": token, "key_index": description,
                    "reach": pair(row.reach), "conditional_quality": list(map(pair, row.quality)),
                    "posterior": [[j, pair(w)] for j, w in row.posterior],
                    "children": [[encode(child)[0], pair(p)] for child, p in row.children],
                    "terminal_support": [{"probability": pair(p),
                        "quality": list(map(pair, q)), "net_q32_reward": pair(r)}
                        for p, q, r in row.terminal_support],
                    "recursive_values": {name: list(map(pair, v))
                                         for name, v in row.recursive_values}})
            tables[scope] = sorted(rows, key=lambda x: x["state_id"])
        families.append({
            "domain": domain, "policy_root_key_hex": root, "family_id": family.identity,
            "probability_A": pair(family.probability_A),
            "original_kappa": list(map(pair, family.original_kappa)),
            "columns": list(family.columns),
            "saved_column_bindings": [dict(p) for p in family.saved_column_bindings],
            "root_state_id": encode(family.root_key)[0], "tables": tables})
    return {"schema": SCHEMA + ".private-audit-record",
            "catalog_id": catalog.identity, "visibility": catalog.visibility,
            "summary": dict(catalog.summary), "families": families,
            "record_visibility": "private_audit_only",
            "full_keys_reconstructible_from_pinned_original_graphs": True,
            "hashes_are_indices_only": True, "new_recursive_evaluations": 0,
            "actual_random_source_or_physical_clock_verified": False}
