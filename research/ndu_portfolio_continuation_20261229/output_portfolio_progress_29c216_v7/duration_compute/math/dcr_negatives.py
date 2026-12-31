"""Independent complete mutation reconstruction and exact registered rejection."""
from fractions import Fraction
import dc_contract as K
import dc_registry as Registry
import q4_read_exact as R
import q4_read_graph as RG
import dcr_control as C
import dcr_directions as D
import dcr_main as Main

EXPECTED_PATHS = (
    "P00_own.gamma", "P00_own/x0/root::A", "P00_own/x0/root::A", "P00_own/x0/root::A",
    "P00_own/x0/root::reset", "x0/root/reset.clock", "x0/root/reset.b",
    "x0/root/A/e0.complete_ledger", "x0/root/A/e0.complete_ledger", "x0/root.complete_actions",
    "x0/root::A.complete_seeds", "x0/root/A/e0.dz", "x0/root.full_nominal_decomposition",
    "x0/root.full_nominal_decomposition", "candidate.complete_registered_new_objective",
    "candidate.complete_registered_new_objective")


def reconstruct(base, path, operation):
    parents, item = [], base
    for key in path:
        parents.append((item, key)); item = item[key]
    if operation == "old_discount": child = {"q": ["4", "5"]}
    elif operation == "zero": child = {"q": ["0", "1"]}
    elif operation == "compute_only": child = {"q": ["1", "2000"]}
    elif operation == "quarter": child = {"q": ["1", "4"]}
    elif operation == "refund": child = 8
    elif operation == "zero_law": child = [{"q": ["0", "1"]}] * 4
    elif operation == "psi_for_q": child = base["nodes"]["x0/root"]["seeds"]["centered_psi"]
    elif operation == "double":
        q = R.E.rational(item["q"], "negative.operand")
        child = {"q": R.E.wire(q + q, "negative.twice")}
    elif operation == "drop_last": child = list(item[:len(item) - 1])
    elif operation == "unregistered": child = "not_registered"
    else: raise R.E.Rejected("NEGATIVE_OPERATION", "negative", "Only registered mutation")
    for parent, key in reversed(parents):
        copied = dict(parent) if type(parent) is dict else list(parent)
        copied[key] = child; child = copied
    return child


def verify(read_raw, pins, points, guard):
    cache = {}
    def get(name):
        raw = read_raw(name)
        R.equal(K.pin(raw), pins[name], "negative.current_original." + name)
        if name not in cache:
            wire = R.E.parse(raw, K.FILE_CAP)
            R.need(R.E.encode(wire) == raw, "FULL_CANONICAL_ORIGINAL", name)
            cache[name] = (wire, R.unpack(wire))
        return raw, cache[name][0], cache[name][1]
    graph = get("P00.GRAPH.json")[2]
    own = get("P00.OWN.json")[2]
    raw_index = read_raw("NEGATIVE_INDEX.json")
    R.equal(K.pin(raw_index), pins["NEGATIVE_INDEX.json"], "negative.index_pin")
    index = R.E.parse(raw_index, K.FILE_CAP)
    R.fields(index, ("schema", "cases", "count", "status", "actual"), "negative.index")
    R.equal(index["schema"], "ndu.q4.duration-compute-negative-index.v1", "negative.schema")
    R.equal(index["count"], 16, "negative.count")
    R.equal(index["status"], "CREATED_NOT_VERIFIED", "negative.creation_not_qualification")
    R.equal(index["actual"], None, "negative.actual")
    R.need(type(index["cases"]) is list and len(index["cases"]) == 16, "FULL_NEGATIVE_REGISTER", "negative")
    reviewed = []
    for spec, saved, expected_path in zip(Registry.NEGATIVE_SPECS, index["cases"], EXPECTED_PATHS):
        guard()
        name, route, base_name, path, operation = spec
        base_raw, base_wire, unused_decoded = get(base_name)
        expected_raw = R.E.encode(reconstruct(base_wire, path, operation))
        actual_raw = read_raw(name + ".json")
        R.need(actual_raw == expected_raw and actual_raw != base_raw, "EXACT_COMPLETE_NON_NOOP", name)
        R.equal(K.pin(actual_raw), pins[name + ".json"], name + ".actual_pin")
        expected_record = {"id": name, "route": route, "base": base_name, "base_pin": K.pin(base_raw),
            "path": list(path), "operation": operation, "file": name + ".json", "pin": K.pin(actual_raw),
            "full_original_mutation": True, "non_noop": True}
        R.equal(saved, expected_record, name + ".complete_lineage")
        mutant = R.unpack(R.E.parse(actual_raw, K.FILE_CAP))
        observed = None
        try:
            if route == "value": C.table(graph, mutant, Fraction(1, 2), "P00_own", graph["fixed_own_policy"]["choices"])
            elif route == "graph": RG.verify(mutant, (Fraction(0),) * 3)
            elif route == "ledger": C.ledger(graph, mutant)
            elif route == "reverse": D.verify_reverse(graph, own, mutant)
            elif route == "decomposition": C.decomposition(graph, own, mutant)
            elif route == "candidate": Main.verify_candidates(points, mutant)
            else: raise ValueError("Unregistered reader route")
        except R.E.Rejected as exc:
            observed = {"code": exc.code, "path": exc.path}
        R.equal(observed, {"code": "EXACT_SAVED_JOIN", "path": expected_path}, name + ".preregistered_rejection")
        reviewed.append({**expected_record, "rejected": True, "observed": observed,
                         "registered_expected": {"code": "EXACT_SAVED_JOIN", "path": expected_path}})
        del mutant
    for name in cache:
        get(name)
    return {"schema": "ndu.q4.duration-compute-negative-review.v1", "cases": tuple(reviewed),
            "all_sixteen_complete_mutations_rejected": True, "new_root_constructions": 0,
            "expected_code_and_path_preregistered": True, "producer_negative_module_imported": False}
