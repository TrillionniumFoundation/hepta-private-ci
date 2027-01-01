"""Validate the existing complete H36 graph and decode its saved choices only."""
from four_modal_joint_v1 import four_contract as old
from .common import step
from .selection import decode as json_record, digest, encode, integer, need, sha
from .source_basis import QUALITY_GENERATION, ORIGINAL_BASIS

MAX_GRAPH_BYTES = 524288
PLAN_RESERVATION = 2200000


def _graph(controller, quality, work, trace):
    graph = controller.graph
    need(type(graph) is dict and len(graph) == 7 and set(graph) == {"name", "layers", "initial",
         "nodes", "profile", "counts", "bindings"}, "EXACT_GRAPH_FIELDS")
    need(graph["name"] == "h36_is_content_offline_replay"
         and type(graph["layers"]) is int and graph["layers"] == 37
         and type(graph["initial"]) is int and graph["initial"] == 0,
         "ORIGINAL_FIXED_H36_GRAPH")
    need(type(graph["nodes"]) is list and len(graph["nodes"]) == 2478
         and type(graph["profile"]) is list and len(graph["profile"]) == 6,
         "GRAPH_NODE_AND_PROFILE_CAP")
    keys = ("delta", "rho", "lambda_", "beta", "bound", "reward_bound")
    need(all(type(x) is float for x in graph["profile"])
         and graph["profile"] == [old.PROFILE[k] for k in keys], "EXACT_H36_PROFILE")
    from h36_is_quality_replay_v1.quality_contract import terminal_debit_ticks
    ids, widths, previous = {}, [0] * 37, None
    trace["graph_nodes_checked"] = 0
    for index, node in enumerate(graph["nodes"]):
        def header():
            nonlocal previous
            need(type(node) is dict and len(node) == 6 and set(node) == {"id", "layer", "progress",
                 "terminal", "wait_fee", "actions"}, "GRAPH_NODE_FIELDS")
            integer(node["id"], index, index, "ORDERED_NODE_ID")
            need(type(node["progress"]) is list, "PROGRESS_LIST")
            p = old.progress(node["progress"])
            layer = integer(node["layer"], 0, 36, "LAYER")
            key = (layer, p)
            need(layer == sum(p) and (previous is None or previous < key),
                 "COMPLETE_SORTED_PROGRESS_AXIS")
            previous = key
            ids[p] = index
            widths[layer] += 1
            integer(node["terminal"], -4*old.SCALE, 0, "TRUE_GRAPH_TERMINAL")
            integer(node["wait_fee"], 0, 4*old.SCALE, "TRUE_GRAPH_WAIT_FEE")
            need(node["terminal"] == -terminal_debit_ticks(p, quality)
                 and node["wait_fee"] == old.slot_fee(p, "wait"), "EXACT_TERMINAL_AND_WAIT")
            need(type(node["actions"]) is list and len(node["actions"]) <= 4,
                 "FINITE_SERVICE_ACTIONS")
        step(work, trace, "graph_node", header, 64)
        trace["graph_nodes_checked"] += 1
    need(type(controller.ids) is dict and len(controller.ids) == 2478
         and all(type(k) is tuple and len(k) == 4
                 and all(type(x) is int and 0 <= x <= 32 for x in k)
                 and type(v) is int and k in ids and v == ids[k]
                 for k, v in controller.ids.items()), "COMPLETE_ACTUAL_STATE_MAP")
    services = 0
    for node in graph["nodes"]:
        def edges():
            p = tuple(node["progress"])
            for edge in node["actions"]:
                need(type(edge) is dict and len(edge) == 3 and set(edge) == {"label", "fee", "next"}
                     and type(edge["label"]) is str and 1 <= len(edge["label"]) <= 32
                     and edge["label"] in old.NEXT_COST,
                     "FINITE_ORIGINAL_EDGE_FIELDS")
                integer(edge["fee"], 0, 4*old.SCALE, "TRUE_SERVICE_FEE")
                integer(edge["next"], 0, 2477, "EXACT_NEXT_NODE")
            legal = old.ndu_legal_actions(node["layer"], p, old.FULL_PHYSICAL_COST)
            expected = [dict(label=label, fee=old.slot_fee(p, label), next=ids[after])
                        for label, after in legal if label != "wait"]
            need(encode(node["actions"], 4096) == encode(expected, 4096),
                 "COMPLETE_ORDERED_ORIGINAL_SERVICES")
            return len(expected)
        services += step(work, trace, "graph_edges", edges, 48)
    counts = dict(states=2478, services=7844, tails=2415, edges=10259,
                  layer_widths=widths)
    need(type(graph["counts"]) is dict and len(graph["counts"]) == 5
         and set(graph["counts"]) == set(counts),
         "GRAPH_COUNT_FIELDS")
    for key in ("states", "services", "tails", "edges"):
        integer(graph["counts"][key], counts[key], counts[key], "GRAPH_COUNT_INTEGER")
    recorded_widths = graph["counts"]["layer_widths"]
    need(type(recorded_widths) is list and len(recorded_widths) == 37
         and all(type(x) is int and 0 <= x <= 81 for x in recorded_widths),
         "BOUNDED_LAYER_WIDTHS")
    need(services == 7844 and sum(widths[:-1]) == 2415 and max(widths) == 81
         and recorded_widths == widths, "FULL_GRAPH_COUNTS")
    return graph, ids


def read_inputs(controller, view, work, trace):
    from four_modal_ndu_joint_v1.qualified_tail_codec import encode as graph_bytes, decode
    from h36_is_quality_replay_v1.quality_contract import read_evidence
    control = controller.joint.control
    need(control["phase"] == "READY" and controller.generation == QUALITY_GENERATION,
         "EXACT_READY_OFFLINE_CONTROLLER")
    need(type(control["plan_tsv"]) is str and 0 < len(control["plan_tsv"]) <= 2097152
         and type(control["setup_json"]) is str and 0 < len(control["setup_json"]) <= 32768,
         "BOUNDED_SAVED_TEXT")
    originals = dict(graph=controller.input_raw,
        plan=control["plan_tsv"].encode("ascii"), quality=controller.quality.raw,
        objective=controller.objective_raw, setup=control["setup_json"].encode("ascii"))
    trace["input_originals"] = originals
    caps = dict(graph=MAX_GRAPH_BYTES, plan=2097152, quality=131072,
                objective=65536, setup=32768)
    for name, raw in originals.items():
        need(type(raw) is bytes and 0 < len(raw) <= caps[name], "ORIGINAL_INPUT_CAP_" + name)
    need(sha(originals["graph"]) == view["owner_input_digest"] == controller.input_digest
         and sha(originals["plan"]) == view["owner_plan_digest"]
         and json_record(originals["objective"], 65536) == controller.objective
         and sha(originals["objective"]) == view["run"]["objective"],
         "SAME_OWNER_GRAPH_PLAN_AND_OBJECTIVE")
    trace["quality_readback"] = {}
    quality = read_evidence(originals["quality"], work=work, trace=trace["quality_readback"])
    scope = quality.document()["scope"]
    need(quality.digest == controller.quality.digest
         and all(quality.loss(k) == controller.quality.loss(k) for k in ("image", "speech"))
         and scope["source_generation"] == QUALITY_GENERATION
         and scope["basis_generation"] == ORIGINAL_BASIS, "EXACT_RECORDED_QUALITY")
    def history_bytes():
        rows = control["slot_records"]
        need(type(rows) is list and len(rows) == view["slot"] <= 35, "COMPLETE_PAST_SLOT_PREFIX")
        history = []
        for text in rows:
            need(type(text) is str and 0 < len(text) <= 16384, "PAST_SLOT_RECORD_CAP")
            history.append(json_record(text.encode("ascii"), 16384))
        for key in ("setup_fee_ticks", "slot_fee_ticks", "terminal_debit_ticks"):
            integer(control[key], 0, 4*old.SCALE, "PAST_CHARGE_TICKS")
        return encode(dict(slot=view["slot"], setup_fee_ticks=control["setup_fee_ticks"],
            slot_fee_ticks=control["slot_fee_ticks"],
            terminal_debit_ticks=control["terminal_debit_ticks"], slot_records=history), 655360)
    originals["history"] = step(work, trace, "past_cost_history", history_bytes, 655360)
    graph, ids = _graph(controller, quality, work, trace)
    bindings = graph["bindings"]
    need(type(bindings) is list and len(bindings) == 4
         and bindings[0] == view["model_generation"]
         and bindings[2] == view["run"]["objective"], "COMPLETE_GRAPH_BINDING")
    for item in bindings:
        digest(item)
    expected_support = old.digest(dict(requests=controller.registry.support(),
        graph_bindings=bindings, quality_record_digest=quality.digest,
        source_generation=QUALITY_GENERATION))
    need(view["bindings"]["controller"]["support_digest"] == expected_support,
         "ACTUAL_OWNER_GRAPH_SUPPORT")
    encoded = step(work, trace, "graph_bytes", lambda: graph_bytes(graph), MAX_GRAPH_BYTES)
    need(encoded == originals["graph"], "ACTUAL_GRAPH_BYTES_CHANGED")
    plan = step(work, trace, "whole_saved_plan",
        lambda: decode(originals["plan"], graph, originals["graph"]), PLAN_RESERVATION)
    need(plan["precision"] and plan["gap"] <= 1e-8, "ORIGINAL_PLAN_ADMISSION")
    trace["decoded_saved_plan"] = plan
    return graph, ids, plan, quality, originals
