"""Only live complete generations determine each round's exact score state."""
from hashlib import sha256
from fractions import Fraction as Q
import natural400_core as core
from constant_image_proposal import Row
from image_coordinate_proposal import State, COORDINATES, admit
from nhp_contract import INDICES

def make_state(owner, stage, batch, targets, baseline):
    tree = stage["tree"]
    if type(tree) is not core.Tree:
        raise TypeError("Actual complete live static Tree required")
    owner.validate(); tree.validate(); batch.validate(); baseline.validate()
    if (tree.owner.identity != owner.identity or not tree.static or set(tree.nodes) != {()}
            or len(tree.packets) != 8 or tree.input_tape.embedding.tobytes() != batch.embedding.tobytes()
            or tuple(p.identity for p in tree.packets) != baseline.packet_identities
            or batch.indices != INDICES or type(targets) is not tuple or len(targets) != 8):
        raise ValueError("One current owner, original eight observations and post-generation target law")
    scored = stage["scores"]
    if scored["tree_binding"]["core_tree_identity"] != tree.identity:
        raise ValueError("Hard scores belong to another current tree")
    scores = scored["exact_hard_scores"][()]
    emissions = stage["emissions"][()]
    if len(scores) != 8 or len(emissions) != 8:
        raise ValueError("Complete eight actual outputs and scores")
    by_coordinate = []
    identities = []
    for coordinate in COORDINATES:
        rows = []
        for i, (packet, score, emitted, target) in enumerate(zip(tree.packets, scores, emissions, targets)):
            quality = score["quality"]["per_modality"]
            if (score["observation_identity"] != packet.identity
                    or emitted["observation_identity"] != packet.identity
                    or score["target_identity"] != sha256(repr(target).encode()).hexdigest()
                    or type(quality) is not tuple or len(quality) != 4
                    or any(type(q) is not Q for q in quality)
                    or sum(quality, Q())/8 + min(quality)/2 != score["gross_quality"]
                    or score["quality"]["joint"] != score["gross_quality"]):
                raise ValueError("Exact all-four qualities and original target identity required")
            tariff = score["fees"]
            if (tariff["mode"] != "static" or tariff["depth"] != 0
                    or tariff["abstract_path_units"] != 15):
                raise ValueError("The actual static15 cost profile is fixed")
            missing = coordinate in packet.memories[1].missing
            if not missing:
                raise ValueError("A fixed candidate coordinate is visible in a training row")
            rows.append(Row(quality[1], (quality[0], quality[2], quality[3]),
                emitted["decoded"][1][1][coordinate], target[1][1][coordinate],
                missing, tariff["external_total_fee"]))
            if coordinate == COORDINATES[0]:
                identities.append({"row": i, "bank_index": INDICES[i], "packet": packet.identity,
                    "emission": score["emission_identity"], "target": score["target_identity"],
                    "fee": tariff, "actual_gross": score["gross_quality"]})
        by_coordinate.append(tuple(rows))
    law_identity = sha256(repr(tuple(x["target"] for x in identities)).encode()).hexdigest()
    state = State(tuple(by_coordinate), owner.identity, tree.identity, law_identity, baseline.identity())
    admit(state)
    return {"state": state, "rows": tuple(identities), "tree_identity": tree.identity,
        "owner_identity": owner.identity, "batch_identity": batch.identity,
        "target_law_identity": law_identity, "baseline_binding_identity": baseline.identity(),
        "coordinates": COORDINATES, "input_identity": tree.input_tape.identity,
        "state_identity": tree.nodes[()].state_identity,
        "readout_identity": tree.nodes[()].readout_tape.identity,
        "complete_features_f64le": tree.nodes[()].readout_tape.output.tobytes(),
        "new_target_reads": 0, "new_codec_calls": 0}
