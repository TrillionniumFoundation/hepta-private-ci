"""Independent integer audit of the six pinned saved MP1 graph menus."""
import hashlib
import json
import re

MODALITIES = ("Text", "Audio", "Image", "Video")
ACTIONS = ("mp1.emit",) + tuple("mp1.refine-" + m.lower() for m in MODALITIES)
TERMINAL = "mp1.terminal"
PROFILE = dict(budget_macs=351232, init_macs=3584, max_refinements=2,
               decoder_macs=[6656, 69632, 53248, 200704], refine_macs=[8704] * 4)


class ContractError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise ContractError(code)


def exact(value, names, code):
    require(type(value) is dict and set(value) == set(names.split()), code)


def integer(value, lo, hi, code):
    require(type(value) is int and lo <= value <= hi, code)
    return value


def digest(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value)
            and value != "0" * 64, "DIGEST_FORMAT")


def latent_words(value):
    require(type(value) is list and len(value) == 4, "LATENT_SHAPE")
    for word in value:
        digest(word)


def ready_id(value):
    require(type(value) is str and re.fullmatch(r"mp1\.[0-9a-f]{64}", value), "STATE_ID_FORMAT")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def legal_menu(config, state):
    depth, remaining = sum(state["counts"]), state["remaining_macs"]
    physical = [ACTIONS[0]] if remaining >= 330240 else []
    if depth < 2 and remaining >= 338944:
        physical.extend(ACTIONS[1:])
    policy = config["policy"]
    if policy["kind"] == "Adaptive":
        return physical
    chosen = ACTIONS[0]
    if policy["kind"] == "Committed" and depth < len(policy["plan"]):
        chosen = ACTIONS[1 + MODALITIES.index(policy["plan"][depth])]
    return [action for action in physical if action == chosen]


def validate_graph(graph, tick):
    exact(graph, "schema config context eta_bits_hex root_state_id terminal_state_id "
          "terminal_value_raw_q32 host_structural_work_limit nodes", "GRAPH_FIELDS")
    require(graph["schema"] == "hepta.mp1.closed-joint-graph.v1"
            and graph["terminal_state_id"] == TERMINAL, "GRAPH_SCHEMA")
    integer(graph["terminal_value_raw_q32"], 0, 0, "TERMINAL_ZERO")
    require(graph["eta_bits_hex"] == "3ff0000000000000", "SIX_CASE_ETA_ONE")
    config = graph["config"]
    exact(config, "session_id q_index q_digest budget_macs init_macs max_refinements "
          "decoder_macs refine_macs latent_digests policy", "CONFIG_FIELDS")
    for name, expected in PROFILE.items():
        require(type(config[name]) is type(expected) and config[name] == expected, "FIXED_PROFILE")
        if type(expected) is list:
            for value in config[name]:
                integer(value, 0, 351232, "PROFILE_INTEGER")
        else:
            integer(config[name], 0, 351232, "PROFILE_INTEGER")
    integer(config["session_id"], 1, (1 << 64) - 1, "CONFIG_SESSION")
    integer(config["q_index"], 0, 7, "CONFIG_Q_INDEX")
    digest(config["q_digest"])
    latent_words(config["latent_digests"])
    exact(graph["context"], "objective_digest body_generation_digest reward_contract_digest", "CONTEXT")
    for value in graph["context"].values():
        digest(value)
    policy = config["policy"]
    exact(policy, "kind plan", "POLICY_FIELDS")
    require(policy["kind"] in ("Adaptive", "Clean", "Committed")
            and type(policy["plan"]) is list and len(policy["plan"]) <= 2
            and all(type(m) is str and m in MODALITIES for m in policy["plan"])
            and (policy["kind"] == "Committed" or not policy["plan"]), "POLICY")
    require(type(graph["nodes"]) is list and 1 <= len(graph["nodes"]) <= 32, "NODE_CAP")
    nodes, menus, atom_count, source_count = {}, {}, 0, 0
    for node in graph["nodes"]:
        tick("graph_nodes")
        exact(node, "state_id snapshot rank actions", "NODE_FIELDS")
        sid, state = node["state_id"], node["snapshot"]
        ready_id(sid)
        require(sid not in nodes, "DUPLICATE_NODE")
        exact(state, "session_id version remaining_macs counts latent_digests phase", "STATE_FIELDS")
        integer(state["session_id"], 1, (1 << 64) - 1, "STATE_SESSION")
        require(state["session_id"] == config["session_id"] and state["phase"] == "Ready", "READY")
        require(type(state["counts"]) is list and len(state["counts"]) == 4, "COUNTS")
        for count in state["counts"]:
            integer(count, 0, 2, "COUNT_INTEGER")
        depth = sum(state["counts"])
        integer(state["version"], 0, 2, "VERSION")
        integer(state["remaining_macs"], 0, 351232, "REMAINING")
        integer(node["rank"], 1, 3, "RANK")
        require(depth <= 2 and state["version"] == depth and node["rank"] == 3 - depth
                and state["remaining_macs"] == 347648 - 8704 * depth, "STATE_BUDGET_RANK")
        latent_words(state["latent_digests"])
        require(type(node["actions"]) is list and 1 <= len(node["actions"]) <= 5, "ACTIONS")
        menu = legal_menu(config, state)
        require([a["action_id"] for a in node["actions"]] == menu, "COMPLETE_LEGAL_MENU")
        for action in node["actions"]:
            tick("graph_actions")
            exact(action, "action_id atoms sample_count", "ACTION_FIELDS")
            require(type(action["atoms"]) is list and 1 <= len(action["atoms"]) <= 64, "ATOM_CAP")
            pairs, count_sum = [], 0
            for atom in action["atoms"]:
                tick("graph_atoms")
                exact(atom, "next_state_id reward_raw count", "ATOM_FIELDS")
                if atom["next_state_id"] != TERMINAL:
                    ready_id(atom["next_state_id"])
                integer(atom["reward_raw"], -(1 << 32), 1 << 32, "REWARD_Q32")
                count_sum += integer(atom["count"], 1, 16384, "LAW_COUNT")
                pairs.append((atom["next_state_id"], atom["reward_raw"]))
            require(pairs == sorted(set(pairs)), "CANONICAL_JOINT_LAW")
            integer(action["sample_count"], 1, 16384, "SAMPLE_COUNT")
            require(count_sum == action["sample_count"], "LAW_NORMALIZATION")
            atom_count += len(pairs)
            source_count += count_sum
        nodes[sid], menus[sid] = node, menu
    require(atom_count <= 64 and source_count <= 2048, "SIX_CASE_LAW_CAP")
    root = graph["root_state_id"]
    require(root in nodes and nodes[root]["snapshot"] == dict(session_id=config["session_id"],
            version=0, remaining_macs=347648, counts=[0] * 4,
            latent_digests=config["latent_digests"], phase="Ready"), "ROOT_INITIAL")
    for node in nodes.values():
        before = node["snapshot"]
        for action in node["actions"]:
            for atom in action["atoms"]:
                nxt = atom["next_state_id"]
                require(nxt == TERMINAL or nxt in nodes, "GRAPH_CLOSURE")
                if action["action_id"] == ACTIONS[0]:
                    require(nxt == TERMINAL, "PAID_EMIT_TERMINAL")
                    continue
                require(nxt != TERMINAL and nodes[nxt]["rank"] < node["rank"], "REFINE_DESCENT")
                after, m = nodes[nxt]["snapshot"], ACTIONS.index(action["action_id"]) - 1
                counts = before["counts"].copy()
                counts[m] += 1
                require(after["counts"] == counts and after["version"] == before["version"] + 1
                        and after["remaining_macs"] == before["remaining_macs"] - 8704
                        and all(after["latent_digests"][j] == before["latent_digests"][j]
                                for j in range(4) if j != m), "REFINE_TRANSITION")
    reached, stack = set(), [root]
    while stack:
        sid = stack.pop()
        if sid == TERMINAL or sid in reached:
            continue
        reached.add(sid)
        stack.extend(atom["next_state_id"] for a in nodes[sid]["actions"] for atom in a["atoms"])
    require(reached == set(nodes), "REACHABILITY")
    order = sorted(nodes, key=lambda sid: (nodes[sid]["rank"], sid))
    needed = {TERMINAL: 0}
    for sid in order:
        actions = nodes[sid]["actions"]
        needed[sid] = 3 * sum(len(a["atoms"]) for a in actions) + max(
            needed[atom["next_state_id"]] for a in actions for atom in a["atoms"])
    work = integer(graph["host_structural_work_limit"], 1, 2000000000, "WORK_LIMIT")
    require(work >= needed[root], "STRUCTURAL_COMPLETION")
    return dict(nodes=nodes, menus=menus, order=order, root=root, atoms=atom_count,
                source_rows=source_count, max_path_structural_work=needed[root],
                graph_sha256=hashlib.sha256(canonical(graph)).hexdigest())
