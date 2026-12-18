"""Exact mass-balance certificates; compact JSON without duplicated derived words."""
from collections import deque
from fractions import Fraction
import hashlib
import json

WIRE_LIMIT, LOGICAL_LIMIT = 64 * 1024, 256 * 1024
SCHEMA = "hepta.joint-primal.conservation.v4"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def digest(value):
    raw = canonical(value)[:-1]
    need(len(raw) <= 512 * 1024, "bounded tree commitment")
    return hashlib.sha256(raw).hexdigest()


def finite_word(value):
    value = Fraction(value)
    need(value >= 0, "nonnegative exact word")
    numerator, denominator = value.numerator, value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    scale = max(twos, fives)
    need(denominator == 1 and scale <= 384, "finite-decimal mass/objective domain")
    digits = str(numerator * 2 ** (scale - twos) * 5 ** (scale - fives))
    if scale:
        digits = digits.zfill(scale + 1)
        word = (digits[:-scale] + "." + digits[-scale:]).rstrip("0").rstrip(".")
    else:
        word = digits
    need(Fraction(word) == value, "exact finite-decimal word round trip")
    return word


def verify_certificate(nodes, certificate, words, endpoint, anchor_writer=None):
    """Recover from prepared bounds and conservation only; never optimize an LP."""
    need(type(endpoint) is int and endpoint in (0, 1) and 1 <= len(nodes) <= 128,
         "fixed endpoint and node cap")
    codes, anchors = certificate["node_codes"], certificate["anchor_word_indices"]
    need(type(codes) is str and len(codes) == len(nodes) and set(codes) <= set("LUI")
         and type(anchors) is list and len(anchors) <= 80, "bounded mass certificate")
    positions = {id(node): i for i, node in enumerate(nodes)}
    need(len(positions) == len(nodes), "unique prepared nodes")
    children = [[positions[id(child)] for child in node.get("children", ())]
                for node in nodes]
    parents, leaves = [0] * len(nodes), []
    masses, links, equations, ready = [], [[] for _ in nodes], [], deque()
    for i, node in enumerate(nodes):
        need(type(node["lo"]) is Fraction and type(node["hi"]) is Fraction
             and 0 <= node["lo"] <= node["hi"] <= 1, "exact prepared node bounds")
        masses.append(node["lo"] if codes[i] == "L" else node["hi"] if codes[i] == "U" else None)
        for child in children[i]:
            need(i < child < len(nodes), "preorder acyclic child")
            parents[child] += 1
        if not children[i]:
            need(node["index"] == len(leaves), "preorder leaf identity")
            w = node["weight"]
            need(type(w) is tuple and len(w) == 2 and all(type(x) is Fraction for x in w)
                 and 0 <= w[0] <= w[1], "exact nonnegative ordered weights")
            leaves.append(i)
    need(parents == [0] + [1] * (len(nodes) - 1) and 1 <= len(leaves) <= 80,
         "one complete bounded tree")
    for i, sub in enumerate(children):
        if not sub:
            continue
        coefficients = [(i, 1)] + [(child, -1) for child in sub]
        missing = {j for j, _ in coefficients if masses[j] is None}
        known = sum((sign * masses[j] for j, sign in coefficients if masses[j] is not None), Fraction(0))
        number = len(equations)
        equations.append([missing, known])
        for j, sign in coefficients:
            links[j].append((number, sign))
        if len(missing) == 1:
            ready.append(number)
        if not missing:
            need(known == 0, "fixed masses violate conservation")

    def assign(index, value):
        need(masses[index] is None and nodes[index]["lo"] <= value <= nodes[index]["hi"],
             "derived mass outside original bounds")
        masses[index] = value
        for number, sign in links[index]:
            missing, known = equations[number]
            need(index in missing, "single mass assignment")
            missing.remove(index)
            equations[number][1] = known + sign * value
            if len(missing) == 1:
                ready.append(number)
            if not missing:
                need(equations[number][1] == 0, "exact parent-child conservation")

    used = 0
    while True:
        while ready:
            number = ready.popleft()
            missing, known = equations[number]
            if len(missing) != 1:
                continue
            index = next(iter(missing))
            sign = next(sign for eq, sign in links[index] if eq == number)
            assign(index, -known * sign)
        missing_leaf = next((i for i in leaves if masses[i] is None), None)
        if missing_leaf is None:
            break
        if used == len(anchors) and anchor_writer is not None:
            need(len(anchors) < 80, "bounded independent-anchor count")
            anchors.append([missing_leaf, anchor_writer(missing_leaf)])
        need(used < len(anchors), "underdetermined certificate requires explicit anchor")
        pair = anchors[used]
        need(type(pair) is list and len(pair) == 2 and type(pair[0]) is int and pair[0] == missing_leaf
             and type(pair[1]) is int and 0 <= pair[1] < len(words), "canonical needed anchor")
        word = words[pair[1]]
        need(type(word) is str and len(word) <= 768 and finite_word(Fraction(word)) == word,
             "canonical exact anchor")
        assign(missing_leaf, Fraction(word))
        used += 1
    need(used == len(anchors) and all(v is not None for v in masses), "complete unique reconstruction")
    need(masses[0] == nodes[0]["hi" if endpoint else "lo"], "root extremal mass")
    cost = sum((masses[i] * nodes[i]["weight"][endpoint] for i in leaves), Fraction(0))
    for i, value in enumerate(masses):
        need(nodes[i]["lo"] <= value <= nodes[i]["hi"], "every original node bound")
        need(codes[i] == ("L" if value == nodes[i]["lo"] else
                         "U" if value == nodes[i]["hi"] else "I"), "canonical bound codes")
        if codes[i] == "I":
            finite_word(value)
    for value in (nodes[0]["lo"], nodes[0]["hi"], cost):
        finite_word(value)
    need(digest(str(cost)) == certificate["objective_sha256"]
         and digest([[n["name"], str(v)] for n, v in zip(nodes, masses)])
         == certificate["complete_allocation_sha256"], "exact objective and complete allocation")
    return masses, cost


def make_certificate(nodes, node_masses, cost, endpoint, words):
    codes = "".join("L" if node_masses[n["name"]] == n["lo"] else
                    "U" if node_masses[n["name"]] == n["hi"] else "I" for n in nodes)
    certificate = {"node_codes": codes, "anchor_word_indices": [],
                   "objective_sha256": digest(str(cost)),
                   "complete_allocation_sha256": digest([[n["name"], str(node_masses[n["name"]])]
                                                         for n in nodes])}
    masses, rebuilt = verify_certificate(nodes, certificate, words.words, endpoint,
        lambda i: words.put(node_masses[nodes[i]["name"]]))
    need(rebuilt == cost and masses == [node_masses[n["name"]] for n in nodes],
         "independent Fraction reconstruction equals the original primal")
    return certificate


def unpack(raw):
    need(type(raw) is bytes and len(raw) <= WIRE_LIMIT, "bounded conservation prompt")
    item = json.loads(raw)
    need(type(item) is dict and set(item) == {"schema", "logical_bytes", "logical_sha256", "record"}
         and item["schema"] == SCHEMA and canonical(item) == raw, "canonical prompt envelope")
    value = item["record"]
    words = value["exact_words"]
    need(type(words) is list and all(type(w) is str and 0 < len(w) <= 768 for w in words)
         and len(set(words)) == len(words) and sum(map(len, words)) == value["exact_word_bytes"]
         and type(value["exact_word_bytes"]) is int
         and value["exact_word_bytes"] <= 32 * 1024, "unchanged stored exact-word cap")
    logical = canonical(value)
    need(type(item["logical_bytes"]) is int and 0 < len(logical) <= LOGICAL_LIMIT
         and len(logical) == item["logical_bytes"]
         and hashlib.sha256(logical).hexdigest() == item["logical_sha256"], "complete logical identity")
    return value


def pack(value):
    logical = canonical(value)
    need(0 < len(logical) <= LOGICAL_LIMIT, "bounded complete logical prompt")
    raw = canonical({"schema": SCHEMA, "logical_bytes": len(logical),
                     "logical_sha256": hashlib.sha256(logical).hexdigest(), "record": value})
    need(len(raw) <= WIRE_LIMIT, "conservation prompt exceeds64KiB")
    need(canonical(unpack(raw)) == logical, "all codes, anchors and commitments recovered")
    return raw
