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


def rebuild_path(base, route, replacement):
    """Independent bottom-up path reconstruction; cached containers stay read-only."""
    need(type(route) is list and len(route) > 0, "Registered nonempty exact route")
    trail, current = [], base
    for step in route:
        if type(current) is dict:
            need(type(step) is str and step in current and set(current) != {"q"},
                 "Dictionary path never crosses a collapsed rational tag")
        else:
            need(type(current) is list and type(step) is int and 0 <= step < len(current),
                 "Strict existing array position")
        trail.append((current, step))
        current = current[step]
    result = replacement
    for container, step in reversed(trail):
        parent = dict(container) if type(container) is dict else container[:]
        parent[step] = result
        result = parent
    return result


def reconstruct(base, spec, load_wire):
    route, operation = spec["path"], spec["replacement"]
    prior = at(base, route)
    donor, replacement = None, None
    kind = operation["kind"]
    if kind == "literal":
        R.fields(operation, ("kind", "value"), spec["id"])
        replacement = parsed(encoded(operation["value"]))
    elif kind == "copy":
        R.fields(operation, ("kind", "file", "path"), spec["id"])
        donor_original = load_wire(operation["file"])
        raw = donor_original["raw"]
        replacement = parsed(encoded(at(donor_original["wire"], operation["path"])))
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
    result = rebuild_path(base, route, replacement)
    R.equal(at(result, route), replacement, spec["id"] + ".reconstructed_target")
    R.equal(at(base, route), prior, spec["id"] + ".unchanged_base_target")
    # Path reconstruction changes no other branch. A distinct actual target
    # therefore implies a distinct complete object, without a second full dump.
    return result, donor, replacement


def verify(registry_raw, negative_index, load_raw, guard, phase=None):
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
    cache = {}
    def original(name, decode=False):
        data = load_raw(name)  # Full current read, pin, EOF and token on every use.
        if name in cache:
            entry = cache.pop(name)
            need(entry["raw"] == data, "Every byte unchanged before cached wire reuse")
        else:
            entry = {"raw": data, "wire": parsed(data), "decoded": None}
        if decode and entry["decoded"] is None:
            entry["decoded"] = R.unpack(entry["wire"])
        cache[name] = entry
        if len(cache) > 2:
            del cache[next(iter(cache))]
        return entry
    graph = original("P00.GRAPH.json", True)["decoded"]
    own = original("P00.OWN.json", True)["decoded"]
    outcomes = []
    for spec, entry in zip(registry["cases"], negative_index["cases"]):
        if phase is not None:
            phase(spec["id"])
        guard()
        R.fields(spec, ("id", "verifier", "base_file", "path", "replacement", "purpose"), spec["id"])
        name = spec["id"] + ".json"
        raw = load_raw(name)
        R.equal(entry, {"id": spec["id"], "file": name, "pin": pin(raw)}, spec["id"] + ".index")
        base = original(spec["base_file"], True)
        base_raw = base["raw"]
        expected_mutation, donor, replacement = reconstruct(base["wire"], spec, original)
        expected = {"schema": "ndu.q4.complete-negative.v1", "registration": spec,
                    "base_file": spec["base_file"], "base_pin": pin(base_raw),
                    "donor": donor, "mutated": expected_mutation}
        # Standard canonical encoding is independent of the producer's byte
        # assembly. Full byte equality also fixes all JSON types and fields.
        need(raw == encoded(expected), "Every canonical complete negative byte and registered field")
        decoded_replacement = R.unpack(replacement)
        changed = rebuild_path(base["decoded"], spec["path"], decoded_replacement)
        R.equal(at(changed, spec["path"]), decoded_replacement, spec["id"] + ".decoded_target")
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
