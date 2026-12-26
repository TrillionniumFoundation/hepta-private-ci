"""Real saved-artifact schemas. SOURCE ONLY; no top-level data access.

Future callers must preload these modules from verified real-origin bytes.
Parsing/normalizing laws is new counted scientific work when eventually run.
This file has NOT parsed any new world or checkpoint during preparation.
"""
from fractions import Fraction as F
from types import MappingProxyType
import json
import zlib

import exact_words as ew
import f32_coordinate_interval as rank32
import frozen_value_core as core
from planner_contracts import (Pin, ModelView, Family, PreparedLaw, World,
                               Floor, Context, need, digest)

FAMILY_RESULTS_SHA = "5ee65e47f1c4182ad38052b3bec9ced1601a1e4d0a9cf8aab0ac37b48c0356ce"
VALUE_CORE_SHA = "b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"
LAW_IDS = ("independent", "learned")


def unique_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    def bad(value):
        raise ValueError("nonfinite JSON constant " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False,
                      sort_keys=True, separators=(",", ":")).encode()


def one_gzip(raw, meter):
    decoder = zlib.decompressobj(31)
    cap = meter.limits.max_plain_bytes
    out = decoder.decompress(raw, cap + 1)
    need(len(out) <= cap and decoder.eof and not decoder.unused_data and
         not decoder.unconsumed_tail, "one bounded complete gzip member")
    meter.take("decompressed_bytes", len(out))
    return out


def f64_fraction(word):
    need(ew.finite(word), "finite exact original F64")
    sign, exponent, fraction = word >> 63, (word >> 52) & 2047, word & ((1 << 52)-1)
    if exponent == 0:
        value = F(fraction, 1 << 1074)
    else:
        mantissa, shift = (1 << 52) | fraction, exponent - 1075
        value = F(mantissa << shift) if shift >= 0 else F(mantissa, 1 << -shift)
    return -value if sign else value


def exact_unlift_f32(word):
    """Integer inverse on the exact F32-in-F64 image, including signed zero.
    No RN/cast. Reject an original F64 parameter which is not a stored F32 lift.
    """
    need(ew.finite(word), "finite parent word")
    sign, e, f = (word >> 63) << 31, (word >> 52) & 2047, word & ((1 << 52)-1)
    if e == 0 and f == 0:
        candidate = sign
    elif 897 <= e <= 1150:
        need(f & ((1 << 29)-1) == 0, "exact normal F32 image")
        candidate = sign | ((e-896) << 23) | (f >> 29)
    else:
        need(874 <= e <= 896, "exact subnormal F32 exponent")
        k = e-874
        shift = 52-k
        mantissa = (1 << 52) | f
        need(mantissa & ((1 << shift)-1) == 0, "exact subnormal F32 image")
        candidate = sign | (mantissa >> shift)
    need(ew.exact_f32_lift(candidate) == word, "integer inverse complete word check")
    return candidate


def model_view(pin, raw, meter):
    model = unique_json(one_gzip(pin.check(raw), meter))
    need(type(model) is dict and model.get("schema") == "joint-policy-v1" and
         model.get("head_dimensions") == [85,48,4] and
         model.get("public_dimensions") == 43 and model.get("n_grid") == 31 and
         model.get("family") != "gru", "original analytic Actor schema")
    net = model.get("network")
    need(type(net) is dict and set(net) == {"w1","b1","w2","b2"}, "four-array network")
    need(type(net["w1"]) is list and len(net["w1"]) == 48 and
         all(type(r) is list and len(r) == 85 for r in net["w1"]) and
         type(net["b1"]) is list and len(net["b1"]) == 48 and
         type(net["w2"]) is list and len(net["w2"]) == 4 and
         all(type(r) is list and len(r) == 48 for r in net["w2"]) and
         type(net["b2"]) is list and len(net["b2"]) == 4, "complete network shapes")
    numbers = [v for row in net["w1"] for v in row] + net["b1"]
    numbers += [v for a in range(4) for v in net["w2"][a] + [net["b2"][a]]]
    meter.take("model_projection_intents")
    counter = {"original_numeric_words_encoded": 0}
    words, values = [], []
    for value in numbers:
        meter.take("model_words_projected")
        word = ew.encode_original_number(value, counter)
        words.append(word.to_bytes(8,"little"))
        values.append(meter.fraction(f64_fraction(word)))
    need(len(words) == counter["original_numeric_words_encoded"] == 4324,
         "complete original model projection")
    meter.take("model_projection_returns")
    return ModelView(pin, b"".join(words), tuple(values), canonical(model))


def family_set(pin, raw, parent, chosen, cover_pin, meter):
    need(pin.sha256 == FAMILY_RESULTS_SHA, "the original saved147-family artifact")
    obj = unique_json(pin.check(raw))
    rows = obj["families"]
    need(type(rows) is list and len(rows) == 147 and
         [r["coordinate"] for r in rows] == list(range(147)), "original full Q-only family axes")
    need(type(chosen) is list and chosen and len(chosen) == len(set(chosen)) and
         all(type(j) is int and 0 <= j < 147 for j in chosen), "predeclared Q147 subset; B49 excluded")
    families = []
    for j in chosen:
        row = rows[j]
        need(row["empty"] is False, "no substitution for a selected empty family")
        iv = row["complete_F32_interval"]
        need(iv["empty"] is False, "complete saved nonempty rank interval")
        lo, hi = iv["lower_rank"], iv["upper_rank"]
        need(type(lo) is int and type(hi) is int and 0 <= lo <= hi <= rank32.LAST_RANK,
             "finite continuous numerical rank domain")
        need(rank32.rank_word(lo) == int(iv["lower_word"],16) and
             rank32.rank_word(hi) == int(iv["upper_word"],16), "saved rank endpoint identities")
        # External provenance must tie this parent to the original family
        # analysis; metadata SHA alone is not an all-rank structural proof.
        word64 = ew.u64(parent.projection[(4128+j)*8:(4129+j)*8])
        meter.take("parent_F32_image_checks")
        original = exact_unlift_f32(word64)
        families.append(Family(j,lo,hi,original,pin,cover_pin))
        meter.take("families_admitted")
    return tuple(families)


def prepare_world(spec, pins, raws, meter, journal):
    role = spec["raw_world_role"]
    pin = pins[role]
    world = unique_json(one_gzip(pin.check(raws[role]), meter))
    need(type(world) is dict and set(world) == {"masks","public","raw_laws","root","states"},
         "actual saved world gzip schema")
    need(type(world["root"]) is int and type(world["states"]) is list and
         0 <= world["root"] < len(world["states"]) and
         type(world["raw_laws"]) is dict and set(world["raw_laws"]) == set(LAW_IDS),
         "complete state axes and two separately fixed laws")
    wid = spec["world_id"]
    need(type(wid) is str and 0 < len(wid) <= 96 and
         all(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in wid),
         "bounded frozen world identity")
    meter.take("states_admitted", len(world["states"]))
    need(meter.counts["states_admitted"] <= meter.limits.max_states_total, "total frozen state bound")
    laws = []
    for law_id in LAW_IDS:
        journal.event({"stage":"prepare_fixed_law","phase":"ENTER",
                       "world":wid,"law":law_id,"raw_sha256":pin.sha256})
        meter.take("law_prepare_intents")
        raw_edges = world["raw_laws"][law_id]["edges"]
        need(type(raw_edges) is list and len(raw_edges) == len(world["states"]) <= 25000,
             "original bounded state extent before normalization")
        edge_reservation = 0
        for rows in raw_edges:
            need(type(rows) is list and len(rows) == 3, "original three continuation rows")
            for row in rows:
                meter.take("law_structure_rows_inspected")
                need(type(row) is list and len(row) <= 64, "bounded edge rows before rational work")
                edge_reservation += len(row)
        meter.take("law_prepare_state_reservations",len(raw_edges))
        meter.take("law_prepare_edge_reservations",edge_reservation)
        count = {}
        law = core.prepare_law(world["raw_laws"][law_id],world["states"],world["masks"],count)
        # Original <=25000x3x64 preparation is new work, not free metadata.
        # The final wrapper must also bound CPU/AS while that call is in flight.
        meter.take("prepared_all_action_edges",count["all_action_edges_validated"])
        meter.take("prepared_law_states",law["n"])
        for row in law["rewards"]:
            for value in row: meter.fraction(value)
        for rows in law["edges"]:
            for row in rows:
                for p, _, fee in (() if row is None else row):
                    meter.fraction(p); meter.fraction(fee)
        receipt = journal.save("prepared/"+wid+"/"+law_id+".json",core.pack_law(law))
        laws.append(PreparedLaw(wid,law_id,MappingProxyType(law),pin,receipt))
        meter.take("law_prepare_returns")
        journal.event({"stage":"prepare_fixed_law","phase":"RETURN","world":wid,"law":law_id,
                       "record_sha256":receipt.sha256,"original_core_counts":count})
    roles = spec["head_input_roles"]
    need(type(roles) is list and len(roles) == len(set(roles)) and len(roles) >= 4,
         "H48/forward50/masks/row-identity roles required")
    return World(wid,world["root"],laws[0].core["masks"],tuple(laws),
                 pins[spec["observation_identity_role"]],pin,tuple(pins[r] for r in roles))


def admit_context(plan_pin, plan_raw, raw_by_role, provenance, meter, journal):
    """No call during source preparation. All role maps and selected families
    are frozen before execution, never discovered from current performance.
    """
    spec = unique_json(plan_pin.check(plan_raw))
    need(spec["schema"] == "hepta-interval-value-plan-source-v1" and
         spec["mode"] == "research_exact_value_l2" and spec["parameter_scope"] == "Q147_one_coordinate",
         "only explicit Q-only research objective implemented; no B49/Reset/body")
    pins = {r["role"]:Pin(r["role"],r["bytes"],r["sha256"]) for r in spec["artifacts"]}
    need(len(pins) == len(spec["artifacts"]) and set(pins) == set(raw_by_role),
         "complete artifact role map, no unbound files")
    for role, pin in pins.items():
        need(pin.size <= meter.limits.max_artifact_bytes, "single input cap")
        meter.take("input_bytes_verified",pin.size)
        pin.check(raw_by_role[role])
    need(pins[spec["value_core_role"]].sha256 == VALUE_CORE_SHA, "unchanged actual value core")
    # Required before any model projection, law normalization or new bound.
    raw_admission = provenance.verify_raw_inputs(plan_pin,spec,tuple(pins.values()),raw_by_role)
    journal.event({"stage":"raw_input_admission","phase":"RETURN",
                   "receipt_sha256":raw_admission.sha256})
    parent_role, ref_role = spec["parent_checkpoint_role"],spec["reference_checkpoint_role"]
    parent = model_view(pins[parent_role],raw_by_role[parent_role],meter)
    reference = model_view(pins[ref_role],raw_by_role[ref_role],meter)
    families = family_set(pins[spec["family_results_role"]],raw_by_role[spec["family_results_role"]],
                          parent,spec["selected_coordinates"],pins[spec["family_cover_role"]],meter)
    ws = spec["worlds"]
    need(0 < len(ws) <= meter.limits.max_worlds and len({w["world_id"] for w in ws}) == len(ws),
         "bounded complete ordered worlds")
    worlds = tuple(prepare_world(w,pins,raw_by_role,meter,journal) for w in ws)
    floor_pin = pins[spec["floor_role"]]
    floor_obj = unique_json(raw_by_role[spec["floor_role"]])
    need(floor_obj["schema"] == "hepta-bound-value-floors-v1", "explicit baseline-floor export required")
    valid = {(w.world_id,l.law_id):l.core["n"] for w in worlds for l in w.laws}
    floors, seen = [], set()
    for row in floor_obj["floors"]:
        key = row["world_id"],row["law_id"],row["state"]
        need(key not in seen and key[:2] in valid and type(key[2]) is int and
             0 <= key[2] < valid[key[:2]], "unique complete protection identity")
        seen.add(key)
        need(type(row["value_exact"]) is str, "exact saved floor rational")
        floors.append(Floor(*key,meter.fraction(F(row["value_exact"])),floor_pin))
    need(floors, "explicit nonempty protection set")
    gates = tuple(spec["required_point_hard_gates"])
    mandatory = {"original46686","full196_R4","original_outer_box","complete_checkpoint_identity",
                 "ndu_contribution_envelope_objective_generation","ndu_complete_required_organs",
                 "ndu_complete_axes_policy_normalization","ndu_hard_feasibility_risk_resource"}
    need(len(gates) == len(set(gates)) and mandatory <= set(gates), "original hard gates retained")
    context = Context(plan_pin,digest(spec["context_digest"]),parent,reference,families,worlds,
                      tuple(floors),raw_admission,pins[spec["uniform_numeric_domain_role"]],
                      pins[spec["native_implementation_role"]],pins[spec["ndu_hard_gate_contract_role"]],
                      gates,tuple(pins.values()))
    # Consumer verifies original563a parent, same-call observations, old actual
    # all-rank proof, required sources/profile and the COMPLETE scalar domain.
    final = provenance.admit_context(context)
    journal.event({"stage":"context_admission","phase":"RETURN","receipt_sha256":final.sha256})
    return context,spec
