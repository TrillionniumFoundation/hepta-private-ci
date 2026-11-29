"""Exact hidden-row alias obstruction; no optimizer, candidate or neural execution."""
import copy
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct
import exact_dag_certificate as dag
import optimal_support as support


def need(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def exact(value):
    need(type(value) in (int, float, Fraction), "finite exact objective weight")
    if type(value) is float:
        need(math.isfinite(value), "finite objective weight")
    value = Fraction(value)
    need(value.numerator.bit_length() <= 8192 and value.denominator.bit_length() <= 8192,
         "computed exact scalar bit cap")
    return value


def words(row, length):
    need(len(row) == length, "complete represented row")
    out = []
    for value in row:
        need(type(value) in (int, float), "binary64 scalar, not boolean or string")
        value = float(value)
        need(math.isfinite(value) and abs(value) <= 1, "bounded finite hidden/terminal word")
        out.append(struct.pack("<d", value))
    return b"".join(out)


def diagnose(graphs, hidden, terminal_scores, weights, work, budget=lambda: None):
    """Conditional certificate for one shared row-local deterministic score head.

    Equal H49 bits, fixed-terminal score bits and legal masks force equal
    selected actions under the same actual row evaluation and tie contract.
    Only states necessary for EVERY upper-attaining policy may constrain a group.
    No norm radius is assumed; absence of a conflict proves no completeness.
    """
    need(1 <= len(graphs) <= 32 and len(graphs) == len(hidden) ==
         len(terminal_scores) == len(weights), "complete bounded family")
    need(sum(len(g["states"]) for g in graphs) <= 20000, "complete state cap")
    weights = [exact(w) for w in weights]
    need(all(w >= 0 for w in weights) and any(w > 0 for w in weights),
         "nonnegative weights with positive total")
    raw = copy.deepcopy(dict(graphs=graphs, hidden=hidden, terminal=terminal_scores,
                            weights=[dag.pair(w) for w in weights]))
    encoded = canonical(raw).encode()
    need(len(encoded) <= 32 << 20, "complete input identity byte cap")
    budget()
    identity = hashlib.sha256(encoded).hexdigest()
    method = {name: hashlib.sha256(Path(path).read_bytes()).hexdigest()
        for name, path in (("alias", __file__), ("support", support.__file__),
                           ("exact_graph", dag.__file__))}
    profiles, row_keys = [], []
    for graph, rows, scores in zip(raw["graphs"], raw["hidden"], raw["terminal"]):
        need(len(rows) == len(scores) == len(graph["states"]), "all-state row coverage")
        keys = []
        for node, (h, b) in enumerate(zip(rows, scores)):
            budget()
            hwords, bwords = words(h, 49), words(b, 3)
            need(float(h[-1]) == 1., "explicit unit bias coordinate")
            mask = graph["masks"][node]
            need(len(mask) == 6 and all(type(v) is bool for v in mask), "exact legal mask")
            mask_word = sum((1 << a) for a, legal in enumerate(mask) if legal)
            keys.append(hwords+bwords+bytes([mask_word]))
            support.record(work, "alias_rows_encoded")
            support.record(work, "alias_words_encoded", 52)
        row_keys.append(keys)
        profiles.append(support.prepare(graph, scores, work, budget))

    groups, conflict = {}, None
    for world, (profile, weight) in enumerate(zip(profiles, weights)):
        if weight == 0:
            continue
        n, order, initial, _, _, edges, _, _ = profile["checked"]
        necessary = [False] * n
        necessary[initial] = True
        for node in order:
            budget()
            support.record(work, "necessary_support_nodes_checked")
            if not necessary[node]:
                continue
            support.record(work, "necessary_alias_rows_checked")
            best = profile["optimal_actions"][node]
            key = row_keys[world][node]
            previous = groups.get(key)
            witness = dict(world=world, node=node, optimal_actions=list(best))
            if previous is None:
                groups[key] = dict(common=set(best), members=[witness])
            else:
                common = previous["common"].intersection(best)
                if common != previous["common"]:
                    previous["members"].append(witness)
                    previous["common"] = common
                if not common:
                    conflict = dict(observation_sha256=hashlib.sha256(key).hexdigest(),
                        observation_bytes=len(key), members=previous["members"])
                    break
            # A tie state itself is necessary, but no chosen tie branch is assumed necessary.
            if len(best) == 1 and best[0] not in dag.TERMINAL:
                for probability, after, _ in edges[node][best[0]-1]:
                    if probability > 0:
                        necessary[after] = True
        if conflict is not None:
            break

    upper, floors = Fraction(0), []
    for profile, weight in zip(profiles, weights):
        budget()
        upper = exact(upper + weight*profile["values"][profile["checked"][2]])
        if weight > 0 and profile["positive_gap_floor"] is not None:
            floors.append(exact(weight*profile["positive_gap_floor"]))
    floor = min(floors) if floors else None
    if conflict is not None:
        need(floor is not None and floor > 0, "alias exclusion requires positive finite-policy gap")
    result = dict(schema="hepta-row-alias-necessary-support-certificate-v1",
        status="CONDITIONAL_ALIAS_OBSTRUCTION" if conflict else "NO_ALIAS_OBSTRUCTION_FOUND",
        input_sha256=identity, method_sha256=method, witness=conflict,
        relaxed_initial_upper=dag.pair(upper),
        positive_gap_floor=None if floor is None else dag.pair(floor),
        conditional_shared_head_upper=dag.pair(exact(upper-floor)) if conflict else dag.pair(upper),
        excludes_relaxed_upper_attainment=conflict is not None,
        independent_of_parameter_radius=True,
        equal_row_evaluation_contract_required=True,
        source_authenticated=False, numeric_profile_authenticated=False,
        actual_neural_candidate_verified=False, global_optimum_attained=False,
        actual_model_calls=0, gradients=0, optimizer_calls=0, parameter_writes=0,
        work=dict(work))
    need(len(canonical(result).encode()) <= 65536, "complete certificate byte cap")
    budget()
    return result


def verify(graphs, hidden, terminal_scores, weights, claimed, work, budget=lambda: None):
    """Rebuild the entire certificate; replay is separately counted exact work."""
    rebuilt = diagnose(graphs, hidden, terminal_scores, weights, work, budget)
    # Work meters differ across owners/replays and are never an authority claim.
    a, b = dict(claimed), dict(rebuilt)
    a.pop("work", None)
    b.pop("work", None)
    need(canonical(a) == canonical(b), "complete reconstructed alias certificate differs")
    return rebuilt
