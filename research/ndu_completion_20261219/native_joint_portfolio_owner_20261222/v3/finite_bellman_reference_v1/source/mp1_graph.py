"""Closed finite MP1 research graph; source-derived checks, not backend evidence."""
import hashlib
import json
import math
import re
import struct

MODALITIES = ("Text", "Audio", "Image", "Video")
ACTIONS = ("mp1.emit",) + tuple("mp1.refine-" + m.lower() for m in MODALITIES)
TERMINAL = "mp1.terminal"
Q32 = 1 << 32
PROFILE = dict(budget_macs=351232, init_macs=3584, max_refinements=2,
               decoder_macs=[6656, 69632, 53248, 200704], refine_macs=[8704] * 4)
SCHEMA = "hepta.mp1.closed-joint-graph.v1"


class ContractError(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def require(condition, code):
    if not condition:
        raise ContractError(code)


def integer(value, lo, hi, code):
    require(type(value) is int and lo <= value <= hi, code)
    return value


def keys(value, expected, code):
    require(type(value) is dict and set(value) == set(expected.split()), code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest_bytes(data):
    return hashlib.sha256(data).hexdigest()


def nonzero_digest(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None
            and value != "0" * 64, "DIGEST_FORMAT")
    return bytes.fromhex(value)


def stable_id(value):
    require(type(value) is str and re.fullmatch("[A-Za-z0-9._:-]{1,128}", value) is not None,
            "STABLE_ID_FORMAT")
    return value


def from_word(word):
    require(type(word) is str and re.fullmatch("[0-9a-f]{16}", word) is not None,
            "F64_WORD_FORMAT")
    value = struct.unpack(">d", bytes.fromhex(word))[0]
    require(math.isfinite(value), "F64_NONFINITE")
    return value


def to_word(value):
    require(type(value) is float and math.isfinite(value), "F64_NONFINITE")
    return struct.pack(">d", value).hex()


def state_id(config, state, context):
    """Exact V3 joint_portfolio_state_id_v1 framing for Ready snapshots."""
    out = bytearray(b"hepta.agentd.joint-portfolio.state.v1")
    for word in (config["q_digest"], *(context[k] for k in
                 ("objective_digest", "body_generation_digest", "reward_contract_digest"))):
        out.extend(bytes.fromhex(word))
    for v in (config["session_id"], config["q_index"], config["budget_macs"],
              config["init_macs"], config["max_refinements"], state["session_id"],
              state["version"], state["remaining_macs"],
              *config["decoder_macs"], *config["refine_macs"]):
        out.extend(v.to_bytes(8, "big"))
    for word in config["latent_digests"] + state["latent_digests"]:
        out.extend(bytes.fromhex(word))
    for count in state["counts"]:
        out.extend(count.to_bytes(2, "big"))
    policy = config["policy"]
    out.extend(bytes([{"Adaptive": 0, "Clean": 1, "Committed": 2}[policy["kind"]]]))
    if policy["kind"] == "Committed":
        out.extend(bytes([len(policy["plan"]), *(MODALITIES.index(m) for m in policy["plan"])]))
    require(state["phase"] == "Ready", "READY_ONLY")
    out.append(0)
    return "mp1." + digest_bytes(out)


def legal_actions(config, state):
    depth, remaining = sum(state["counts"]), state["remaining_macs"]
    physical = ([ACTIONS[0]] if remaining >= 330240 else [])
    if depth < 2 and remaining >= 338944:
        physical.extend(ACTIONS[1:])
    policy = config["policy"]
    if policy["kind"] == "Adaptive":
        return physical
    selected = ACTIONS[0]
    if policy["kind"] == "Committed" and depth < len(policy["plan"]):
        selected = ACTIONS[1 + MODALITIES.index(policy["plan"][depth])]
    return [a for a in physical if a == selected]


def validate_graph(graph, limits):
    keys(graph, "schema config context eta_bits_hex root_state_id terminal_state_id "
         "terminal_value_raw_q32 host_structural_work_limit nodes", "GRAPH_FIELDS")
    require(len(canonical(graph)) <= limits["input_bytes"], "INPUT_BYTES_LIMIT")
    require(graph["schema"] == SCHEMA and graph["terminal_state_id"] == TERMINAL
            and type(graph["terminal_value_raw_q32"]) is int
            and graph["terminal_value_raw_q32"] == 0, "TERMINAL_CONTRACT")
    config, context = graph["config"], graph["context"]
    keys(config, "session_id q_index q_digest budget_macs init_macs max_refinements "
         "decoder_macs refine_macs latent_digests policy", "CONFIG_FIELDS")
    for name, value in PROFILE.items():
        require(config[name] == value and type(config[name]) is type(value), "REGISTERED_PROFILE")
    for name in ("budget_macs", "init_macs", "max_refinements"):
        integer(config[name], 0, (1 << 64) - 1, "CONFIG_INTEGER")
    for name in ("decoder_macs", "refine_macs"):
        for value in config[name]:
            integer(value, 0, (1 << 64) - 1, "CONFIG_INTEGER")
    integer(config["session_id"], 1, (1 << 64) - 1, "CONFIG_SESSION")
    integer(config["q_index"], 0, 7, "CONFIG_Q_INDEX")
    nonzero_digest(config["q_digest"])
    require(type(config["latent_digests"]) is list and len(config["latent_digests"]) == 4,
            "LATENT_SHAPE")
    for word in config["latent_digests"]:
        nonzero_digest(word)
    keys(context, "objective_digest body_generation_digest reward_contract_digest", "CONTEXT_FIELDS")
    for word in context.values():
        nonzero_digest(word)
    keys(config["policy"], "kind plan", "POLICY_FIELDS")
    policy = config["policy"]
    require(policy["kind"] in ("Adaptive", "Clean", "Committed")
            and type(policy["plan"]) is list and len(policy["plan"]) <= 2
            and all(m in MODALITIES for m in policy["plan"])
            and (policy["kind"] == "Committed" or not policy["plan"]), "POLICY_CONTRACT")
    require(from_word(graph["eta_bits_hex"]) > 0, "ETA_POSITIVE")
    work_limit = integer(graph["host_structural_work_limit"], 1, 2000000000, "WORK_LIMIT")
    require(type(graph["nodes"]) is list and 1 <= len(graph["nodes"]) <= limits["nodes_per_graph"],
            "NODE_LIMIT")
    nodes, atoms_total, rows_total = {}, 0, 0
    for node in graph["nodes"]:
        keys(node, "state_id snapshot rank actions", "NODE_FIELDS")
        state, sid = node["snapshot"], stable_id(node["state_id"])
        keys(state, "session_id version remaining_macs counts latent_digests phase", "STATE_FIELDS")
        require(state["phase"] == "Ready", "READY_ONLY")
        integer(state["session_id"], 1, (1 << 64) - 1, "STATE_SESSION")
        require(state["session_id"] == config["session_id"], "STATE_SESSION")
        require(type(state["counts"]) is list and len(state["counts"]) == 4, "COUNTS_SHAPE")
        for count in state["counts"]:
            integer(count, 0, 65535, "COUNT_INTEGER")
        depth = sum(state["counts"])
        integer(state["version"], 0, 2, "REGISTERED_STATE_VERSION")
        require(depth <= 2 and state["version"] == depth, "REGISTERED_STATE_VERSION")
        integer(state["remaining_macs"], 0, 351232, "REGISTERED_STATE_BUDGET")
        require(state["remaining_macs"] == 347648 - 8704 * depth, "REGISTERED_STATE_BUDGET")
        require(type(state["latent_digests"]) is list and len(state["latent_digests"]) == 4,
                "LATENT_SHAPE")
        for word in state["latent_digests"]:
            nonzero_digest(word)
        integer(node["rank"], 1, 3, "RANK_INTEGER")
        require(node["rank"] == 3 - depth, "RANK_CONTRACT")
        require(sid == state_id(config, state, context) and sid not in nodes, "STATE_ID_BINDING")
        require(type(node["actions"]) is list and len(node["actions"]) <= 5, "ACTION_SHAPE")
        for action in node["actions"]:
            keys(action, "action_id atoms sample_count", "ACTION_FIELDS")
        require([a["action_id"] for a in node["actions"]] == legal_actions(config, state)
                and bool(node["actions"]), "LEGAL_MENU_MISMATCH")
        for action in node["actions"]:
            require(type(action["atoms"]) is list and 1 <= len(action["atoms"]) <= 1024,
                    "ATOM_LIMIT")
            pairs, count_sum = [], 0
            for atom in action["atoms"]:
                keys(atom, "next_state_id reward_raw count", "ATOM_FIELDS")
                stable_id(atom["next_state_id"])
                integer(atom["reward_raw"], -Q32, Q32, "NET_REWARD_RANGE")
                integer(atom["count"], 1, 16384, "COUNT_LAW")
                pairs.append((atom["next_state_id"], atom["reward_raw"]))
                count_sum += atom["count"]
            require(pairs == sorted(set(pairs)), "ATOM_CANONICAL_JOINT_PAIRS")
            integer(action["sample_count"], 1, 16384, "COUNT_LAW")
            require(count_sum == action["sample_count"], "COUNT_LAW")
            atoms_total += len(pairs)
            rows_total += count_sum
        nodes[sid] = node
    require(atoms_total <= limits["joint_atoms_per_graph"]
            and rows_total <= limits["total_source_count_per_graph"], "GRAPH_LAW_LIMIT")
    root = stable_id(graph["root_state_id"])
    require(root in nodes, "ROOT_UNBOUND")
    initial = dict(session_id=config["session_id"], version=0, remaining_macs=347648,
                   counts=[0] * 4, latent_digests=config["latent_digests"], phase="Ready")
    require(nodes[root]["snapshot"] == initial, "ROOT_NOT_INITIAL")
    for node in nodes.values():
        before = node["snapshot"]
        for action in node["actions"]:
            for atom in action["atoms"]:
                nxt = atom["next_state_id"]
                require(nxt == TERMINAL or nxt in nodes, "UNBOUND_SUCCESSOR")
                require(nxt == TERMINAL or nodes[nxt]["rank"] < node["rank"], "NON_DESCENDING_RANK")
                if action["action_id"] == ACTIONS[0]:
                    require(nxt == TERMINAL, "EMIT_MUST_TERMINATE")
                else:
                    require(nxt != TERMINAL, "REFINE_MUST_CONTINUE")
                    after, m = nodes[nxt]["snapshot"], ACTIONS.index(action["action_id"]) - 1
                    expected_counts = before["counts"].copy()
                    expected_counts[m] += 1
                    require(after["counts"] == expected_counts
                            and after["version"] == before["version"] + 1
                            and after["remaining_macs"] == before["remaining_macs"] - 8704
                            and all(after["latent_digests"][j] == before["latent_digests"][j]
                                    for j in range(4) if j != m), "REGISTERED_SUCCESSOR")
    reached, stack = set(), [root]
    while stack:
        sid = stack.pop()
        if sid == TERMINAL or sid in reached:
            continue
        reached.add(sid)
        stack.extend(a["next_state_id"] for x in nodes[sid]["actions"] for a in x["atoms"])
    require(reached == set(nodes), "EXTRANEOUS_UNREACHABLE_STATE")
    order = sorted(nodes, key=lambda sid: (nodes[sid]["rank"], sid))
    needed, evaluation = {TERMINAL: 0}, {}
    for sid in order:
        actions = nodes[sid]["actions"]
        evaluation[sid] = 3 * sum(len(a["atoms"]) for a in actions)
        needed[sid] = evaluation[sid] + max(needed[x["next_state_id"]] for a in actions for x in a["atoms"])
    require(work_limit >= needed[root], "INSUFFICIENT_STRUCTURAL_COMPLETION")
    return dict(nodes=nodes, order=order, graph_sha256=digest_bytes(canonical(graph)),
                atoms=atoms_total, source_rows=rows_total, evaluation_work=evaluation,
                required_remaining_work=needed, max_path_structural_work=needed[root])
