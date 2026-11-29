"""Replayable conditional Q147 global-value frontier; no model or solver execution."""
import copy
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import optimal_support
import policy_cell
import exact_dag_certificate

TERMINAL = exact_dag_certificate.TERMINAL
pair = exact_dag_certificate.pair


def need(test, message):
    if not test:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fraction(value):
    if isinstance(value, dict):
        need(set(value) == {"numerator", "denominator"}, "rational pair fields")
        a, b = value["numerator"], value["denominator"]
        need(type(a) is str and type(b) is str and len(a) <= 2500 and len(b) <= 2500,
             "bounded rational text")
        value = Fraction(int(a), int(b))
    else:
        need(type(value) in (int, float, Fraction), "finite exact scalar")
        if isinstance(value, float):
            need(math.isfinite(value), "finite scalar")
        value = Fraction(value)
    need(value.numerator.bit_length() <= 8192 and value.denominator.bit_length() <= 8192,
         "bounded exact scalar")
    return value


def pin(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class Problem:
    """Conditional supplied-input mathematics, never an owned-source grant."""

    def __init__(self, graphs, hidden, terminal_scores, parent_q, weights, work,
                 budget=lambda: None):
        need(1 <= len(graphs) <= 32 and len(graphs) == len(hidden) ==
             len(terminal_scores) == len(weights), "bounded complete world layout")
        need(sum(len(g["states"]) for g in graphs) <= 20000, "whole-family state cap")
        need(len(parent_q) == 3 and all(len(r) == 49 for r in parent_q), "Q147")
        self.work, self.budget = work, budget
        self.q = [[policy_cell.rational(v) for v in row] for row in parent_q]
        self.radius_squared = sum((v*v for r in self.q for v in r), Fraction(0))/4
        self.radius_l1 = sum((abs(v) for r in self.q for v in r), Fraction(0))/2
        self.weights = [fraction(w) for w in weights]
        need(all(w >= 0 for w in self.weights) and sum(self.weights) > 0,
             "nonnegative objective weights")
        raw = copy.deepcopy(dict(graphs=graphs, hidden=hidden, terminal=terminal_scores,
            parent_q=parent_q, weights=[pair(w) for w in self.weights]))
        self.input_sha256 = pin(raw)
        self.profiles = []
        self.hidden, self.terminal = raw["hidden"], raw["terminal"]
        for graph, h, scores in zip(raw["graphs"], self.hidden, self.terminal):
            need(len(h) == len(graph["states"]), "complete hidden array")
            for row in h:
                self.charge("hidden_rows_checked")
                need(len(row) == 49, "H49")
                words = [policy_cell.rational(v) for v in row]
                need(words[-1] == 1 and all(abs(x) <= 1 for x in words), "tanh/bias H")
            self.profiles.append(optimal_support.prepare(graph, scores, work, budget))
        self.method_sha256 = {m: hashlib.sha256(Path(p).read_bytes()).hexdigest()
            for m, p in (("frontier", __file__), ("policy_cell", policy_cell.__file__),
                         ("exact_graph", exact_dag_certificate.__file__),
                         ("support", optimal_support.__file__))}

    def charge(self, name, amount=1):
        self.work[name] = self.work.get(name, 0) + amount
        self.budget()

    def assignments(self, prefix):
        result = {}
        for item in prefix:
            need(len(item) == 3 and all(type(v) is int for v in item), "integer prefix triple")
            world, node, action = item
            need(0 <= world < len(self.profiles) and self.weights[world] > 0,
                 "active original world index")
            p = self.profiles[world]
            need(0 <= node < p["checked"][0] and action in p["allowed"][node],
                 "allowed fixed-terminal-family action")
            need((world, node) not in result, "unique prefix state")
            result[world, node] = action
        return result

    def first_open(self, prefix):
        assignments = self.assignments(prefix)
        for world, p in enumerate(self.profiles):
            if self.weights[world] == 0:
                continue
            n, order, initial, _, _, edges, _, _ = p["checked"]
            reached = [False] * n
            reached[initial] = True
            for node in order:
                self.charge("frontier_support_nodes")
                if not reached[node]:
                    continue
                if (world, node) not in assignments:
                    return world, node
                action = assignments[world, node]
                if action not in TERMINAL:
                    for probability, after, _ in edges[node][action-1]:
                        if probability > 0:
                            reached[after] = True
        return None

    def upper(self, prefix):
        """Exact restricted Bellman upper, allowing different heads at each state."""
        assignments, total = self.assignments(prefix), Fraction(0)
        for world, (p, weight) in enumerate(zip(self.profiles, self.weights)):
            if weight == 0:
                continue
            n, order, initial, _, terminal, edges, _, _ = p["checked"]
            values = [Fraction(0)] * n
            for node in reversed(order):
                self.charge("restricted_bellman_nodes")
                allowed = (assignments[world, node],) if (world, node) in assignments else p["allowed"][node]
                values[node] = fraction(max(terminal[node][a] if a in TERMINAL else sum(
                    (prob*(values[after]-fee) for prob, after, fee in edges[node][a-1]),
                    Fraction(0)) for a in allowed))
                self.charge("restricted_bellman_action_values", len(allowed))
            total = fraction(total + weight * values[initial])
            self.charge("restricted_bellman_DPs")
        return total

    def outer_bound(self, prefix, terms):
        """Rebuild every witness row from this prefix; caller A/b are unsupported."""
        assignments = self.assignments(prefix)
        need(0 < len(terms) <= 4096, "nonempty bounded sparse witness")
        linear, vector, seen, cache, normalized = Fraction(0), [Fraction(0)]*147, set(), {}, []
        for term in terms:
            need(set(term) == {"world", "node", "rival", "multiplier"}, "witness fields")
            world, node, rival = term["world"], term["node"], term["rival"]
            need(all(type(v) is int for v in (world, node, rival)), "integer witness identity")
            need((world, node) in assignments and 0 <= rival < 6, "witness prefix binding")
            winner = assignments[world, node]
            masks = self.profiles[world]["checked"][3]
            need(masks[node][rival] and rival != winner and
                 not (winner in TERMINAL and rival in TERMINAL), "actual variable rival")
            key = world, node, rival
            need(key not in seen, "unique sparse witness rows")
            seen.add(key)
            multiplier = fraction(term["multiplier"])
            need(multiplier > 0, "strictly positive stored witness support")
            if (world, node) not in cache:
                anchor, error = policy_cell.row_enclosures(self.q, self.hidden[world][node],
                    self.radius_l1, self.work, self.budget)
                fixed = [policy_cell.rational(v) for v in self.terminal[world][node]]
                cache[world, node] = ([fixed[0], *anchor, fixed[1], fixed[2]],
                                      [Fraction(0), *error, Fraction(0), Fraction(0)])
            score, error = cache[world, node]
            rhs = Fraction(policy_cell.outward(score[rival]-score[winner]-
                           error[winner]-error[rival], "lower"))
            linear = fraction(linear + multiplier * rhs)
            for column, word in enumerate(self.hidden[world][node]):
                value = multiplier * policy_cell.rational(word)
                if winner not in TERMINAL:
                    k = (winner-1)*49+column
                    vector[k] = fraction(vector[k]+value)
                if rival not in TERMINAL:
                    k = (rival-1)*49+column
                    vector[k] = fraction(vector[k]-value)
                self.charge("frontier_exact_dual_words")
            normalized.append(dict(world=world, node=node, rival=rival, multiplier=pair(multiplier)))
            self.charge("frontier_exact_dual_rows")
        squared = Fraction(0)
        for v in vector:
            squared = fraction(squared + fraction(v*v))
        lower = fraction(linear-squared/2)
        return dict(terms=normalized, lower=lower, threshold=self.radius_squared/2,
                    excluded=lower > self.radius_squared/2)


class Frontier:
    """Prechecked reference replacement and replay-checked serializable snapshots."""

    def __init__(self, problem, max_expansions=10000, max_frontier=10000, max_events=20000,
                 max_record_bytes=8*1024*1024):
        need(all(type(v) is int for v in (max_expansions, max_frontier, max_events, max_record_bytes)) and
             0 <= max_expansions <= 10000 and 1 <= max_frontier <= 10000 and
             1 <= max_events <= 20000 and 65536 <= max_record_bytes <= 8*1024*1024,
             "fixed frontier caps")
        self.problem = problem
        self.limits = dict(max_expansions=max_expansions, max_frontier=max_frontier,
                           max_events=max_events, max_record_bytes=max_record_bytes)
        entries = [self.entry(())]
        self.initial_upper = entries[0]["upper"]
        size = entries[0]["bytes"]
        need(size <= max_record_bytes-65536, "root snapshot size cap")
        self._state = self.checked_state(entries, [], size, 0)

    @property
    def entries(self):
        return self._state[0]

    @property
    def events(self):
        return self._state[1]

    @property
    def record_bytes(self):
        return self._state[2]

    @property
    def expanded(self):
        return self._state[3]

    def checked_state(self, entries, events, size, expanded):
        state = entries, events, size, expanded
        need(len(canonical(self.state_snapshot(*state)).encode()) <=
             self.limits["max_record_bytes"], "complete snapshot byte cap")
        return state

    @staticmethod
    def wire(entry):
        return dict(prefix=[list(t) for t in entry["prefix"]], upper=pair(entry["upper"]),
                    open=None if entry["open"] is None else list(entry["open"]))

    def entry(self, prefix):
        entry = dict(prefix=prefix, upper=self.problem.upper(prefix),
                     open=self.problem.first_open(prefix))
        entry["bytes"] = len(canonical(self.wire(entry)).encode())
        return entry

    def locate(self, prefix):
        prefix = tuple(tuple(t) for t in prefix)
        for i, entry in enumerate(self.entries):
            if entry["prefix"] == prefix:
                return i, entry
        raise ValueError("exact pending prefix required; no replayed operation")

    def expand(self, prefix):
        index, entry = self.locate(prefix)
        need(entry["open"] is not None, "complete cell cannot expand")
        world, node = entry["open"]
        actions = self.problem.profiles[world]["allowed"][node]
        if (self.expanded >= self.limits["max_expansions"] or
            len(self.events) >= self.limits["max_events"] or
            len(self.entries)-1+len(actions) > self.limits["max_frontier"]):
            return False
        # A controlled exception before commit retains the old covering state.
        children = [self.entry(entry["prefix"]+((world, node, a),)) for a in actions]
        need(all(c["upper"] <= entry["upper"] for c in children), "monotone exact upper")
        event = dict(op="expand", prefix=[list(t) for t in entry["prefix"]])
        size = (self.record_bytes-entry["bytes"]+sum(c["bytes"] for c in children)
                +len(canonical(event).encode()))
        if size > self.limits["max_record_bytes"]-65536:
            return False
        state = self.checked_state(self.entries[:index]+children+self.entries[index+1:],
                                   self.events+[event], size, self.expanded+1)
        self.problem.budget()
        self._state = state
        return True

    def exclude(self, prefix, terms):
        index, entry = self.locate(prefix)
        need(len(self.events) < self.limits["max_events"], "event cap retains pending prefix")
        proof = self.problem.outer_bound(entry["prefix"], terms)
        need(proof["excluded"], "exact necessary-outer ball exclusion not established")
        need(len(self.entries) > 1, "cannot exclude the entire nonempty original Q ball")
        event = dict(op="exclude", prefix=[list(t) for t in entry["prefix"]],
                     terms=proof["terms"], lower=pair(proof["lower"]),
                     threshold=pair(proof["threshold"]))
        size = self.record_bytes-entry["bytes"]+len(canonical(event).encode())
        need(size <= self.limits["max_record_bytes"]-65536, "cut record cap retains pending prefix")
        state = self.checked_state(self.entries[:index]+self.entries[index+1:],
                                   self.events+[event], size, self.expanded)
        self.problem.budget()
        self._state = state
        return proof

    def advance(self, steps):
        need(type(steps) is int and 0 <= steps <= 10000, "bounded expansion request")
        for _ in range(steps):
            pending = [e for e in self.entries if e["open"] is not None]
            if not pending:
                return "ALL_POLICY_SUPPORTS_EXPANDED_FEASIBILITY_UNRESOLVED"
            chosen = min(pending, key=lambda e: (-e["upper"], e["prefix"]))
            try:
                if not self.expand(chosen["prefix"]):
                    return "CAP_REACHED_ALL_PENDING_PREFIXES_RETAINED"
            except TimeoutError:
                return "INTERRUPTED_ALL_PENDING_PREFIXES_RETAINED"
        return "STEP_LIMIT_ALL_PENDING_PREFIXES_RETAINED"

    def snapshot(self):
        return self.state_snapshot(*self._state)

    def state_snapshot(self, entries, events, size, expanded):
        return dict(schema="hepta-q147-conditional-global-frontier-v1",
            problem_sha256=self.problem.input_sha256,
            method_sha256=self.problem.method_sha256, limits=dict(self.limits),
            expanded=expanded, record_bytes=size, events=copy.deepcopy(events),
            entries=[self.wire(e) for e in entries],
            initial_upper=pair(self.initial_upper),
            conditional_shared_weight_upper=pair(max(e["upper"] for e in entries)),
            source_authenticated=False, numeric_premises_attested=False,
            global_optimum_attained=False, model_forwards=0, optimizer_calls=0,
            candidates=0, production_promotions=0,
            persistence="Caller must atomically save these complete bytes; no filesystem owner or resume authority is granted.")

    @classmethod
    def replay(cls, problem, snapshot, expected_limits):
        need(snapshot["problem_sha256"] == problem.input_sha256 and
             snapshot["method_sha256"] == problem.method_sha256 and
             snapshot["limits"] == expected_limits, "exact input/method/cap binding")
        result = cls(problem, **expected_limits)
        need(len(snapshot["events"]) <= expected_limits["max_events"], "bounded replay")
        for event in snapshot["events"]:
            if event["op"] == "expand":
                need(set(event) == {"op", "prefix"}, "expansion event fields")
                need(result.expand(event["prefix"]), "replay cannot reset original caps")
            elif event["op"] == "exclude":
                need(set(event) == {"op", "prefix", "terms", "lower", "threshold"}, "cut event fields")
                proof = result.exclude(event["prefix"], event["terms"])
                need(pair(proof["lower"]) == event["lower"] and
                     pair(proof["threshold"]) == event["threshold"], "recomputed exact cut")
            else:
                raise ValueError("unknown frontier event")
        need(canonical(result.snapshot()) == canonical(snapshot), "complete replayed frontier mismatch")
        return result
