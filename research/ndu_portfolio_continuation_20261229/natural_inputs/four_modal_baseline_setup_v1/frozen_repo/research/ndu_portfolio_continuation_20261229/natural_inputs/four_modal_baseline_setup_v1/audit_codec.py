"""Bounded TSV bridge to the separate finite-horizon native enclosure wrapper."""
import hashlib
import math
import re

from .audit_graph import NATIVE_MAX_OPERATIONS, POLICY_GAP_CU, PROFILE, TICKS_PER_CU

BINDINGS = ("objective_digest", "model_generation", "cost_schema_digest", "state_map_digest")
INPUT_LIMIT = 2_097_152
OUTPUT_LIMIT = 8_388_608


def action_rows(graph):
    rows = [[] for _ in graph["nodes"]]
    for action in graph["actions"]:
        state = action["state_id"]
        if type(state) is not int or not 0 <= state < len(rows):
            raise ValueError("action source outside graph")
        if action["local_index"] != len(rows[state]):
            raise ValueError("noncanonical local action order")
        rows[state].append(action)
    return rows


def encode(graph):
    nodes, rows = graph["nodes"], action_rows(graph)
    if graph["ticks_per_cu"] != TICKS_PER_CU:
        raise ValueError("unsupported currency denominator")
    lines = [["HEPTA_FINITE_NDU_DAG_V1"], ["BIND", *(graph["bindings"][k] for k in BINDINGS)],
             ["PROFILE", *graph["profile_words"]],
             ["GRAPH", graph["layer_count"], len(nodes), len(graph["actions"]), graph["initial_state_id"], TICKS_PER_CU]]
    for state, (node, actions) in enumerate(zip(nodes, rows)):
        if node["id"] != state:
            raise ValueError("noncanonical global state order")
        lines.append(["NODE", state, node["layer"], len(actions)])
        if actions:
            for action in actions:
                if action["count"] != 1:
                    raise ValueError("this profile is deterministic, not an invented atom law")
                lines.append(["ACTION", state, action["local_index"], action["fee_ticks"], action["next_state_id"]])
        else:
            if node["terminal_value_ticks"] is None:
                raise ValueError("nonterminal graph state without legal actions")
            lines.append(["TERMINAL", state, node["terminal_value_ticks"]])
    raw = ("\n".join("\t".join(map(str, line)) for line in lines) + "\n").encode("ascii")
    if len(raw) > INPUT_LIMIT or any(len(line) > 512 for line in raw.splitlines()):
        raise ValueError("native framing exceeds fixed admission bounds")
    return raw


def _integer(word):
    if re.fullmatch(r"0|[1-9][0-9]*", word) is None:
        raise ValueError("noncanonical native integer")
    value = int(word)
    if value >= 2**63:
        raise ValueError("native integer outside supported host domain")
    return value


def _number(word):
    if re.fullmatch(r"-?[0-9]\.[0-9]{17}e[+-]?[0-9]{1,3}", word) is None:
        raise ValueError("native endpoint is not the declared scientific decimal")
    result = float(word)
    if not math.isfinite(result):
        raise ValueError("nonfinite native endpoint")
    return result


def _interval(words):
    if len(words) != 2:
        raise ValueError("wrong interval arity")
    low, high = map(_number, words)
    if not -PROFILE["bound"] <= low <= high <= 0:
        raise ValueError("native value interval outside negative invariant range")
    return [low, high]


def parse(raw, graph, input_raw):
    """Reject truncated, mismatched or over-wide output before any model action."""
    if (type(raw) is not bytes or not raw or len(raw) > OUTPUT_LIMIT or not raw.endswith(b"\n")
            or raw.endswith(b"\n\n") or b"\r" in raw or b" " in raw):
        raise ValueError("invalid native output framing")
    text = raw.decode("ascii")
    lines = text[:-1].split("\n")
    if any(not line or len(line) > 1024 or line.endswith("\t") or "\t\t" in line for line in lines):
        raise ValueError("invalid native output line")
    parsed, offset = [line.split("\t") for line in lines], 0

    def take(tag, count):
        nonlocal offset
        if offset >= len(parsed):
            raise ValueError("native output ended before all bound records")
        row = parsed[offset]
        offset += 1
        if len(row) != count or row[0] != tag:
            raise ValueError("unexpected native output record: " + tag)
        return row[1:]

    take("HEPTA_FINITE_NDU_DAG_RESULT_V1", 1)
    if take("BIND", 5) != [graph["bindings"][k] for k in BINDINGS]:
        raise ValueError("native immutable binding mismatch")
    expected_input = hashlib.sha256(input_raw).hexdigest()
    if take("INPUT", 2) != [expected_input]:
        raise ValueError("native exact-byte input digest mismatch")
    if take("PROFILE", 7) != graph["profile_words"]:
        raise ValueError("native actual F64 profile mismatch")
    expected_counts = [graph["layer_count"], len(graph["nodes"]), len(graph["actions"])]
    if list(map(_integer, take("COUNTS", 4))) != expected_counts:
        raise ValueError("native graph counts mismatch")
    root = take("ROOT", 8)
    root_id, root_work = _integer(root[0]), _integer(root[6])
    optimum, policy = _interval(root[1:3]), _interval(root[3:5])
    gap = _number(root[5])
    if (root_id != graph["initial_state_id"] or not 0 <= root_work <= NATIVE_MAX_OPERATIONS
            or not 0 <= gap <= PROFILE["bound"] or gap < max(0.0, optimum[1]-policy[0])):
        raise ValueError("invalid root bounds, work or finite policy-gap enclosure")
    if take("AUTHORITY", 2) != ["DENY_ALL"]:
        raise ValueError("numeric policy output must carry no execution authority")
    rows = action_rows(graph)
    states, actions = [], []
    for state_id, (node, edges) in enumerate(zip(graph["nodes"], rows)):
        row = take("STATE", 8)
        if [_integer(row[0]), _integer(row[1])] != [state_id, node["layer"]]:
            raise ValueError("native state-map order mismatch")
        choice = None if row[2] == "-" else _integer(row[2])
        state = dict(id=state_id, layer=node["layer"], choice=choice,
                     optimal=_interval(row[3:5]), policy=_interval(row[5:7]))
        if state["optimal"][1] < state["policy"][0]:
            raise ValueError("native optimal and selected-policy enclosures contradict")
        states.append(state)
        current = []
        for edge in edges:
            row = take("ACTION", 5)
            if [_integer(row[0]), _integer(row[1])] != [state_id, edge["local_index"]]:
                raise ValueError("native action order mismatch")
            item = dict(state_id=state_id, local_index=edge["local_index"], interval=_interval(row[2:4]))
            current.append(item)
            actions.append(item)
        if edges:
            best = max(range(len(current)), key=lambda i: current[i]["interval"][0])
            upper = max(item["interval"][1] for item in current)
            if choice != best or state["optimal"] != [current[best]["interval"][0], upper]:
                raise ValueError("native max-lower choice, fixed tie or max interval disagrees")
        elif choice is not None or state["policy"] != state["optimal"]:
            raise ValueError("terminal record is not a fixed terminal enclosure")
    if offset != len(parsed) or states[root_id]["optimal"] != optimum or states[root_id]["policy"] != policy:
        raise ValueError("extra records or conflicting root state")
    return dict(schema="hepta.completion-native-result.v1", input_sha256=expected_input,
                output_sha256=hashlib.sha256(raw).hexdigest(), root_id=root_id,
                optimal=optimum, policy=policy, gap_upper=gap, completed_operations=root_work,
                numerical_gate_passed=gap <= POLICY_GAP_CU, authority="DENY_ALL",
                states=states, actions=actions)
