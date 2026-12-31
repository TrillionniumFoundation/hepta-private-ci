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


def copy_path(value, route, replacement):
    """Copy containers on the path only; never modify the cached base tree."""
    need(type(route) is list and len(route) > 0, "Nonempty registered mutation path")
    step = route[0]
    if type(value) is dict:
        need(type(step) is str and step in value, "Existing dictionary path")
        answer = value.copy()
    else:
        need(type(value) is list and type(step) is int and 0 <= step < len(value),
             "Existing strict array path")
        answer = list(value)
    answer[step] = replacement if len(route) == 1 else copy_path(value[step], route[1:], replacement)
    return answer


def complete_record(metadata, mutation_raw):
    """The same canonical full JSON object as encoded({...,'mutated':tree})."""
    need(type(mutation_raw) is bytes and mutation_raw.endswith(b"\n") and
         "mutated" not in metadata, "One complete canonical mutation body")
    parts = []
    for key in sorted(tuple(metadata) + ("mutated",)):
        value = mutation_raw[:-1] if key == "mutated" else encoded(metadata[key])[:-1]
        parts.append(encoded(key)[:-1] + b":" + value)
    return b"{" + b",".join(parts) + b"}\n"


def create(runtime):
    raw, _ = read_file(runtime.source / "MUTATIONS.json", 65536)
    need(pin(raw)["sha256"] == REGISTRY_SHA, "Fixed sixteen complete negative definitions")
    registry = parsed(raw)
    need(set(registry) == {"schema", "count", "cases"} and registry["count"] == 16
         and registry["schema"] == "ndu.q4.complete-negative-registry.v1"
         and [x["id"] for x in registry["cases"]] == ["N%02d" % i for i in range(1, 17)],
         "Complete mutation order")
    runtime.emit("MUTATIONS.original.json", raw)
    cache = {}
    def retained(name):
        # Every use still performs the original full read/SHA/EOF validation.
        data, _ = read_file(runtime.out / name)
        digest = pin(data)
        need(digest == runtime.written[name], "Stable complete base or donor")
        if name in cache:
            prior_raw, tree = cache.pop(name)
            need(data == prior_raw, "Full retained bytes unchanged before cache reuse")
        else:
            tree = parsed(data)
        cache[name] = (data, tree)
        if len(cache) > 2:
            del cache[next(iter(cache))]
        return data, digest, tree
    results = []
    for spec in registry["cases"]:
        runtime.clock.work_phase = "negative/" + spec["id"]
        runtime.clock.work()
        base_raw, base_pin, base = retained(spec["base_file"])
        route, operation = spec["path"], spec["replacement"]
        previous = lookup(base, route)
        donor = None
        kind = operation["kind"]
        if kind == "copy":
            donor_raw, donor_pin, donor_tree = retained(operation["file"])
            replacement = copy.deepcopy(lookup(donor_tree, operation["path"]))
            donor = {"file": operation["file"], "pin": donor_pin}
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
        answer = copy_path(base, route, replacement)
        need(encoded(lookup(base, route)) == encoded(previous) and
             encoded(lookup(answer, route)) == encoded(replacement), "Base preserved and actual target replaced")
        mutation_raw = encoded(answer)
        need(mutation_raw != base_raw, "Complete changed original, never digest-only")
        record = {"schema": "ndu.q4.complete-negative.v1", "registration": spec,
                  "base_file": spec["base_file"], "base_pin": base_pin, "donor": donor}
        name = spec["id"] + ".json"
        kept = runtime.emit(name, complete_record(record, mutation_raw))
        results.append({"id": spec["id"], "file": name, "pin": kept})
    result = {"schema": "ndu.q4.negative-index.v1", "count": 16, "cases": results,
              "status": "CREATED_NOT_VERIFIED"}
    runtime.emit("NEGATIVE_INDEX.json", encoded(result))
    return result
