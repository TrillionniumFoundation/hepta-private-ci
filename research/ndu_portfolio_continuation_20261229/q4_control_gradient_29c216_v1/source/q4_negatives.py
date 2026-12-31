"""Producer-side complete fixed mutations; no solver call."""
import copy
from fractions import Fraction
from q4_bounded_runtime import encoded, parsed, pin, read_file, need

REGISTRY_SHA = "dff4a630f261c35631db7555126ad9eef981a6ae9212edbd94a1d1404236c601"


def lookup(value, path):
    for step in path:
        value = value[step]
    return value


def word(pair):
    need(type(pair) is list and len(pair) == 2 and all(type(x) is str for x in pair), "Rational pair")
    value = Fraction(int(pair[0]), int(pair[1]))
    need(pair == [str(value.numerator), str(value.denominator)], "Canonical rational")
    return value


def wire(value):
    return [str(value.numerator), str(value.denominator)]


def create(runtime):
    raw, _ = read_file(runtime.source / "MUTATIONS.json", 65536)
    need(pin(raw)["sha256"] == REGISTRY_SHA, "Fixed sixteen complete negative definitions")
    registry = parsed(raw)
    need(set(registry) == {"schema", "count", "cases"} and registry["count"] == 16
         and registry["schema"] == "ndu.q4.complete-negative-registry.v1"
         and [x["id"] for x in registry["cases"]] == ["N%02d" % i for i in range(1, 17)],
         "Complete mutation order")
    runtime.emit("MUTATIONS.original.json", raw)
    results = []
    for spec in registry["cases"]:
        runtime.clock.work()
        base_raw, _ = read_file(runtime.out / spec["base_file"])
        need(pin(base_raw) == runtime.written[spec["base_file"]], "Stable complete base")
        base = parsed(base_raw)
        answer = copy.deepcopy(base)
        route, operation = spec["path"], spec["replacement"]
        previous = lookup(base, route)
        donor = None
        kind = operation["kind"]
        if kind == "copy":
            donor_raw, _ = read_file(runtime.out / operation["file"])
            need(pin(donor_raw) == runtime.written[operation["file"]], "Complete registered donor")
            replacement = copy.deepcopy(lookup(parsed(donor_raw), operation["path"]))
            donor = {"file": operation["file"], "pin": pin(donor_raw)}
        elif kind == "literal":
            replacement = copy.deepcopy(operation["value"])
        elif kind == "drop_last":
            need(type(previous) is list and len(previous) > 0, "Actual nonempty array")
            replacement = copy.deepcopy(previous[:-1])
        elif kind == "negate_tag":
            need(type(previous) is dict and set(previous) == {"q"}, "Tagged operand")
            replacement = {"q": wire(-word(previous["q"]))}
        elif kind == "shift_box":
            need(type(previous) is list and len(previous) == 2, "Original interval")
            amount = word(operation["amount"])
            replacement = [{"q": wire(word(v["q"]) + amount)} for v in previous]
        elif kind == "shift_word":
            replacement = wire(word(previous) + word(operation["amount"]))
        else:
            raise ValueError("Unregistered negative operation")
        need(encoded(previous) != encoded(replacement), "Fixed mutation is not a no-op")
        owner = lookup(answer, route[:-1])
        owner[route[-1]] = replacement
        need(encoded(answer) != base_raw, "Complete changed original, never digest-only")
        record = {"schema": "ndu.q4.complete-negative.v1", "registration": spec,
                  "base_file": spec["base_file"], "base_pin": pin(base_raw),
                  "donor": donor, "mutated": answer}
        name = spec["id"] + ".json"
        kept = runtime.emit(name, encoded(record))
        results.append({"id": spec["id"], "file": name, "pin": kept})
    result = {"schema": "ndu.q4.negative-index.v1", "count": 16, "cases": results,
              "status": "CREATED_NOT_VERIFIED"}
    runtime.emit("NEGATIVE_INDEX.json", encoded(result))
    return result
