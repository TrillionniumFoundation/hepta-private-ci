"""Immutable exact parameter heads for an explicitly supplied rational prior."""

from dataclasses import asdict, dataclass, field

from .arbitrary_solver import ConstructionLimits, compile_arbitrary_prior
from .field import ACTIONS, MAX_ARTIFACT_BYTES, canonical, identity, integer, pair, strict_json, unpack


@dataclass(frozen=True)
class ArbitraryPriorStoppingField:
    prior: object
    accuracy: object
    observation_cost: object
    limits: ConstructionLimits = field(default_factory=ConstructionLimits)
    solution: object = field(init=False, repr=False)

    def __post_init__(self):
        result = compile_arbitrary_prior(self.prior, self.accuracy,
                                         self.observation_cost, self.limits)
        object.__setattr__(self, "prior", result.prior)
        object.__setattr__(self, "accuracy", result.accuracy)
        object.__setattr__(self, "observation_cost", result.cost)
        object.__setattr__(self, "solution", result)

    def document(self):
        result = self.solution
        task = dict(hidden_state="fixed binary state", initial_belief=pair(self.prior),
                    conditional_observations="iid given hidden state",
                    positive_symbol_means="evidence for state 0",
                    emission_correct=pair(self.accuracy), terminal_utility=[[1, 0], [0, 1]],
                    action_cost=[0, 0], observation_cost=pair(self.observation_cost),
                    discount=[1, 1], horizon="unbounded with finite expected stopping",
                    other_observation_laws="not admitted")
        return dict(
            schema="hepta.hcsn.arbitrary-prior-stopping-head.v1",
            task=task, task_identity=identity(canonical(task)), limits=asdict(self.limits),
            state_indices=list(result.indices), initial_state=result.initial_state,
            interior_indices=list(result.interior),
            outer_bounds=list(result.outer_bounds) if result.outer_bounds is not None else None,
            beliefs=[pair(x) for x in result.beliefs],
            positive_observation=[pair(x) for x in result.positive_probabilities],
            action_labels=list(ACTIONS), actions=list(result.actions),
            children=[list(x) if x is not None else None for x in result.children],
            linear_head=dict(shape=[len(result.indices), 3], input="one-hot admitted state index",
                orientation="q = transpose(one_hot_state) * weights",
                weights=[[pair(x) for x in row] for row in result.weights]),
            values=[pair(x) for x in result.values],
            expected_steps=[pair(x) for x in result.expected_steps],
            success_probability=[pair(x) for x in result.success_probabilities],
            tie_rule="terminal before observation; state 0 before state 1",
            construction=dict(algorithm="exact all-stop monotone policy expansion v1",
                policy_evaluations=result.policy_evaluations,
                policy_evaluation_bound=len(result.interior) + 1,
                improvement_additions=[list(x) for x in result.improvement_additions],
                discovery_steps=result.discovery_steps,
                rational_api_operations=result.rational_operations,
                largest_materialized_rational_bits=result.largest_rational_bits,
                bit_operation_complexity_claimed=False, gradient_steps=0,
                learned_examples=0, gpu_calls=0, materialized_q_scalars=3*len(result.indices)),
            scope="exact optimal controller on the declared prior odds orbit",
            state_migration="new genesis or independently authorized trusted observation replay",
            production_adoption=False, native_profile_qualified=False)

    def dumps(self):
        data = canonical(self.document())
        if len(data) > MAX_ARTIFACT_BYTES:
            raise ValueError("materialized artifact exceeds the declared byte budget")
        return data


@dataclass(frozen=True)
class LoadedArbitraryPriorHead:
    payload: bytes
    weights: tuple = field(init=False)
    children: tuple = field(init=False)
    initial_state: int = field(init=False)
    artifact_identity: str = field(init=False)

    def __post_init__(self):
        document = strict_json(self.payload)
        try:
            task = document["task"]
            limits = ConstructionLimits(**document["limits"])
            model = ArbitraryPriorStoppingField(unpack(task["initial_belief"]),
                unpack(task["emission_correct"]), unpack(task["observation_cost"]), limits)
            if model.dumps() != self.payload:
                raise ValueError("artifact differs from its exact declared prior field")
            weights = tuple(tuple(unpack(x) for x in row)
                            for row in document["linear_head"]["weights"])
            children = tuple(None if x is None else tuple(x) for x in document["children"])
        except (KeyError, TypeError, IndexError) as error:
            raise ValueError("incomplete arbitrary-prior artifact") from error
        object.__setattr__(self, "weights", weights)
        object.__setattr__(self, "children", children)
        object.__setattr__(self, "initial_state", document["initial_state"])
        object.__setattr__(self, "artifact_identity", identity(self.payload))

    def forward(self, state):
        integer(state, 0, len(self.weights) - 1)
        row = self.weights[state]
        action = max(range(3), key=lambda a: row[a])
        return dict(action=action, action_label=ACTIONS[action], q=row,
                    value=row[action], artifact_identity=self.artifact_identity)

    def observe(self, state, symbol):
        integer(state, 0, len(self.weights) - 1)
        if type(symbol) is not str or symbol not in ("negative", "positive"):
            raise ValueError("declared observation symbol required")
        children = self.children[state]
        if children is None:
            raise ValueError("terminal state cannot consume another observation")
        return children[int(symbol == "positive")]
