"""Source-derived FrozenContinuation packet; actual Native readback remains required."""
from fractions import Fraction
import math
import interval_math as im
from entropic_solver import evaluate, point_map, ratio_text
from mp1_graph import TERMINAL, digest_bytes, from_word, require, stable_id, to_word

NATIVE_COMMIT = "ca4bf923d0be4ce3679f4a067134b1d0a81513c3"
INTERVAL_COMMIT = "cbea3ae77d96a7b8338ce6124cfb4fde50958189"
INTERVAL_BLOB = "e602cbbee55e7abc69d06f7057bfe49cd2abddd1"
PACKET_SCHEMA = "hepta.frozen-continuation-reference.v1"


def rounded_entry(sid, value):
    midpoint = Fraction(value.lo + value.hi, 2 * im.SCALE)
    f64 = float(midpoint)
    word = to_word(f64)
    exact = Fraction.from_float(f64)
    below, above = math.nextafter(f64, -math.inf), math.nextafter(f64, math.inf)
    require(math.isfinite(below) and math.isfinite(above), "BRIDGE_NEIGHBOR_RANGE")
    lower = (Fraction.from_float(below) + exact) / 2
    upper = (Fraction.from_float(above) + exact) / 2
    even = (int(word, 16) & 1) == 0
    require(lower <= midpoint <= upper and
            (even or (lower < midpoint < upper)), "BRIDGE_NEAREST_EVEN_UNRESOLVED")
    error = max(abs(exact - value.lower()), abs(exact - value.upper()))
    return dict(state_id=sid, value_bits_hex=word, value_hex=f64.hex(),
                optimal_value_interval=value.record(), midpoint_exact=ratio_text(midpoint),
                midpoint_rounding_error=ratio_text(abs(exact - midpoint)),
                abs_value_error_upper=ratio_text(error),
                nearest_even_certificate=dict(lower_midpoint=ratio_text(lower),
                    upper_midpoint=ratio_text(upper), ties_to_even=even,
                    previous_word=to_word(below), next_word=to_word(above)))


def native_target_digest(packet):
    data = bytearray(b"hepta.bellman-operator.frozen-joint-entropic-target.v1")
    def push_id(sid):
        raw = stable_id(sid).encode("ascii")
        data.extend(len(raw).to_bytes(4, "big"))
        data.extend(raw)
    push_id(packet["target_id"])
    data.extend(bytes.fromhex(packet["contract_digest"]))
    data.extend(bytes.fromhex(packet["eta_bits_hex"]))
    data.extend(len(packet["entries"]).to_bytes(8, "big"))
    for entry in sorted(packet["entries"], key=lambda item: item["state_id"]):
        push_id(entry["state_id"])
        data.extend(bytes.fromhex(entry["value_bits_hex"]))
    return digest_bytes(data)


def make_packet(graph, index, solution, target_id, budget):
    entries = []
    for sid, value in sorted(solution["values"].items()):
        budget.check()
        entries.append(rounded_entry(sid, value))
    packet = dict(schema=PACKET_SCHEMA, native_source_commit=NATIVE_COMMIT,
                  interval_source_commit=INTERVAL_COMMIT, interval_git_blob=INTERVAL_BLOB,
                  graph_sha256=index["graph_sha256"], eta_bits_hex=graph["eta_bits_hex"],
                  contract_digest=graph["context"]["reward_contract_digest"], target_id=target_id,
                  entries=entries, native_constructor_readback_verified=False,
                  native_f64_error_verified=False, native_model_readback_verified=False)
    packet["target_digest"] = native_target_digest(packet)
    return packet


def verify_packet(packet, graph, index, solution, budget):
    expected_fields = {"schema", "native_source_commit", "interval_source_commit", "interval_git_blob",
        "graph_sha256", "eta_bits_hex", "contract_digest", "target_id", "entries", "target_digest",
        "native_constructor_readback_verified", "native_f64_error_verified", "native_model_readback_verified"}
    require(type(packet) is dict and set(packet) == expected_fields, "BRIDGE_FIELDS")
    require(packet["schema"] == PACKET_SCHEMA and packet["native_source_commit"] == NATIVE_COMMIT
            and packet["interval_source_commit"] == INTERVAL_COMMIT
            and packet["interval_git_blob"] == INTERVAL_BLOB, "BRIDGE_SOURCE_BINDING")
    for field in ("native_constructor_readback_verified", "native_f64_error_verified",
                  "native_model_readback_verified"):
        require(packet[field] is False, "BRIDGE_UNVERIFIED_NATIVE_CLAIM")
    require(packet["graph_sha256"] == index["graph_sha256"], "BRIDGE_GRAPH_BINDING")
    require(packet["eta_bits_hex"] == graph["eta_bits_hex"], "BRIDGE_ETA_WORD")
    require(packet["contract_digest"] == graph["context"]["reward_contract_digest"], "BRIDGE_CONTRACT")
    require(type(packet["entries"]) is list and
            [entry["state_id"] for entry in packet["entries"]] == sorted(solution["values"]),
            "BRIDGE_ENTRY_SET")
    terminal = next(entry for entry in packet["entries"] if entry["state_id"] == TERMINAL)
    require(terminal["value_bits_hex"] == "0000000000000000", "BRIDGE_TERMINAL_ZERO")
    require(packet["target_digest"] == native_target_digest(packet), "BRIDGE_TARGET_DIGEST")
    for entry in packet["entries"]:
        budget.check()
        expected = rounded_entry(entry["state_id"], solution["values"][entry["state_id"]])
        require(entry == expected, "BRIDGE_ROUNDING_CERTIFICATE")
    return dict(status="source_derived_packet_verified", native_constructor_executed=False,
                entry_count=len(packet["entries"]), target_digest=packet["target_digest"])


def assess_frozen_packet(graph, index, solution, packet, budget, trace):
    words = {entry["state_id"]: entry["value_bits_hex"] for entry in packet["entries"]}
    points = point_map(words)
    frozen = evaluate(graph, index, budget, trace, fixed_values=points)
    residuals, admissions = {}, {}
    for sid in index["order"]:
        residual = points[sid] - frozen["values"][sid]
        residuals[sid] = dict(interval=residual.record(),
            absolute_upper=ratio_text(Fraction(max(abs(residual.lo), abs(residual.hi)), im.SCALE)))
        choice = frozen["certificates"][sid]["action"]
        certificate = solution["certificates"][sid]
        admitted = choice is not None and choice == certificate["action"]
        admissions[sid] = dict(frozen_math_choice=choice, certified_against_Vstar=admitted,
                               optimal_certificate=certificate["status"],
                               native_precharge_gate_executed=False)
    max_error = max(Fraction(entry["abs_value_error_upper"]) for entry in packet["entries"])
    max_residual = max(Fraction(value["absolute_upper"]) for value in residuals.values())
    return dict(residuals=residuals, mathematical_action_admissions=admissions,
                max_continuation_error_upper=ratio_text(max_error),
                max_Bellman_residual_upper=ratio_text(max_residual),
                conditional_finite_rank_value_error_bound=ratio_text(3 * max_residual),
                native_numeric_error_bound=None, native_policy_regret_certified=False)


def bridge_mutations(packet):
    import copy
    out = []
    for name, code in (("missing_entry", "BRIDGE_ENTRY_SET"), ("wrong_eta_word", "BRIDGE_ETA_WORD"),
                       ("nonzero_terminal_with_rehashed_packet", "BRIDGE_TERMINAL_ZERO"),
                       ("wrong_target_digest", "BRIDGE_TARGET_DIGEST")):
        candidate = copy.deepcopy(packet)
        if name == "missing_entry":
            candidate["entries"].pop(0)
        elif name == "wrong_eta_word":
            candidate["eta_bits_hex"] = to_word(2.0)
        elif name == "wrong_target_digest":
            candidate["target_digest"] = "0" * 64
        else:
            next(e for e in candidate["entries"] if e["state_id"] == TERMINAL)["value_bits_hex"] = to_word(1.0)
            candidate["target_digest"] = native_target_digest(candidate)
        out.append((name, code, candidate))
    return out
