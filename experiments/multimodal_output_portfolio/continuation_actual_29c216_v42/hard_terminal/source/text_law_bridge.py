"""A new conditional two-output law on the ACTUAL GC terminal.

Library only. It is not the 72-payload producer, a target-release authority,
a sampler, an IEEE gradient, or an origin-admission substitute. The caller
must independently admit the real graph, the new 144-payload generation seal,
the old exposed target release and all original returns before use.
"""
from fractions import Fraction
import math
import numpy as np
import gc_contract as C
import gc_cells
import natural400_media as media
import text_block
from natural400_common import owned, checked
from modal_recording import codec_hooks, cost

PROFILE = "ndu.text-slot0.two-output-law.library.v1"
GENERATION_SCHEMA = "ndu.text-slot0.36-bundle-144-payload.v1"
ETA = 4.0
VIEW_FIELDS = {"key", "identity", "base_identity", "owner_identity", "packet_identity",
               "parent_identity", "physical_identity", "flow_identity", "state", "raws",
               "outputs", "path_budget", "event_identity", "time"}


def _outputs(node):
    if type(node["outputs"]) is not tuple or len(node["outputs"]) != 4:
        raise ValueError("The four complete actual outputs")
    for value, shape in zip(node["outputs"], C.SHAPES):
        checked(value, shape, "Actual node output")


def _support(record, node):
    if type(node) is not dict or set(node) != VIEW_FIELDS:
        raise ValueError("The original gc_forward.terminal_view, not a fabricated old Frame or live handle")
    fields = {"schema", "packet_identity", "key", "origin_node_identity",
              "position", "ascii", "identity"}
    if type(record) is not dict or set(record) != fields:
        raise ValueError("Complete frozen public-input support")
    bare = {k: v for k, v in record.items() if k != "identity"}
    if (record["schema"] != PROFILE + ".support"
            or C.value_identity("text-law.support", bare) != record["identity"]
            or record["packet_identity"] != node["packet_identity"]
            or record["key"] != node["key"]
            or type(record["position"]) is not int or not 0 <= record["position"] < 63
            or type(record["ascii"]) is not tuple or len(record["ascii"]) != 2
            or any(type(c) is not int or not 33 <= c <= 126 for c in record["ascii"])
            or record["ascii"][0] == record["ascii"][1]):
        raise ValueError("Same packet/node-key and immutable two-character support")
    C.sha(record["origin_node_identity"], "Public pre-target support node")
    C.sha(node["identity"], "Actual current terminal node")
    _outputs(node)
    return record


def freeze_support(packet, node, *, retain):
    """Run at the original endpoint before any new target-body read; never at trial."""
    if packet.identity != node["packet_identity"]:
        raise ValueError("Actual ordered public packet")
    selected = C.call(retain, "text-law.public_positions", text_block.positions, packet)
    if len(selected) != 4:
        raise ValueError("This narrow profile requires the four actual T slots")
    _outputs(node)
    position = selected[0]
    logits = tuple(float(node["outputs"][0][position, c]) for c in range(33, 127))
    if any(not math.isfinite(x) or abs(x) > 256.0 for x in logits):
        raise ValueError("Predeclared finite logit domain")
    classes = tuple(33 + c for c in sorted(range(94), key=lambda c: (-logits[c], c))[:2])
    result = {"schema": PROFILE + ".support", "packet_identity": packet.identity,
              "key": node["key"], "origin_node_identity": node["identity"],
              "position": position, "ascii": classes}
    result["identity"] = C.value_identity("text-law.support", result)
    C.keep(retain, "text-law.public_support.return", result)
    return _support(result, node)


def forced_outputs(node, support, outcome):
    """One explicit categorical outcome, not a differentiable operation."""
    _support(support, node)
    if type(outcome) is not int or outcome not in (0, 1):
        raise ValueError("Fixed two-outcome enumeration")
    text = np.array(node["outputs"][0], dtype="<f8", order="C", copy=True)
    pos, character = support["position"], support["ascii"][outcome]
    text[pos, 33:127] = 0.0
    text[pos, character] = 1.0
    # Non-text outputs remain the original objects, not recomputed copies.
    return (owned(text), *node["outputs"][1:])


def emit_pair(packet, node, support, *, recorder, retain):
    """The original media producer is called twice, with both complete returns retained."""
    _support(support, node)
    if packet.identity != node["packet_identity"]:
        raise ValueError("The same actual public input")
    items = []
    for outcome in (0, 1):
        outputs = C.call(retain, "text-law.forced_outputs", forced_outputs,
                         node, support, outcome)
        with codec_hooks(recorder):
            emitted = recorder.call("text-law.original_compose", cost(compose=1),
                                    media.compose, packet, outputs)
        value = {"schema": PROFILE + ".sample", "node_identity": node["identity"],
                 "base_output_identity": C.value_identity("text-law.base-output", node["outputs"]),
                 "packet_identity": packet.identity, "key": node["key"],
                 "support_identity": support["identity"], "outcome": outcome,
                 "ascii": support["ascii"][outcome], "outputs": outputs,
                 "output_identity": C.value_identity("text-law.sample-output", outputs),
                 "emitted": emitted}
        receipt = C.keep(retain, "text-law.complete_sample.return", value)
        if (emitted["observation_identity"] != packet.identity or emitted["target_accesses"] != 0
                or emitted["complete_heads_consumed"] != 4 or len(emitted["payloads"]) != 4
                or emitted["decoded"][0][0] is not True
                or emitted["decoded"][0][1][support["position"]] != value["ascii"]):
            raise ValueError("Complete original generated and decoded outcome")
        items.append({"value": value, "receipt": receipt})
    if items[0]["value"]["emitted"]["payloads"][1:] != items[1]["value"]["emitted"]["payloads"][1:]:
        raise ValueError("Forcing one text byte must leave all three numeric payloads identical")
    t0, t1 = (x["value"]["emitted"]["decoded"][0][1] for x in items)
    pos = support["position"]
    if len(t0) != len(t1) or t0[:pos] != t1[:pos] or t0[pos + 1:] != t1[pos + 1:]:
        raise ValueError("Only the declared observed-length text byte may differ")
    return tuple(items)


def score_pair(packet, node, support, emitted, targets, generation, release, *, recorder, retain):
    """Consumes ALREADY admitted targets; this function neither reads nor authorizes them."""
    _support(support, node)
    if (generation.get("schema") != GENERATION_SCHEMA or generation.get("bundles") != 36
            or generation.get("payloads") != 144 or generation.get("full_typed_readback_passed") is not True
            or release.get("generation_identity") != generation.get("identity")
            or release.get("old_exposed_development_targets_only") is not True):
        raise ValueError("The new complete generation and independently admitted old-target release")
    for name in ("identity", "source_manifest_sha256"):
        C.sha(generation[name], "Generation " + name)
    if type(emitted) is not tuple or len(emitted) != 2:
        raise ValueError("Two complete already sealed outcomes")
    scores = []
    for outcome, item in enumerate(emitted):
        v = item["value"]
        if (v["node_identity"] != node["identity"] or v["support_identity"] != support["identity"]
                or v["base_output_identity"] != C.value_identity("text-law.base-output", node["outputs"])
                or v["packet_identity"] != packet.identity or v["outcome"] != outcome
                or v["ascii"] != support["ascii"][outcome]
                or v["output_identity"] != C.value_identity("text-law.sample-output", v["outputs"])):
            raise ValueError("Source graph, actual sampled outputs and support must join")
        with codec_hooks(recorder):
            hard = recorder.call("text-law.original_hard_reward", cost(),
                                 media.exact_reward, packet, v["emitted"], targets)
        bound = {"node_identity": node["identity"], "packet_identity": packet.identity,
                 "key": node["key"], "support_identity": support["identity"],
                 "outcome": outcome, "hard": hard, "sample_receipt": item["receipt"],
                 "generation_identity": generation["identity"], "generation_receipt": generation["receipt"],
                 "release_receipt": release["receipt"]}
        receipt = C.keep(retain, "text-law.complete_hard_return", bound)
        q = hard["per_modality"]
        if (type(q) is not tuple or len(q) != 4
                or any(type(x) is not Fraction or not 0 <= x <= 1 for x in q)
                or type(hard["joint"]) is not Fraction
                or hard["joint"] != (sum(q, Fraction()) / 4 + min(q)) / 2
                or hard["quality_is_exact_rational"] is not True or hard["soft_gradient_claimed"] is not False):
            raise ValueError("The original four exact hard qualities and mean/min joint")
        scores.append({"value": bound, "receipt": receipt})
    return tuple(scores)


def terminal(node, support, scores, definitions, source_sha, *, retain):
    """GC-compatible five-column local boundary for the NEW output-law objective.

Full origin/144-seal admission is a caller obligation, not inferred from hashes.
The values are explicitly F64 CE words projected to Fraction, not exact real CE.
"""
    _support(support, node)
    if type(definitions) is not tuple or len(definitions) != 5:
        raise ValueError("Five versioned objective definitions")
    for d in definitions:
        C.sha(d, "New definition")
    C.sha(source_sha, "New provider source")
    if type(scores) is not tuple or len(scores) != 2:
        raise ValueError("Two complete original hard outcomes")
    hard = []
    for outcome, item in enumerate(scores):
        v = item["value"]
        if (v["node_identity"] != node["identity"] or v["packet_identity"] != node["packet_identity"]
                or v["key"] != node["key"] or v["support_identity"] != support["identity"]
                or v["outcome"] != outcome):
            raise ValueError("Same actual point and ordered original hard scores")
        values = (v["hard"]["joint"], *v["hard"]["per_modality"])
        if len(values) != 5 or any(type(x) is not Fraction or not 0 <= x <= 1
                                  or max(x.numerator.bit_length(), x.denominator.bit_length()) > 4096
                                  for x in values):
            raise ValueError("Original exact gross hard values")
        if values[0] != (sum(values[1:], Fraction()) / 4 + min(values[1:])) / 2:
            raise ValueError("The same original mean/min joint")
        hard.append(values)
    if hard[0][2:] != hard[1][2:]:
        raise ValueError("Identical I/A/V payloads and targets must have identical exact qualities")
    pos = support["position"]
    logits = owned(np.asarray([node["outputs"][0][pos, c] for c in support["ascii"]], dtype="<f8"))
    if any(not math.isfinite(float(x)) or abs(float(x)) > 256.0 for x in logits):
        raise ValueError("The predeclared logit domain")
    cells = []; derivatives = []; values = []
    for column in range(5):
        if hard[0][column] == hard[1][column]:
            # An exact real CE identity, not clipping or a rounded raw-zero subtraction.
            # Equal I/A/V payloads force these three branches. Text may also tie.
            identity = {"kind": "exact_equal_payoff_identity", "eta": ETA,
                        "value": hard[0][column], "original_hard_pair": (hard[0][column], hard[1][column]),
                        "logit_bar": (Fraction(0), Fraction(0)), "CE_calls": 0}
            C.keep(retain, "text-law.equal_payoff." + C.COLUMNS[column], identity)
            values.append(hard[0][column]); cells.append(identity)
            derivatives.append(C.boundary(C.zeros_boundary()))
            continue
        words = owned(np.asarray([float(hard[j][column]) for j in range(2)], dtype="<f8"))
        cell = gc_cells.evaluate(logits, words, normalized=True, retain=retain,
                                 label="text-law.ce." + C.COLUMNS[column])
        pb = C.call(retain, "text-law.local_logit_vjp." + C.COLUMNS[column], gc_cells.pullback, cell)
        b = C.zeros_boundary()
        b["output"][0][pos, support["ascii"][0]] = pb["log_mass"][0]
        b["output"][0][pos, support["ascii"][1]] = pb["log_mass"][1]
        derivatives.append(C.boundary(b)); cells.append(cell)
        value = float(cell["value"])
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("No blind clipping of a CE value outside the common terminal box")
        values.append(Fraction.from_float(value))
    result = {"node_identity": node["identity"], "definitions": definitions,
              "provider_source_sha256": source_sha, "values": tuple(values),
              "derivatives": tuple(derivatives), "kinds": ("declared_smooth_terminal",) * 5,
              "hard_gradient": False,
              "scope": "New fixed-two-output law: probability VJP at retained numeric payoff/law words; no argmax/codec/IEEE gradient or uniform error bound; the exact mathematical return path is complete only on the declared 94-bias family"}
    C.keep(retain, "text-law.terminal.complete_return", {"terminal": result, "support": support,
        "original_hard_outcomes": scores, "CE_cells": tuple(cells),
        "real_hard_Fraction_values": tuple(hard), "fees_added_here": Fraction(0),
        "generation_rate_or_hardware_saving_claimed": False,
        "exact_equal_payoff_branch_used_per_column": tuple(x.get("kind") == "exact_equal_payoff_identity" for x in cells)})
    return result
