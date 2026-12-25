"""Bounded byte codec and readback checks; no Bellman or Native implementation."""
import hashlib
import json
import math
import re
import struct

COMMIT = "ca4bf923d0be4ce3679f4a067134b1d0a81513c3"
CASES = ("v3_adaptive_original", "v3_clean_original", "v3_committed_text_original",
         "v3_fee_variant", "deterministic_gain", "tiny_positive_gap")
ACTIONS = ("mp1.emit", "mp1.refine-text", "mp1.refine-audio", "mp1.refine-image", "mp1.refine-video")
CHECKS = ("reversed_constructor_order", "duplicate_entry_rejected", "zero_eta_rejected",
          "nonfinite_entry_rejected", "zero_contract_rejected")


def require(ok, code):
    if not ok:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def identity(data):
    return hashlib.sha256(data).hexdigest()


def input_binding(case, graph, packet, producer):
    require(case in CASES and re.fullmatch("[0-9a-f]{64}", producer) is not None, "INPUT_IDENTITY")
    require(packet["native_source_commit"] == COMMIT
            and packet["graph_sha256"] == identity(canonical(graph))
            and packet["contract_digest"] == graph["context"]["reward_contract_digest"]
            and packet["eta_bits_hex"] == graph["eta_bits_hex"], "PACKET_GRAPH_BINDING")
    ids = sorted([n["state_id"] for n in graph["nodes"]] + ["mp1.terminal"])
    require([e["state_id"] for e in packet["entries"]] == ids and len(ids) <= 129, "ENTRY_SET")
    for entry in packet["entries"]:
        require(re.fullmatch("[A-Za-z0-9._:-]{1,128}", entry["state_id"]) is not None, "STATE_TOKEN")
        word = entry["value_bits_hex"]
        require(re.fullmatch("[0-9a-f]{16}", word) is not None
                and math.isfinite(struct.unpack(">d", bytes.fromhex(word))[0]), "FINITE_ENTRY_WORD")
    require(next(e["value_bits_hex"] for e in packet["entries"] if e["state_id"] == "mp1.terminal")
            == "0000000000000000", "TERMINAL_WORD")
    return [case, producer, packet["graph_sha256"]]


def wire(tokens):
    text = "\n".join(str(token) for token in tokens) + "\n"
    require(text.isascii() and all(not any(c.isspace() for c in str(t)) for t in tokens), "WIRE_TOKEN")
    data = text.encode()
    require(len(data) <= 131072, "INPUT_BYTE_LIMIT")
    return data


def target_wire(case, graph, packet, producer):
    tokens = ["HEPTA_NATIVE_TARGET_READBACK_V1", COMMIT, *input_binding(case, graph, packet, producer),
              packet["target_id"], packet["contract_digest"], packet["eta_bits_hex"],
              packet["target_digest"], len(packet["entries"])]
    for entry in packet["entries"]:
        tokens.extend([entry["state_id"], entry["value_bits_hex"]])
    return wire(tokens)


def state_wire(case, graph, packet, producer):
    c, context = graph["config"], graph["context"]
    tokens = ["HEPTA_NATIVE_STATE_ID_READBACK_V1", COMMIT, *input_binding(case, graph, packet, producer),
        "CONFIG", c["session_id"], c["q_index"], c["q_digest"], c["budget_macs"], c["init_macs"],
        c["max_refinements"], *c["decoder_macs"], *c["refine_macs"], *c["latent_digests"],
        "POLICY", c["policy"]["kind"], len(c["policy"]["plan"]), *c["policy"]["plan"],
        "CONTEXT", context["objective_digest"], context["body_generation_digest"],
        context["reward_contract_digest"], "ROOT", graph["root_state_id"], "STATES", len(graph["nodes"])]
    for node in graph["nodes"]:
        s = node["snapshot"]
        require(s["phase"] == "Ready", "READY_ONLY")
        tokens.extend(["STATE", node["state_id"], s["session_id"], s["version"], s["remaining_macs"],
                       *s["counts"], *s["latent_digests"]])
    return wire(tokens)


def rows(stdout):
    require(len(stdout) <= 131072, "STDOUT_LIMIT")
    text = stdout.decode("ascii")
    require(text.endswith("\n"), "INCOMPLETE_NATIVE_STDOUT")
    return [line.split("\t") for line in text.splitlines()]


def target_readback(stdout, case, graph, packet, producer):
    data = rows(stdout)
    expected_entries = [["ENTRY", e["state_id"], e["value_bits_hex"]] for e in packet["entries"]]
    prefix = [["BIND", *input_binding(case, graph, packet, producer)], *expected_entries,
              ["TARGET", packet["target_id"], packet["contract_digest"],
               packet["eta_bits_hex"], packet["target_digest"]]]
    require(data[:len(prefix)] == prefix, "ACTUAL_TARGET_OR_ENTRY_READBACK_MISMATCH")
    probe = data[len(prefix)]
    require(len(probe) == 5 and probe[0] == "PROBE"
            and re.fullmatch("[0-9a-f]{64}", probe[1]) is not None
            and re.fullmatch("[0-9a-f]{16}", probe[2]) is not None
            and struct.unpack(">d", bytes.fromhex(probe[2]))[0] == 0.0
            and probe[3:] == ["true", "true"], "PROBE_RECEIPT_MISMATCH")
    suffix = [["CHECK", name, "true"] for name in CHECKS] if case == CASES[0] else []
    require(data[len(prefix)+1:] == suffix + [["DONE", str(len(packet["entries"]))]], "NATIVE_TERMINAL_RECORD")
    return dict(target_constructor_verified=True, digest_readback_verified=True,
        continuation_entry_words_verified=len(packet["entries"]), probe_model_digest=probe[1],
        declared_probe_value_bits=probe[2], native_numeric_error_certified=False,
        full_graph_model_materialized=False, backend_verified=False)


def state_readback(stdout, case, graph, packet, producer):
    expected = [["BIND", *input_binding(case, graph, packet, producer)], ["ROOT", graph["root_state_id"]]]
    expected.extend(["STATE", n["state_id"], n["state_id"]] for n in graph["nodes"])
    expected.extend(["ACTION", action] for action in ACTIONS)
    expected.append(["DONE", str(len(graph["nodes"]))])
    require(rows(stdout) == expected, "ACTUAL_NATIVE_STATE_ID_READBACK_MISMATCH")
    return dict(native_ready_state_ids_verified=len(graph["nodes"]), native_action_ids_verified=5,
                owner_initial_state_verified=True, native_policy_executed=False, backend_verified=False)
