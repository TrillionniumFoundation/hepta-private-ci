"""Exact real gate-box law decomposition; no numerical evaluator calls.

Every corner is retained. NDU vertex dominance needs fixed payoffs,
a common inverse domain, and the separately declared common-cost target.
"""
from fractions import Fraction as Q
from itertools import product
from allocation_control import mask_law, binding, rational

WORK_BITS = 131072
NAMES = ("weight_0", "image_rate_0", "speech_rate_0",
         "image_rate_1", "speech_rate_1")

class GateBoxRefusal(ValueError):
    pass

def need(value, message):
    if not value:
        raise GateBoxRefusal(message)

def work(value):
    need(type(value) is Q, "exact working Fraction")
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
         <= WORK_BITS, "gate-box working rational cap")
    return value

def validate_box(box):
    need(type(box) is tuple and len(box) == 5, "five exact gate intervals")
    checked = []
    for row in box:
        need(type(row) is tuple and len(row) == 2, "two interval endpoints")
        lo, hi = (rational(v) for v in row)
        need(0 <= lo <= hi <= 1, "unit ordered gate interval")
        checked.append((lo, hi))
    return tuple(checked)

def vertices(box):
    """Canonical full corner set with degenerate axes deduplicated."""
    box = validate_box(box)
    bits = tuple((0,) if lo == hi else (0, 1) for lo, hi in box)
    return tuple({"id": "G" + "".join(map(str, labels)),
                  "bits": labels,
                  "gate": tuple(row[bit] for row, bit in zip(box, labels))}
                 for labels in product(*bits))

def exact_gate_law_mixture(box, gate, state, x, target_binding, journal):
    """Exact normalized mixture of every corner law on one state."""
    need(type(journal) is dict and not journal, "fresh caller-retained journal")
    journal.update(status="STARTED", first_error=None, corners=[],
                   mask_law_calls_started=0, mask_law_calls_completed=0,
                   risk_calls=0, H_calls=0, model_calls=0, provider_calls=0,
                   parameter_writes=0)
    try:
        target = binding(target_binding)
        box = validate_box(box)
        journal.update(binding=target, box=box)
        need(type(gate) is tuple and len(gate) == 5, "five exact gate coordinates")
        gate = tuple(rational(v) for v in gate)
        need(all(lo <= v <= hi for v, (lo, hi) in zip(gate, box)),
             "gate belongs to declared real box")
        journal["gate"] = gate
        positions = tuple(Q(0) if lo == hi else work((v-lo)/(hi-lo))
                          for v, (lo, hi) in zip(gate, box))
        journal["positions"] = positions
        corner_set = vertices(box)
        journal["expected_corner_ids"] = tuple(v["id"] for v in corner_set)
        base_journal = {}
        journal["base_law_journal"] = base_journal
        journal["mask_law_calls_started"] += 1
        base = mask_law((gate[0], 1-gate[0]),
                        ((gate[1],gate[2]),(gate[3],gate[4])),
                        state, x, target, base_journal)
        journal["mask_law_calls_completed"] += 1
        if base["status"] == "DIRECT_STOP_REQUIRED":
            journal["status"] = "DIRECT_STOP_REQUIRED"
            return {"status":"DIRECT_STOP_REQUIRED", "binding":target,
                    "state":state, "continue_values_evaluated":0}
        for vertex in corner_set:
            row = {**vertex, "status":"STARTED", "law_journal":{}}
            journal["corners"].append(row)
            weight = Q(1)
            for bit, t, (lo, hi) in zip(vertex["bits"], positions, box):
                factor = Q(1) if lo == hi else (t if bit else 1-t)
                weight = work(weight*factor)
            row["raw_mixture_weight"] = weight
            g = vertex["gate"]
            journal["mask_law_calls_started"] += 1
            law = mask_law((g[0],1-g[0]), ((g[1],g[2]),(g[3],g[4])),
                           state, x, target, row["law_journal"])
            journal["mask_law_calls_completed"] += 1
            need(law["status"] == "DECLARED_REAL_MASK_LAW"
                 and law["legal_masks"] == base["legal_masks"],
                 "common full corner event index")
            row.update(status="COMPLETE", law=law,
                       conditional_mixture_weight=work(
                           work(weight*law["normalizer"])/base["normalizer"]))
        rows = journal["corners"]
        need(work(sum(r["raw_mixture_weight"] for r in rows)) == 1,
             "raw corner weights normalize exactly")
        need(work(sum(r["conditional_mixture_weight"] for r in rows)) == 1,
             "conditioned corner weights normalize exactly")
        raw = tuple(work(sum(work(r["raw_mixture_weight"]*
                                 r["law"]["raw_probabilities"][k]) for r in rows))
                    for k in range(4))
        conditional = tuple(work(sum(work(r["conditional_mixture_weight"]*
                                         r["law"]["probabilities"][k]) for r in rows))
                            for k in range(len(base["probabilities"])))
        need(raw == base["raw_probabilities"], "full raw multilinear identity")
        need(conditional == base["probabilities"], "normalized corner-law identity")
        result = {"status":"EXACT_DECLARED_REAL_GATE_LAW_DECOMPOSITION",
                  "binding":target, "state":state, "allocation":(x,1-x),
                  "box":box, "gate":gate, "coordinate_order":NAMES,
                  "corner_ids":tuple(r["id"] for r in rows),
                  "corner_gates":tuple(r["gate"] for r in rows),
                  "raw_weights":tuple(r["raw_mixture_weight"] for r in rows),
                  "conditional_weights":tuple(r["conditional_mixture_weight"] for r in rows),
                  "base_law":base, "raw_reconstructed":raw,
                  "conditional_reconstructed":conditional,
                  "all_corners_retained":True,
                  "original_machine_domain_established":False,
                  "NDU_dominance_requires_separate_fixed_target_theorem":True,
                  "shared_neural_parameter_realizability_established":False}
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED",
                       first_error={"type":type(error).__name__, "message":str(error)})
        raise
