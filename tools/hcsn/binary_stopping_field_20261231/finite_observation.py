"""Exact finite-observation heads; remaining quota is a model state, not owner evidence."""

from dataclasses import asdict, dataclass, field

from .arbitrary_solver import ConstructionBudgetExceeded, Exact
from .field import ACTIONS, MAX_ARTIFACT_BYTES, canonical, identity, integer, pair, rational, strict_json, unpack


@dataclass(frozen=True)
class FiniteLimits:
    max_horizon: int = 64
    max_states: int = 2145
    max_rational_bits: int = 8192
    max_operations: int = 200_000
    max_artifact_bytes: int = MAX_ARTIFACT_BYTES

    def __post_init__(self):
        for name, low, high in (("max_horizon", 0, 64), ("max_states", 1, 2145),
                               ("max_rational_bits", 64, 8192), ("max_operations", 1, 200_000),
                               ("max_artifact_bytes", 1, MAX_ARTIFACT_BYTES)):
            integer(getattr(self, name), low, high)


@dataclass(frozen=True)
class FiniteObservationField:
    prior: object
    accuracy: object
    observation_cost: object
    observation_limit: int
    limits: FiniteLimits = field(default_factory=FiniteLimits)
    rows: tuple = field(init=False, repr=False)
    initial_state: int = field(init=False)
    rational_operations: int = field(init=False)
    largest_rational_bits: int = field(init=False)

    def __post_init__(self):
        b, p, c = map(rational, (self.prior, self.accuracy, self.observation_cost))
        if not 0 <= b <= 1 or not rational(1)/2 < p < 1 or c <= 0:
            raise ValueError("prior in [0,1], accuracy in (1/2,1), and positive cost required")
        integer(self.observation_limit, 0, 64)
        if type(self.limits) is not FiniteLimits:
            raise ValueError("validated FiniteLimits required")
        horizon = self.observation_limit
        if horizon > self.limits.max_horizon:
            raise ConstructionBudgetExceeded("max_horizon")
        count = (horizon + 1)*(horizon + 2)//2
        if count > self.limits.max_states:
            raise ConstructionBudgetExceeded("max_states")
        e = Exact(self.limits)
        for value in (b, p, c):
            e.checked(value)
        negative_p, drift, negative_c = e.sub(1, p), e.sub(e.mul(2, p), 1), e.sub(0, c)
        odds = None if b in (0, 1) else e.div(b, e.sub(1, b))
        multiplier = e.div(p, negative_p)
        if odds is not None:
            for _ in range(horizon):
                odds = e.div(odds, multiplier)
        beliefs = {}
        for index in range(-horizon, horizon + 1):
            posterior = b if odds is None else e.div(odds, e.add(1, odds))
            positive = e.add(negative_p, e.mul(drift, posterior))
            beliefs[index] = (posterior, e.sub(1, posterior), positive, e.sub(1, positive))
            if odds is not None and index < horizon:
                odds = e.mul(odds, multiplier)
        rows, positions = [], {}
        for remaining in range(horizon + 1):
            depth = horizon - remaining
            for index in range(-depth, depth + 1, 2):
                posterior, other, positive, negative = beliefs[index]
                terminal = max(posterior, other)
                action = 0 if posterior >= other else 1
                value, steps, success, observed, children = terminal, rational(0), terminal, None, None
                if remaining:
                    left, right = positions[(index-1, remaining-1)], positions[(index+1, remaining-1)]
                    children = (left, right)
                    observed = e.add(negative_c, e.add(e.mul(negative, rows[left][5]),
                                                      e.mul(positive, rows[right][5])))
                    if observed > terminal:
                        action, value = 2, observed
                        steps = e.add(1, e.add(e.mul(negative, rows[left][6]),
                                              e.mul(positive, rows[right][6])))
                        success = e.add(e.mul(negative, rows[left][7]),
                                        e.mul(positive, rows[right][7]))
                if (e.sub(success, e.mul(c, steps)) != value or not 0 <= steps <= remaining
                        or not 0 <= success <= 1):
                    raise ArithmeticError("finite Bellman value/time/success invariant failed")
                positions[(index, remaining)] = len(rows)
                rows.append((index, remaining, posterior, positive,
                             (posterior, other, observed), value, steps, success, action, children))
        operation_bound = 32*(horizon+1) + 16*count
        if len(rows) != count or e.operations > operation_bound:
            raise ArithmeticError("quadratic construction bound failed")
        for name, value in (("prior", b), ("accuracy", p), ("observation_cost", c),
                            ("rows", tuple(rows)), ("initial_state", positions[(0, horizon)]),
                            ("rational_operations", e.operations),
                            ("largest_rational_bits", e.largest_rational_bits)):
            object.__setattr__(self, name, value)

    def document(self):
        task = dict(initial_belief=pair(self.prior), emission_correct=pair(self.accuracy),
                    observation_cost=pair(self.observation_cost), maximum_observations=self.observation_limit,
                    hidden_state="fixed binary", observations="iid given hidden state",
                    utility=[[1, 0], [0, 1]], discount=[1, 1])
        rows = [dict(net_index=k, remaining=h, belief=pair(b), positive=pair(a),
                     q=[pair(x) if x is not None else None for x in qs],
                     action_mask=[True, True, h > 0], value=pair(v), expected_steps=pair(t),
                     success_probability=pair(s), action=action,
                     observation_children=list(children) if children is not None else None)
                for k, h, b, a, qs, v, t, s, action, children in self.rows]
        return dict(schema="hepta.hcsn.finite-observation-head.v1", task=task,
                    task_identity=identity(canonical(task)), limits=asdict(self.limits),
                    initial_state=self.initial_state, action_labels=list(ACTIONS), rows=rows,
                    tie_rule="terminal before observation; state 0 before state 1",
                    transition_scope="counterfactual children stored; observe API requires optimal observe",
                    operation_count=self.rational_operations,
                    operation_bound=32*(self.observation_limit+1)+16*len(rows),
                    largest_rational_bits=self.largest_rational_bits,
                    state_count_formula="(H+1)*(H+2)/2", bit_complexity_claimed=False,
                    owner_currentness_verified=False, physical_deadline_bound=False,
                    production_adoption=False, native_profile_qualified=False)

    def dumps(self):
        payload = canonical(self.document())
        if len(payload) > self.limits.max_artifact_bytes:
            raise ConstructionBudgetExceeded("max_artifact_bytes")
        return payload


@dataclass(frozen=True)
class LoadedFiniteObservationHead:
    payload: bytes
    rows: tuple = field(init=False, repr=False)
    initial_state: int = field(init=False)
    artifact_identity: str = field(init=False)

    def __post_init__(self):
        document = strict_json(self.payload)
        try:
            task = document["task"]
            model = FiniteObservationField(unpack(task["initial_belief"]),
                unpack(task["emission_correct"]), unpack(task["observation_cost"]),
                task["maximum_observations"], FiniteLimits(**document["limits"]))
            if model.dumps() != self.payload:
                raise ValueError("artifact differs from its complete finite observation field")
        except (KeyError, TypeError, IndexError) as error:
            raise ValueError("incomplete finite observation artifact") from error
        object.__setattr__(self, "rows", model.rows)
        object.__setattr__(self, "initial_state", model.initial_state)
        object.__setattr__(self, "artifact_identity", identity(self.payload))

    def forward(self, state):
        integer(state, 0, len(self.rows)-1)
        k, h, _, _, qs, value, steps, success, action, _ = self.rows[state]
        return dict(net_index=k, remaining=h, q=qs, action_mask=(True, True, h > 0),
                    action=action, value=value, expected_steps=steps, success_probability=success,
                    artifact_identity=self.artifact_identity)

    def observe(self, state, symbol):
        integer(state, 0, len(self.rows)-1)
        if type(symbol) is not str or symbol not in ("negative", "positive"):
            raise ValueError("declared observation symbol required")
        row = self.rows[state]
        if row[1] == 0 or row[8] != 2:
            raise ValueError("terminal policy state cannot consume an observation")
        child = row[9][int(symbol == "positive")]
        if self.rows[child][1] != row[1]-1:
            raise ArithmeticError("remaining observation quota did not decrease")
        return child


@dataclass(frozen=True)
class FiniteRebaseProposal:
    new_head: bytes
    statement: bytes


def _finite_statement(old_payload, old, current, new_payload, new):
    integer(current, 0, len(old["rows"])-1)
    anchor = old["rows"][current]
    posterior = rational(unpack(anchor["belief"]))
    if (new["task"]["initial_belief"] != pair(posterior)
            or new["task"]["maximum_observations"] != anchor["remaining"]):
        raise ValueError("rebase must inherit the exact posterior and remaining quota")
    for name in ("emission_correct", "observation_cost"):
        if old["task"][name] != new["task"][name]:
            raise ValueError("rebase must preserve the observation law and cost")
    lookup = {(r["net_index"], r["remaining"]): i for i, r in enumerate(old["rows"])}
    mapping = {i: lookup[(r["net_index"]+anchor["net_index"], r["remaining"])]
               for i, r in enumerate(new["rows"])}
    if mapping[new["initial_state"]] != current:
        raise ValueError("new initial row is not the original current row")
    for new_state, old_state in mapping.items():
        a, b = new["rows"][new_state], old["rows"][old_state]
        for name in ("remaining", "belief", "positive", "q", "action_mask", "value",
                     "expected_steps", "success_probability", "action"):
            if a[name] != b[name]:
                raise ValueError("finite conditional future differs in " + name)
        children = a["observation_children"]
        if (None if children is None else [mapping[c] for c in children]) != b["observation_children"]:
            raise ValueError("finite budget transitions do not commute")
    return dict(schema="hepta.hcsn.finite-observation-rebase.v1",
                old_artifact_identity=identity(old_payload), new_artifact_identity=identity(new_payload),
                old_task_identity=old["task_identity"], new_task_identity=new["task_identity"],
                current_state=current, inherited_remaining=anchor["remaining"],
                old_net_index=anchor["net_index"], new_initial_state=new["initial_state"],
                correspondence=[[old_state, new_state] for new_state, old_state in sorted(mapping.items())],
                scope="all counterfactual budget-feasible future words; runtime observe follows optimal policy",
                membership_only=True, owner_currentness_verified=False, migration_executed=False,
                objective_class_authorized=False, physical_deadline_reset=False,
                prior_cost_and_actual_count="must remain with the original owner")


def propose_finite_rebase(old_payload, current_state, limits=None):
    loaded = LoadedFiniteObservationHead(old_payload)
    old = strict_json(loaded.payload)
    integer(current_state, 0, len(old["rows"])-1)
    row = old["rows"][current_state]
    model = FiniteObservationField(rational(unpack(row["belief"])),
        unpack(old["task"]["emission_correct"]), unpack(old["task"]["observation_cost"]),
        row["remaining"], FiniteLimits(**old["limits"]) if limits is None else limits)
    payload = model.dumps()
    return FiniteRebaseProposal(payload, canonical(_finite_statement(
        old_payload, old, current_state, payload, model.document())))


def verify_finite_rebase(old_payload, current_state, new_payload, statement):
    old = strict_json(LoadedFiniteObservationHead(old_payload).payload)
    integer(current_state, 0, len(old["rows"])-1)
    new = strict_json(LoadedFiniteObservationHead(new_payload).payload)
    expected = _finite_statement(old_payload, old, current_state, new_payload, new)
    if strict_json(statement) != expected or canonical(expected) != statement:
        raise ValueError("finite rebase statement differs from the exact heads and current row")
    return True
