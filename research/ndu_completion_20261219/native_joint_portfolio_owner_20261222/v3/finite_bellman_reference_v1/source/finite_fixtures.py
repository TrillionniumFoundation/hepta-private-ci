"""Predeclared synthetic cases; the original cases mirror V3 Fixture::expand."""
import copy
from mp1_graph import ACTIONS, MODALITIES, PROFILE, Q32, SCHEMA, TERMINAL
from mp1_graph import digest_bytes, legal_actions, state_id, to_word


def fixture_digest(number):
    # V3 test digest(usize) with the explicitly fixed 64-bit fixture ABI.
    return digest_bytes(number.to_bytes(8, "big"))


def build_fixture(kind="original", policy="Adaptive", plan=None, work_limit=36):
    config = dict(PROFILE, session_id=1, q_index=0, q_digest=fixture_digest(10),
                  latent_digests=[fixture_digest(i) for i in range(1, 5)],
                  policy=dict(kind=policy, plan=[] if plan is None else plan))
    context = dict(zip(("objective_digest", "body_generation_digest", "reward_contract_digest"),
                       (fixture_digest(i) for i in (90, 91, 92))))
    initial = dict(session_id=1, version=0, remaining_macs=347648, counts=[0] * 4,
                   latent_digests=config["latent_digests"].copy(), phase="Ready")
    nodes, records, old_words = [], [], {TERMINAL: to_word(0.0)}
    def expand(state):
        sid = state_id(config, state, context)
        node = dict(state_id=sid, snapshot=state, rank=3 - sum(state["counts"]), actions=[])
        nodes.append(node)
        for aid in legal_actions(config, state):
            alternatives = 2 if state["version"] == 0 and aid == ACTIONS[1] and kind != "gain" else 1
            atoms = []
            for branch in range(alternatives):
                serial = len(records) + 100
                reward, count, nxt, after = Q32 // 4, 1, TERMINAL, None
                if aid != ACTIONS[0]:
                    m, after = ACTIONS.index(aid) - 1, copy.deepcopy(state)
                    after["version"] += 1
                    after["remaining_macs"] -= 8704
                    after["counts"][m] += 1
                    after["latent_digests"][m] = fixture_digest(serial)
                    nxt = state_id(config, after, context)
                    old, reward = ((1.25, -Q32 // 2) if branch == 0 else (0.25, Q32 // 2)) \
                        if alternatives == 2 else (0.5, 0)
                    old_words[nxt] = to_word(old)
                    if kind == "fee_variant":
                        reward -= Q32 // 16
                if kind == "gain":
                    reward = (Q32 if state["counts"][0] > 0 else Q32 // 4) if aid == ACTIONS[0] \
                        else (0 if state["version"] == 0 and aid == ACTIONS[1] else -Q32)
                    if after is not None:
                        old_words[nxt] = to_word(0.0)
                elif kind == "tiny":
                    reward = 1 if alternatives == 2 and branch == 1 else 0
                    count = 1023 if alternatives == 2 and branch == 0 else 1
                    if after is not None:
                        old_words[nxt] = to_word(0.0)
                atom = dict(next_state_id=nxt, reward_raw=reward, count=count)
                atoms.append(atom)
                records.append(dict(serial=serial, sample_id="sample-" + str(serial),
                    evidence_digest=fixture_digest(serial + 10000), state_id=sid,
                    action_id=aid, **atom))
                if after is not None:
                    expand(after)
            atoms.sort(key=lambda atom: (atom["next_state_id"], atom["reward_raw"]))
            node["actions"].append(dict(action_id=aid, atoms=atoms,
                                         sample_count=sum(a["count"] for a in atoms)))
    expand(initial)
    graph = dict(schema=SCHEMA, config=config, context=context, eta_bits_hex=to_word(1.0),
                 root_state_id=nodes[0]["state_id"], terminal_state_id=TERMINAL,
                 terminal_value_raw_q32=0, host_structural_work_limit=work_limit, nodes=nodes)
    metadata = dict(kind=kind, fixture_usize_bytes=8, original_native_fixture_mirror=kind == "original",
                    native_execution_performed=False, backend_observations=False,
                    atom_serial_records=records, old_continuation_words=old_words,
                    count_expansion_requires_distinct_synthetic_sources=kind == "tiny")
    return graph, metadata


def build_case(spec):
    kind = spec["kind"]
    if kind not in ("invalid", "operator_domain"):
        return build_fixture(kind, spec["policy"], spec.get("plan"), spec["host_work_limit"])
    graph, metadata = build_fixture()
    root = graph["nodes"][0]
    text_action = next(a for a in root["actions"] if a["action_id"] == ACTIONS[1])
    name = spec["name"]
    if name == "missing_legal_action":
        root["actions"] = [a for a in root["actions"] if a["action_id"] != ACTIONS[4]]
    elif name == "unbound_successor":
        text_action["atoms"][0]["next_state_id"] = "mp1.unbound"
    elif name == "non_descending_cycle":
        text_action["atoms"][0]["next_state_id"] = graph["root_state_id"]
    elif name == "wrong_successor_budget":
        old = text_action["atoms"][0]["next_state_id"]
        child = next(n for n in graph["nodes"] if n["state_id"] == old)
        child["snapshot"]["remaining_macs"] += 1
        new = state_id(graph["config"], child["snapshot"], graph["context"])
        child["state_id"] = new
        for node in graph["nodes"]:
            for action in node["actions"]:
                for atom in action["atoms"]:
                    if atom["next_state_id"] == old:
                        atom["next_state_id"] = new
    elif name == "insufficient_structural_completion":
        graph["host_structural_work_limit"] = 35
    elif name == "interval_domain_unresolved":
        graph["eta_bits_hex"] = to_word(64.0)
    else:
        raise ValueError("undeclared_fixture")
    for node in graph["nodes"]:
        for action in node["actions"]:
            action["atoms"].sort(key=lambda atom: (atom["next_state_id"], atom["reward_raw"]))
    metadata["mutation"] = name
    return graph, metadata
