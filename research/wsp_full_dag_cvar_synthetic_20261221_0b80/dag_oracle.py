"""Exact finite-DAG CVaR planning. Pure rational synthetic qualification only.

Module initialization defines types and rational constants only. No planning,
random sampling, model imports, or external data reads occur during import.
The policy family is deterministic Markov policies on (physical state, fee),
plus a single root draw between at most two such complete policies.
"""
from dataclasses import dataclass
from fractions import Fraction as F


ZERO, ONE = F(0), F(1)


def frac(x):
    if not isinstance(x, str):
        raise TypeError("rational input must be an explicit string")
    return F(x)


@dataclass(frozen=True)
class Pair:
    reward: F
    hinge: F


@dataclass(frozen=True)
class Graph:
    physical: tuple
    fees: tuple
    posterior: tuple
    legal: tuple
    edges: tuple
    root: int
    formal_zero_edges: int


def expand(raw):
    """Normalize rational row masses; retain every formal edge, including zero.

    Original node indices must be a topological order. Fees belong to edges;
    terminal rewards include the entire accumulated fee exactly once.
    """
    nodes = raw["nodes"]
    if not nodes:
        raise ValueError("empty graph")
    root = int(raw.get("root", 0))
    initial = frac(raw.get("initial_fee", "0"))
    if not 0 <= root < len(nodes) or initial < 0:
        raise ValueError("invalid root or initial fee")
    physical_rows, legal_rows, posterior = [], [], []
    for i, node in enumerate(nodes):
        p = frac(node["p_positive"])
        legal = tuple(sorted(node["terminal_actions"] + [int(a) for a in node["continuations"]]))
        if not 0 <= p <= 1 or not legal or len(set(legal)) != len(legal):
            raise ValueError("invalid posterior or action set")
        if any(a not in (0, 4, 5) for a in node["terminal_actions"]):
            raise ValueError("invalid terminal action")
        rows = {}
        for action, raw_edges in node["continuations"].items():
            a = int(action)
            if a not in (1, 2, 3) or not raw_edges:
                raise ValueError("invalid continuation action")
            converted = tuple((frac(e["mass"]), int(e["target"]), frac(e["fee"])) for e in raw_edges)
            if any(p0 < 0 or not i < j < len(nodes) or fee < 0 for p0, j, fee in converted):
                raise ValueError("invalid mass, topology, or fee")
            total = sum((p0 for p0, _, _ in converted), ZERO)
            if total <= 0:
                raise ValueError("row has no positive mass")
            rows[a] = tuple((p0 / total, j, fee) for p0, j, fee in converted)
        physical_rows.append(rows)
        legal_rows.append(legal)
        posterior.append(p)
    fees_by_node = [set() for _ in nodes]
    fees_by_node[root].add(initial)
    for i in range(root, len(nodes)):
        for fee in sorted(fees_by_node[i]):
            for row in physical_rows[i].values():
                for _, j, increment in row:
                    fees_by_node[j].add(fee + increment)
    keys = tuple((i, fee) for i, fees in enumerate(fees_by_node) for fee in sorted(fees))
    index = {key: k for k, key in enumerate(keys)}
    edges, zeros = [], 0
    for k, (i, fee) in enumerate(keys):
        rows = {}
        for a, row in physical_rows[i].items():
            rows[a] = tuple((p0, index[(j, fee + inc)]) for p0, j, inc in row)
            assert all(target > k for _, target in rows[a])
            assert sum((p0 for p0, _ in rows[a]), ZERO) == 1
            zeros += sum(p0 == 0 for p0, _ in rows[a])
        edges.append(rows)
    return Graph(tuple(i for i, _ in keys), tuple(fee for _, fee in keys),
                 tuple(posterior[i] for i, _ in keys), tuple(legal_rows[i] for i, _ in keys),
                 tuple(edges), index[(root, initial)], zeros)


def terminal_pair(graph, node, action, eta):
    fee = graph.fees[node]
    if action == 0:
        return Pair(-fee, max(fee - eta, ZERO))
    assert action in (4, 5)
    win = graph.posterior[node] if action == 5 else ONE - graph.posterior[node]
    return Pair(2 * win - 1 - fee,
                win * max(fee - 1 - eta, ZERO) + (1 - win) * max(fee + 1 - eta, ZERO))


def full_support(graph):
    atoms = set()
    for i, legal in enumerate(graph.legal):
        if 0 in legal:
            atoms.add(graph.fees[i])
        if 4 in legal or 5 in legal:
            atoms.update((graph.fees[i] - 1, graph.fees[i] + 1))
    assert atoms
    return tuple(sorted(atoms))


def forward_pmf(graph, policy):
    """Exact loss PMF, with actual binary terminal outcomes, for a fixed policy."""
    assert len(policy) == len(graph.legal)
    assert all(a in legal for a, legal in zip(policy, graph.legal))
    flow = [ZERO] * len(policy)
    flow[graph.root] = ONE
    losses = {}
    for i, (mass, action) in enumerate(zip(flow, policy)):
        if mass == 0:
            continue
        fee = graph.fees[i]
        if action in (1, 2, 3):
            for p0, target in graph.edges[i][action]:
                flow[target] += mass * p0
        elif action == 0:
            losses[fee] = losses.get(fee, ZERO) + mass
        else:
            win = graph.posterior[i] if action == 5 else 1 - graph.posterior[i]
            for loss, probability in ((fee - 1, win), (fee + 1, 1 - win)):
                if probability:
                    losses[loss] = losses.get(loss, ZERO) + mass * probability
    assert sum(losses.values(), ZERO) == 1
    return losses


def mean(pmf):
    return -sum((loss * mass for loss, mass in pmf.items()), ZERO)


def hinge(pmf, eta):
    return sum((mass * max(loss - eta, ZERO) for loss, mass in pmf.items()), ZERO)


def tail(pmf, alpha):
    assert ZERO <= alpha < ONE
    left = 1 - alpha
    total = ZERO
    for loss in sorted(pmf, reverse=True):
        take = min(left, pmf[loss])
        total += take * loss
        left -= take
        if left == 0:
            break
    assert left == 0
    return total / (1 - alpha)


class BudgetExceeded(Exception):
    pass


@dataclass
class Budget:
    max_calls: int
    max_state_visits: int
    requested: int = 0
    started: int = 0
    completed: int = 0
    state_visits: int = 0

    def begin(self):
        self.requested += 1
        if self.started >= self.max_calls:
            raise BudgetExceeded("ORACLE_CALL_CAP")
        self.started += 1

    def visit(self):
        if self.state_visits >= self.max_state_visits:
            raise BudgetExceeded("ORACLE_STATE_VISIT_CAP")
        self.state_visits += 1

    def receipt(self):
        return dict(max_calls=self.max_calls, max_state_visits=self.max_state_visits,
                    requested=self.requested, started=self.started, completed=self.completed,
                    state_visits=self.state_visits, aborted=self.started - self.completed)


@dataclass(frozen=True)
class Witness:
    mode: str
    slope: F
    eta: F
    policy: tuple
    values: tuple
    q_values: tuple
    point: Pair


def rank(pair, mode, slope, action):
    if mode == "max_reward":
        return pair.reward, -pair.hinge, -action
    if mode == "min_hinge":
        return -pair.hinge, pair.reward, -action
    if mode == "support":
        return pair.reward - slope * pair.hinge, -pair.hinge, -action
    raise ValueError("unknown oracle mode")


def oracle(graph, eta, mode, slope, budget):
    assert slope >= 0
    budget.begin()
    n = len(graph.legal)
    values, policies, q_values = [None] * n, [None] * n, [None] * n
    for i in range(n - 1, -1, -1):
        budget.visit()
        q = {}
        for action in graph.legal[i]:
            if action in (1, 2, 3):
                q[action] = Pair(sum((p0 * values[j].reward for p0, j in graph.edges[i][action]), ZERO),
                                 sum((p0 * values[j].hinge for p0, j in graph.edges[i][action]), ZERO))
            else:
                q[action] = terminal_pair(graph, i, action, eta)
        chosen = max(graph.legal[i], key=lambda action: rank(q[action], mode, slope, action))
        values[i], policies[i], q_values[i] = q[chosen], chosen, q
    budget.completed += 1
    return Witness(mode, slope, eta, tuple(policies), tuple(values), tuple(q_values), values[graph.root])


def deterministic(witness):
    return dict(policies=(witness.policy,), weights=(ONE,), reward=witness.point.reward,
                hinge=witness.point.hinge)


def mixed(low, high, bound):
    assert low.point.hinge <= bound < high.point.hinge
    width = high.point.hinge - low.point.hinge
    assert width > 0
    weight = (bound - low.point.hinge) / width
    assert 0 <= weight < 1
    return dict(policies=(low.policy, high.policy), weights=(1 - weight, weight),
                reward=(1 - weight) * low.point.reward + weight * high.point.reward,
                hinge=bound)


def better(old, new):
    return new if old is None or new["reward"] > old["reward"] else old


def solve_eta(graph, eta, alpha, cap, budget, baseline):
    """One linear resource constraint; returns exact primal and dual witnesses.

    Endpoint tie rules are part of the algorithm. A capped call discards its
    partial backward pass while preserving every completed feasible mixture.
    """
    bound = (1 - alpha) * (cap - eta)
    trace, duals = [], []
    best = None
    baseline_pmf = baseline["pmf"]
    bh = hinge(baseline_pmf, eta)
    if bh <= bound:
        best = dict(policies=(baseline["policy"],), weights=(ONE,),
                    reward=baseline["reward"], hinge=bh)
    upper = 1 - graph.fees[graph.root]
    status, reason, certificate = "incomplete", None, None
    if bound < 0:
        return dict(status="infeasible", reason="NONNEGATIVE_HINGE_NEGATIVE_BOUND", eta=eta,
                    bound=bound, best=None, upper=None, trace=trace, duals=duals,
                    certificate=dict(lower_hinge=ZERO), budget=budget.receipt())
    try:
        high = oracle(graph, eta, "max_reward", ZERO, budget)
        trace.append(high)
        upper = high.point.reward
        if high.point.hinge <= bound:
            best = better(best, deterministic(high))
            status, certificate = "optimal", dict(kind="UNCONSTRAINED_FEASIBLE", dual_upper=upper)
        else:
            low = oracle(graph, eta, "min_hinge", ZERO, budget)
            trace.append(low)
            if low.point.hinge > bound:
                status, upper = "infeasible", None
                certificate = dict(kind="MIN_HINGE_INFEASIBLE", lower_hinge=low.point.hinge)
                assert best is None
            elif low.point.hinge == bound:
                best = better(best, deterministic(low))
                upper = low.point.reward
                status, certificate = "optimal", dict(kind="MIN_HINGE_FACE", face_reward_upper=upper)
            else:
                seen = {(low.point.hinge, low.point.reward), (high.point.hinge, high.point.reward)}
                while True:
                    assert low.point.hinge < bound < high.point.hinge
                    best = better(best, mixed(low, high, bound))
                    slope = (high.point.reward - low.point.reward) / (high.point.hinge - low.point.hinge)
                    assert slope >= 0
                    common = low.point.reward - slope * low.point.hinge
                    assert common == high.point.reward - slope * high.point.hinge
                    point = oracle(graph, eta, "support", slope, budget)
                    trace.append(point)
                    maximum = point.point.reward - slope * point.point.hinge
                    assert maximum >= common
                    dual = maximum + slope * bound
                    upper = min(upper, dual)
                    duals.append(dict(slope=slope, intercept=maximum, upper=dual,
                                      low=(low.point.hinge, low.point.reward),
                                      high=(high.point.hinge, high.point.reward)))
                    assert best["reward"] <= upper
                    if maximum == common:
                        assert best["reward"] == dual
                        status = "optimal"
                        certificate = dict(kind="MATCHED_PRIMAL_DUAL", slope=slope,
                                           intercept=maximum, dual_upper=dual)
                        break
                    key = (point.point.hinge, point.point.reward)
                    assert key not in seen, "strict support improvement repeated a prior frontier point"
                    seen.add(key)
                    if point.point.hinge == bound:
                        best = better(best, deterministic(point))
                        assert best["reward"] == dual
                        status = "optimal"
                        certificate = dict(kind="EXACT_BOUND_POINT", slope=slope,
                                           intercept=maximum, dual_upper=dual)
                        break
                    if point.point.hinge < bound:
                        low = point
                    else:
                        high = point
    except BudgetExceeded as exc:
        reason = str(exc)
    if best is not None and upper is not None:
        assert best["reward"] <= upper
    return dict(status=status, reason=reason, eta=eta, bound=bound, best=best, upper=upper,
                trace=trace, duals=duals, certificate=certificate, budget=budget.receipt())


def mixture_pmf(graph, candidate):
    losses = {}
    assert sum(candidate["weights"], ZERO) == 1
    for policy, weight in zip(candidate["policies"], candidate["weights"]):
        assert weight >= 0
        for loss, mass in forward_pmf(graph, policy).items():
            losses[loss] = losses.get(loss, ZERO) + weight * mass
    return {loss: mass for loss, mass in losses.items() if mass}


def solve(graph, alpha, cap, budget):
    assert ZERO <= alpha < ONE
    policy = tuple(legal[0] for legal in graph.legal)
    pmf = forward_pmf(graph, policy)
    baseline = dict(policy=policy, pmf=pmf, reward=mean(pmf), cvar=tail(pmf, alpha))
    best = None
    if baseline["cvar"] <= cap:
        best = dict(policies=(policy,), weights=(ONE,), reward=baseline["reward"],
                    hinge=None, eta=None)
    unconstrained_upper = 1 - graph.fees[graph.root]
    atoms = full_support(graph)
    results = []
    for eta in atoms:
        result = solve_eta(graph, eta, alpha, cap, budget, baseline)
        results.append(result)
        for witness in result["trace"]:
            if witness.mode == "max_reward":
                unconstrained_upper = min(unconstrained_upper, witness.point.reward)
        if result["best"] is not None:
            item = dict(result["best"], eta=eta)
            best = better(best, item)
        if result["status"] == "incomplete":
            break
    complete = len(results) == len(atoms) and all(r["status"] != "incomplete" for r in results)
    uppers = [r["upper"] for r in results if r["upper"] is not None]
    if len(results) < len(atoms):
        uppers.append(unconstrained_upper)
    upper = max(uppers) if uppers else None
    if best is not None:
        actual = mixture_pmf(graph, best)
        risk = tail(actual, alpha)
        assert mean(actual) == best["reward"] and risk <= cap
        best = dict(best, pmf=actual, cvar=risk)
        assert upper is not None and best["reward"] <= upper
    if complete:
        assert (best is None) == (upper is None)
        if best is not None:
            assert best["reward"] == upper
    return dict(status=("optimal" if best is not None else "infeasible") if complete else "incomplete",
                best=best, upper=upper, eta_results=results, eta_count=len(atoms),
                baseline=baseline, budget=budget.receipt(),
                baseline_pmf_passes=1,
                final_candidate_policy_pmf_passes=0 if best is None else len(best["policies"]),
                budget_limited=not complete)
