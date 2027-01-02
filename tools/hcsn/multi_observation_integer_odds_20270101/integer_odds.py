"""Bounded exact reference for binary hidden state and integer-odds channels."""

from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
import re


SCHEMA = "hepta.integer-odds-reference.v1"
CAPS = dict(states=64, channels=8, actions=16, step=16, scan=1024,
            iterations=128, arithmetic=2000000, bits=4096,
            input_bits=32, saved=576, head_bytes=2097152)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ratio(x):
    return f"{x.numerator}/{x.denominator}"


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


class Budget:
    def __init__(self, limits=None):
        limits = {} if limits is None else limits
        require(type(limits) is dict and set(limits) <= set(CAPS), "limit keys")
        require(all(type(v) is int and 0 < v <= CAPS[k] for k, v in limits.items()), "limit range")
        self.limits = CAPS | limits
        self.counts = dict(arithmetic=0, linear_solves=0, policy_evaluations=0,
                           cache_generations=0, cache_admissions=0)

    def q(self, x):
        self.counts["arithmetic"] += 1
        require(self.counts["arithmetic"] <= self.limits["arithmetic"], "arithmetic budget")
        x = F(x)
        require(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= self.limits["bits"], "rational bit budget")
        return x

    def read(self, s, input_value=False):
        width = self.limits["input_bits"] if input_value else self.limits["bits"]
        require(type(s) is str and len(s) <= 2 * width + 4 and
                re.fullmatch(r"-?(0|[1-9][0-9]*)/[1-9][0-9]*", s), "canonical ratio spelling")
        x = self.q(F(s))
        require(ratio(x) == s and max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= width, "canonical ratio range")
        return x

    def add(self, a, b):
        return self.q(a + b)

    def sub(self, a, b):
        return self.q(a - b)

    def mul(self, a, b):
        return self.q(a * b)

    def div(self, a, b):
        require(b != 0, "zero denominator")
        return self.q(a / b)

    def dot(self, a, b):
        require(len(a) == len(b), "dot shape")
        out = F(0)
        for x, y in zip(a, b):
            out = self.add(out, self.mul(x, y))
        return out


class Model:
    def __init__(self, raw, budget):
        self.b = budget
        require(type(raw) is dict and set(raw) == {"prior", "odds_base", "steps", "costs", "utilities"}, "task keys")
        require(type(raw["steps"]) is list and 1 <= len(raw["steps"]) <= budget.limits["channels"], "channel extent")
        require(all(type(d) is int and 1 <= d <= budget.limits["step"] for d in raw["steps"]), "step range")
        require(type(raw["costs"]) is list and len(raw["costs"]) == len(raw["steps"]), "cost extent")
        require(type(raw["utilities"]) is list and 1 <= len(raw["utilities"]) <= budget.limits["actions"], "utility extent")
        require(all(type(u) is list and len(u) == 2 for u in raw["utilities"]), "utility shape")
        self.prior = budget.read(raw["prior"], True)
        self.base = budget.read(raw["odds_base"], True)
        self.costs = tuple(budget.read(c, True) for c in raw["costs"])
        self.utilities = tuple(tuple(budget.read(v, True) for v in u) for u in raw["utilities"])
        require(0 <= self.prior <= 1 and self.base > 1, "prior or odds base")
        require(all(c > 0 for c in self.costs), "positive costs")
        self.raw = json.loads(canonical(raw))
        self.steps = tuple(raw["steps"])
        self.probabilities = tuple(budget.div(self.power(d), budget.add(1, self.power(d))) for d in self.steps)
        self.posteriors = {}
        self.I = self.interior()

    def power(self, k):
        require(type(k) is int and abs(k) <= self.b.limits["scan"] + 2 * self.b.limits["step"], "index budget")
        size = max(self.base.numerator.bit_length(), self.base.denominator.bit_length())
        require(size * abs(k) <= self.b.limits["bits"], "power bit budget")
        return self.b.q(self.base ** k)

    def posterior(self, k):
        if k not in self.posteriors:
            if self.prior in (0, 1):
                value = self.prior
            else:
                odds = self.b.mul(self.b.div(self.prior, self.b.sub(1, self.prior)), self.power(k))
                value = self.b.div(odds, self.b.add(1, odds))
            self.posteriors[k] = value
        return self.posteriors[k]

    def terminal(self, k):
        q = self.posterior(k)
        return [self.b.add(self.b.mul(q, u[0]), self.b.mul(self.b.sub(1, q), u[1])) for u in self.utilities]

    def stop(self, k):
        return max(self.terminal(k))

    def transitions(self, k, j):
        p, q = self.probabilities[j], self.posterior(k)
        a = self.b.add(self.b.mul(q, p), self.b.mul(self.b.sub(1, q), self.b.sub(1, p)))
        return ((k - self.steps[j], self.b.sub(1, a)), (k + self.steps[j], a))

    def interior(self):
        if self.prior in (0, 1):
            return []
        low, high, c = F(0), F(1), min(self.costs)
        maxima = [max(u[h] for u in self.utilities) for h in (0, 1)]
        for u in self.utilities:
            a, b = self.b.sub(maxima[0], u[0]), self.b.sub(maxima[1], u[1])
            slope = self.b.sub(a, b)
            if slope == 0:
                if b <= c:
                    return []
                continue
            edge = self.b.div(self.b.sub(c, b), slope)
            if slope > 0:
                low = max(low, edge)
            else:
                high = min(high, edge)
            if low >= high:
                return []
        require(0 < low < high < 1, "finite envelope")
        def within_scan(index):
            require(abs(index) <= self.b.limits["scan"], "grid scan budget")
            return self.posterior(index)
        k = 0
        while within_scan(k) <= low:
            k += 1
        while within_scan(k - 1) > low:
            k -= 1
        indices = []
        while within_scan(k) < high:
            require(len(indices) < self.b.limits["states"], "state budget")
            indices.append(k)
            k += 1
        return indices

    def weights(self, k, values):
        out = self.terminal(k)
        for j, cost in enumerate(self.costs):
            value = F(0)
            for to, chance in self.transitions(k, j):
                value = self.b.add(value, self.b.mul(chance, values[to] if to in values else self.stop(to)))
            out.append(self.b.sub(value, cost))
        return out


def solve(A, rhs, budget):
    """Exact dense Gauss-Jordan with multiple right hand sides."""
    if not A:
        return []
    budget.counts["linear_solves"] += 1
    n, width = len(A), len(rhs[0])
    work = [list(a) + list(b) for a, b in zip(A, rhs)]
    for col in range(n):
        pivot = next((i for i in range(col, n) if work[i][col] != 0), None)
        require(pivot is not None, "singular policy")
        work[col], work[pivot] = work[pivot], work[col]
        divisor = work[col][col]
        work[col] = [budget.div(x, divisor) for x in work[col]]
        for i in range(n):
            if i != col and work[i][col] != 0:
                factor = work[i][col]
                work[i] = [budget.sub(x, budget.mul(factor, y)) for x, y in zip(work[i], work[col])]
    return [row[n:n + width] for row in work]


def operators(model, policy):
    require(type(policy) is list and len(policy) == len(model.I) and
            all(type(j) is int and -1 <= j < len(model.steps) for j in policy), "policy shape")
    chosen = dict(zip(model.I, policy))
    S = [k for k in model.I if chosen[k] >= 0]
    Z = sorted((set(model.I) - set(S)) |
               {to for k in S for to, _ in model.transitions(k, chosen[k]) if to not in S})
    si, zi = {k: i for i, k in enumerate(S)}, {k: i for i, k in enumerate(Z)}
    P = [[F(0) for _ in S] for _ in S]
    B = [[F(0) for _ in Z] for _ in S]
    C = [[F(0) for _ in model.steps] for _ in S]
    for i, k in enumerate(S):
        C[i][chosen[k]] = F(1)
        for to, chance in model.transitions(k, chosen[k]):
            row, col = (P[i], si[to]) if to in si else (B[i], zi[to])
            row[col] = model.b.add(row[col], chance)
    A = [[model.b.sub(F(i == j), p) for j, p in enumerate(row)] for i, row in enumerate(P)]
    return S, Z, P, B, C, A


def assemble(model, source_I, cache, H, M):
    require(set(model.I) <= set(source_I), "new envelope exceeds cached interior")
    S, Z = cache["S"], cache["Z"]
    values = {k: model.stop(k) for k in source_I}
    boundary = [model.stop(k) for k in Z]
    for i, k in enumerate(S):
        values[k] = model.b.sub(model.b.dot(H[i], boundary), model.b.dot(M[i], model.costs))
    saved = sorted(set(source_I) | {0} | {k + sign * d for k in source_I for d in model.steps for sign in (-1, 1)})
    require(len(saved) <= model.b.limits["saved"], "saved state budget")
    lookup, rows = {k: i for i, k in enumerate(saved)}, []
    for k in saved:
        weights = model.weights(k, values)
        value = values[k] if k in values else model.stop(k)
        require(value == max(weights), "whole-interior Bellman optimality")
        action = weights.index(value)
        channel = action - len(model.utilities)
        children = [lookup.get(k - model.steps[channel], -1), lookup.get(k + model.steps[channel], -1)] if channel >= 0 else [-1, -1]
        require(channel < 0 or min(children) >= 0, "selected child extent")
        rows.append(dict(index=k, belief=ratio(model.posterior(k)), weights=list(map(ratio, weights)),
                         value=ratio(value), action=action, children=children))
    return dict(schema=SCHEMA, integer_grid="original_input_without_gcd_normalization",
                task=model.raw, cache=cache, indices=saved,
                initial_row=lookup[0], rows=rows)


def pack_matrix(A):
    return [list(map(ratio, row)) for row in A]


def compile_head(task, limits=None):
    budget = Budget(limits)
    model = Model(task, budget)
    policy, seen = [-1] * len(model.I), set()
    for _ in range(budget.limits["iterations"]):
        require(tuple(policy) not in seen, "policy revisited")
        seen.add(tuple(policy))
        budget.counts["policy_evaluations"] += 1
        S, Z, P, B, C, A = operators(model, policy)
        g = [model.stop(k) for k in Z]
        rhs = [[budget.sub(budget.dot(row, g), budget.dot(C[i], model.costs))] for i, row in enumerate(B)]
        result = solve(A, rhs, budget)
        values = {k: model.stop(k) for k in model.I}
        values.update({k: result[i][0] for i, k in enumerate(S)})
        updated = list(policy)
        for i, k in enumerate(model.I):
            weights = model.weights(k, values)
            if max(weights) > values[k]:
                action = weights.index(max(weights))
                updated[i] = max(-1, action - len(model.utilities))
        if updated == policy:
            policy = [max(-1, model.weights(k, values).index(values[k]) - len(model.utilities)) for k in model.I]
            break
        policy = updated
    else:
        raise ValueError("policy iteration budget")
    S, Z, P, B, C, A = operators(model, policy)
    HM = solve(A, [B[i] + C[i] for i in range(len(S))], budget)
    H, M = [row[:len(Z)] for row in HM], [row[len(Z):] for row in HM]
    budget.counts["cache_generations"] += 1
    cache = dict(schema=SCHEMA + ".cache", source_task=model.raw, I=model.I,
                 policy=policy, S=S, Z=Z, P=pack_matrix(P), B=pack_matrix(B),
                 C=pack_matrix(C), H=pack_matrix(H), M=pack_matrix(M))
    body = assemble(model, model.I, cache, H, M)
    text = canonical(body)
    require(len(text) <= budget.limits["head_bytes"], "head byte budget")
    return dict(head=text, stats=budget.counts.copy())


def admit_cache(cache, budget):
    budget.counts["cache_admissions"] += 1
    require(type(cache) is dict and set(cache) == {"schema", "source_task", "I", "policy", "S", "Z", "P", "B", "C", "H", "M"}, "cache keys")
    require(cache["schema"] == SCHEMA + ".cache", "cache schema")
    source = Model(cache["source_task"], budget)
    require(canonical(cache["I"]) == canonical(source.I), "complete source interior")
    S, Z, P, B, C, A = operators(source, cache["policy"])
    require(canonical(cache["S"]) == canonical(S) and canonical(cache["Z"]) == canonical(Z) and cache["P"] == pack_matrix(P) and
            cache["B"] == pack_matrix(B) and cache["C"] == pack_matrix(C), "cache source mapping")
    matrices = []
    for name, width in (("H", len(Z)), ("M", len(source.steps))):
        raw = cache[name]
        require(type(raw) is list and len(raw) == len(S) and
                all(type(row) is list and len(row) == width for row in raw), "cache matrix shape")
        matrices.append([[budget.read(x) for x in row] for row in raw])
    H, M = matrices
    for i in range(len(S)):
        require(all(x >= 0 for x in H[i] + M[i]) and budget.dot(H[i], [F(1)] * len(Z)) == 1, "cache mass or sign")
        for matrix, rhs in ((H, B), (M, C)):
            for j in range(len(rhs[i])):
                require(budget.dot(A[i], [row[j] for row in matrix]) == rhs[i][j], "cache residual")
    source_body = assemble(source, source.I, cache, H, M)
    actions = {row["index"]: max(-1, row["action"] - len(source.utilities)) for row in source_body["rows"]}
    require([actions[k] for k in source.I] == cache["policy"], "source canonical policy")
    return source, H, M


def parse_body(text, budget):
    require(type(text) is str and text.isascii() and len(text) <= budget.limits["head_bytes"], "head byte budget")
    depth, quoted, escaped = 0, False, False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            require(depth <= 32, "head depth budget")
        elif char in "]}":
            depth -= 1
            require(depth >= 0, "head depth")
    body = json.loads(text)
    require(canonical(body) == text and type(body) is dict and
            set(body) == {"schema", "integer_grid", "task", "cache", "indices", "initial_row", "rows"}, "canonical head")
    source, H, M = admit_cache(body["cache"], budget)
    model = Model(body["task"], budget)
    require(all(model.raw[k] == source.raw[k] for k in ("prior", "odds_base", "steps")), "fixed observation law")
    require(canonical(assemble(model, source.I, body["cache"], H, M)) == text, "complete saved head")
    return body


def edit_head(parent_text, task, limits=None):
    budget = Budget(limits)
    parent = parse_body(parent_text, budget)
    source, H, M = admit_cache(parent["cache"], budget)
    model = Model(task, budget)
    require(all(model.raw[k] == source.raw[k] for k in ("prior", "odds_base", "steps")), "fixed observation law")
    body = assemble(model, source.I, parent["cache"], H, M)
    text = canonical(body)
    require(len(text) <= budget.limits["head_bytes"], "head byte budget")
    return dict(head=text, stats=budget.counts.copy())


@dataclass(frozen=True)
class Row:
    index: int
    belief: str
    weights: tuple
    value: str
    action: int
    children: tuple


@dataclass(frozen=True)
class LoadedHead:
    identity: str
    rows: tuple
    initial_row: int
    actions: int
    channels: int
    stats: tuple


def load_head(text, limits=None):
    budget = Budget(limits)
    body = parse_body(text, budget)
    rows = tuple(Row(r["index"], r["belief"], tuple(r["weights"]), r["value"], r["action"], tuple(r["children"])) for r in body["rows"])
    return LoadedHead(hashlib.sha256(text.encode("ascii")).hexdigest(), rows, body["initial_row"],
                      len(body["task"]["utilities"]), len(body["task"]["steps"]), tuple(budget.counts.items()))


def initial_state(head):
    return dict(head_id=head.identity, row=head.initial_row)


def checked_row(head, state):
    require(type(head) is LoadedHead and type(state) is dict and set(state) == {"head_id", "row"} and
            state["head_id"] == head.identity, "state identity")
    require(type(state["row"]) is int and 0 <= state["row"] < len(head.rows), "state row")
    return head.rows[state["row"]]


def forward(head, state):
    row = checked_row(head, state)
    return dict(head_id=head.identity, row=state["row"], index=row.index, belief=row.belief,
                weights=list(row.weights), value=row.value, action=row.action, children=list(row.children))


def observe(head, state, channel, sign):
    row = checked_row(head, state)
    require(type(channel) is int and 0 <= channel < head.channels, "channel")
    require(type(sign) is int and sign in (-1, 1), "observation")
    chosen = row.action - head.actions
    require(chosen >= 0, "terminal state")
    require(channel == chosen, "selected observation channel")
    return dict(head_id=head.identity, row=row.children[0 if sign == -1 else 1])
