"""Sealed JSON shape/plan checks; no Fraction restoration or ledger execution."""
from handle_actual_common import require, canonical, identity

STATE_KEYS = {"schema", "context", "additions", "tombstones", "visible"}
MESSAGE_KEYS = {"schema", "context", "kind", "payload"}
PAYLOAD_KEYS = {"tag", "origin", "raw_sha256", "columns"}


def state_shape(value, context):
    require(type(value) is dict and set(value) == STATE_KEYS and
            value["schema"] == "hepta.affine-ledger.state.v1", "State wire fields")
    require(value["context"] == context, "State Context")
    require(type(value["additions"]) is list and type(value["tombstones"]) is list and
            type(value["visible"]) is list and len(value["visible"]) == len(context["rows"]),
            "State history and coordinate roster")


def input_shape(value, count):
    require(type(value) is dict and set(value) == {"schema", "initial_state", "operations"} and
            value["schema"] == "hepta.affine-ledger.cli-input.v1", "CLI input fields")
    ops = value["operations"]
    require(type(ops) is list and len(ops) == count, "fixed operation count")
    for op in ops:
        require(type(op) is dict and set(op) == {"op", "message"} and
                op["op"] == "apply", "apply operation required")
    return [x["message"] for x in ops]


def document_contract(documents, private_raw, context):
    forward = documents["forward_input"]
    withdrawn = documents["withdrawal_input"]
    full = documents["expected_full"]
    end = documents["expected_withdrawn"]
    fops, wops = input_shape(forward, 5), input_shape(withdrawn, 3)
    for state in (forward["initial_state"], withdrawn["initial_state"], full, end):
        state_shape(state, context)
    require(not forward["initial_state"]["additions"] and
            not forward["initial_state"]["tombstones"], "original empty initial State")
    require(withdrawn["initial_state"] == full, "withdrawal input begins at sealed full State")
    require(canonical(full) == private_raw["expected_full"] and
            canonical(end) == private_raw["expected_withdrawn"], "canonical sealed State bytes")
    require(fops[4] == fops[2] and wops[1] == fops[1] and wops[2] == wops[0],
            "fixed repeat/withdrawal message identities")
    wires = fops[:4] + [wops[0]]
    summaries = {x["tag"]: x for x in documents["ancestor_public"]["batch_summaries"]}
    message_bytes = []
    for i, wire in enumerate(wires):
        require(type(wire) is dict and set(wire) == MESSAGE_KEYS and
                wire["schema"] == "hepta.affine-ledger.message.v1" and
                wire["context"] == context, "message wire and Context")
        if i < 4:
            payload = wire["payload"]
            tag = "logical-shard-" + str(i)
            require(wire["kind"] == "add" and type(payload) is dict and
                    set(payload) == PAYLOAD_KEYS and payload["tag"] == tag and
                    payload["origin"] == "fixed-logical-shard", "fixed Addition identity")
            require(type(payload["columns"]) is list and
                    len(payload["columns"]) == len(context["rows"]), "Addition coordinate roster")
            require(payload["raw_sha256"] == summaries[tag]["raw_sha256"],
                    "original raw batch commitment")
        else:
            require(wire["kind"] == "remove" and
                    wire["payload"] == {"tag": "logical-shard-1"}, "whole-batch Removal")
        raw = canonical(wire)
        require(len(raw) <= context["budget"]["max_payload_bytes"], "message payload cap")
        if i < 4:
            require(len(raw) == summaries["logical-shard-" + str(i)]["message_bytes"],
                    "original canonical Addition bytes")
        message_bytes.append(raw)
    expected_payloads = [x["payload"] for x in wires[:4]]
    require(full["additions"] == expected_payloads and full["tombstones"] == [],
            "full retained batch history")
    require(end["additions"] == expected_payloads and
            end["tombstones"] == ["logical-shard-1"], "permanent whole-batch tombstone")
    return {"context": context, "context_bytes": canonical(context),
            "wires": wires, "message_bytes": message_bytes,
            "initial_bytes": canonical(forward["initial_state"]),
            "expected": {"full": private_raw["expected_full"],
                         "withdrawn": private_raw["expected_withdrawn"]},
            "expected_identities": {"full": identity(private_raw["expected_full"]),
                                    "withdrawn": identity(private_raw["expected_withdrawn"])}}


def addition_projection(state, index):
    tag = "logical-shard-" + str(index)
    matches = [x for x in state["additions"] if x["tag"] == tag]
    require(len(matches) == 1 and set(matches[0]) == PAYLOAD_KEYS,
            "one complete publicly retained Addition")
    return {"schema": "hepta.affine-ledger.message.v1", "context": state["context"],
            "kind": "add", "payload": matches[0]}


def removal_projection(state):
    require(state["tombstones"] == ["logical-shard-1"], "unique public tombstone")
    return {"schema": "hepta.affine-ledger.message.v1", "context": state["context"],
            "kind": "remove", "payload": {"tag": state["tombstones"][0]}}

