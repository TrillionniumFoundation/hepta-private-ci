"""Independent complete mutations and rejection routes; no producer import."""
from fractions import Fraction
import q4_read_exact as R
import q4_read_graph as RG
import q4_read_control as RC
import q4_read_directions as RD
from q4_bounded_runtime import encoded, parsed, pin, need

REGISTRY_SHA = "dff4a630f261c35631db7555126ad9eef981a6ae9212edbd94a1d1404236c601"


def at(obj, route):
    for item in route:
        need(type(item) in (str, int), "Typed mutation path")
        obj = obj[item]
    return obj


def reconstruct(base, spec, load_raw):
    result = parsed(encoded(base))
    route, operation = spec["path"], spec["replacement"]
    prior = at(base, route)
    donor, replacement = None, None
    kind = operation["kind"]
    if kind == "literal":
        R.fields(operation, ("kind", "value"), spec["id"])
        replacement = parsed(encoded(operation["value"]))
    elif kind == "copy":
        R.fields(operation, ("kind", "file", "path"), spec["id"])
        raw = load_raw(operation["file"])
        replacement = parsed(encoded(at(parsed(raw), operation["path"])))
        donor = {"file": operation["file"], "pin": pin(raw)}
    elif kind == "drop_last":
        R.fields(operation, ("kind",), spec["id"])
        R.need(type(prior) is list and len(prior) > 0, "NEGATIVE_ARRAY", spec["id"])
        replacement = parsed(encoded(prior[:-1]))
    elif kind == "negate_tag":
        R.fields(operation, ("kind",), spec["id"])
        R.fields(prior, ("q",), spec["id"])
        replacement = {"q": R.E.wire(-R.E.rational(prior["q"], spec["id"]), spec["id"])}
    elif kind == "shift_box":
        R.fields(operation, ("kind", "amount"), spec["id"])
        delta = R.E.rational(operation["amount"], spec["id"])
        R.need(type(prior) is list and len(prior) == 2, "NEGATIVE_BOX", spec["id"])
        replacement = []
        for endpoint in prior:
            R.fields(endpoint, ("q",), spec["id"])
            replacement.append({"q": R.E.wire(R.E.rational(endpoint["q"], spec["id"]) + delta, spec["id"])})
    elif kind == "shift_word":
        R.fields(operation, ("kind", "amount"), spec["id"])
        replacement = R.E.wire(R.E.rational(prior, spec["id"]) +
                               R.E.rational(operation["amount"], spec["id"]), spec["id"])
    else:
        raise ValueError("Unknown fixed negative operator")
    need(encoded(prior) != encoded(replacement), "Independent exact no-op rejection")
    owner = at(result, route[:-1])
    owner[route[-1]] = replacement
    need(encoded(result) != encoded(base), "Complete changed object")
    return result, donor


def verify(registry_raw, negative_index, load_raw, guard):
    need(pin(registry_raw)["sha256"] == REGISTRY_SHA, "Exact complete negative registry")
    registry = parsed(registry_raw)
    need(type(registry) is dict and set(registry) == {"schema", "count", "cases"}
         and registry["schema"] == "ndu.q4.complete-negative-registry.v1"
         and registry["count"] == 16
         and [x["id"] for x in registry["cases"]] == ["N%02d" % i for i in range(1, 17)],
         "All sixteen registered cases")
    R.fields(negative_index, ("schema", "count", "cases", "status"), "negative_index")
    R.equal(negative_index["schema"], "ndu.q4.negative-index.v1", "negative_index.schema")
    R.equal(negative_index["count"], 16, "negative_index.count")
    R.equal(negative_index["status"], "CREATED_NOT_VERIFIED", "negative_index.status")
    R.need(type(negative_index["cases"]) is list and len(negative_index["cases"]) == 16,
           "ALL_NEGATIVE_ORIGINALS", "negative_index")
    graph = R.unpack(R.E.parse(load_raw("P00.GRAPH.json"), 32 << 20))
    own = R.unpack(R.E.parse(load_raw("P00.OWN.json"), 32 << 20))
    outcomes = []
    for spec, entry in zip(registry["cases"], negative_index["cases"]):
        guard()
        R.fields(spec, ("id", "verifier", "base_file", "path", "replacement", "purpose"), spec["id"])
        name = spec["id"] + ".json"
        raw = load_raw(name)
        R.equal(entry, {"id": spec["id"], "file": name, "pin": pin(raw)}, spec["id"] + ".index")
        record = parsed(raw)
        R.fields(record, ("schema", "registration", "base_file", "base_pin", "donor", "mutated"), spec["id"])
        base_raw = load_raw(spec["base_file"])
        expected_mutation, donor = reconstruct(parsed(base_raw), spec, load_raw)
        expected = {"schema": "ndu.q4.complete-negative.v1", "registration": spec,
                    "base_file": spec["base_file"], "base_pin": pin(base_raw),
                    "donor": donor, "mutated": expected_mutation}
        R.equal(record, expected, spec["id"] + ".complete_negative")
        changed = R.unpack(record["mutated"])
        try:
            if spec["verifier"] == "graph":
                RG.verify(changed, (Fraction(0),) * 3)
            elif spec["verifier"] == "own":
                RC.table(graph, changed, Fraction(1, 2), "P00_own", graph["fixed_own_policy"]["choices"])
            elif spec["verifier"] == "moment":
                RD.verify_moment(graph, own, changed)
            elif spec["verifier"] == "reverse":
                RD.verify_reverse(graph, own, changed)
            else:
                raise ValueError("Unregistered negative verifier")
        except R.E.Rejected as error:
            outcomes.append({"id": spec["id"], "file": name, "pin": pin(raw),
                             "base_file": spec["base_file"], "base_pin": pin(base_raw),
                             "non_noop": True, "rejected": True,
                             "code": error.code, "path": error.path})
        else:
            raise ValueError("Negative unexpectedly accepted: " + spec["id"])
    need(len(outcomes) == 16, "Every actual negative was independently rejected")
    return {"schema": "ndu.q4.complete-negative-review.v1", "passed": True,
            "count": 16, "cases": outcomes, "non_noop_count": 16,
            "reader_root_constructions": 0, "new_solver_calls": 0}
