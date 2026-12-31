"""Direct rational weights for a specified binary sequential decision problem."""
from dataclasses import dataclass, field
from fractions import Fraction
import hashlib
import json

INPUT_BITS = 64
OUTPUT_BITS = 12288
MAX_THRESHOLD = 64
MAX_JSON_DEPTH = 32
MAX_ARTIFACT_BYTES = 4 << 20
ACTIONS = ("predict_state_0", "predict_state_1", "observe")


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("integer outside the declared domain")
    return value


def rational(value):
    if type(value) not in (int, Fraction):
        raise ValueError("exact int or Fraction required")
    value = Fraction(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > INPUT_BITS:
        raise ValueError("input rational exceeds 64 bits")
    return value


def pair(value):
    value = Fraction(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > OUTPUT_BITS:
        raise ValueError("materialized rational exceeds the output profile")
    return [value.numerator, value.denominator]


def unpack(value):
    if type(value) is not list or len(value) != 2:
        raise ValueError("canonical rational pair required")
    if any(type(x) is not int for x in value) or value[1] <= 0:
        raise ValueError("canonical rational integers required")
    result = Fraction(*value)
    if pair(result) != value:
        raise ValueError("noncanonical rational")
    return result


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def identity(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class StoppingField:
    accuracy: Fraction
    observation_cost: Fraction
    capacity: int = MAX_THRESHOLD
    threshold: int = field(init=False)

    def __post_init__(self):
        p = rational(self.accuracy)
        c = rational(self.observation_cost)
        if not Fraction(1, 2) < p < 1 or c <= 0:
            raise ValueError("accuracy in (1/2,1) and positive observation cost required")
        integer(self.capacity, 0, MAX_THRESHOLD)
        object.__setattr__(self, "accuracy", p)
        object.__setattr__(self, "observation_cost", c)
        if c < self.price(self.capacity):
            raise ValueError("optimal threshold exceeds the declared capacity")
        low, high = 0, self.capacity
        while low < high:
            middle = (low + high) // 2
            if c >= self.price(middle):
                high = middle
            else:
                low = middle + 1
        object.__setattr__(self, "threshold", low)

    @property
    def odds_ratio(self):
        return (1 - self.accuracy) / self.accuracy

    @property
    def drift(self):
        return 2 * self.accuracy - 1

    def price(self, threshold):
        integer(threshold, 0, MAX_THRESHOLD)
        r = self.odds_ratio
        x = r ** threshold
        return self.drift * (1-r) * x / (
            1 + (2*threshold+1)*(1-r)*x - r*x*x)

    def posterior(self, index):
        integer(index, -MAX_THRESHOLD-1, MAX_THRESHOLD+1)
        b = 1 / (1 + self.odds_ratio ** abs(index))
        return b if index >= 0 else 1-b

    def stopping_success(self, threshold):
        integer(threshold, 0, MAX_THRESHOLD)
        return 1 / (1 + self.odds_ratio ** threshold)

    def origin_steps(self, threshold):
        integer(threshold, 0, MAX_THRESHOLD)
        x = self.odds_ratio ** threshold
        return threshold*(1-x)/(self.drift*(1+x))

    def expected_steps(self, index):
        integer(index, -MAX_THRESHOLD-1, MAX_THRESHOLD+1)
        if abs(index) >= self.threshold:
            return Fraction(0)
        return self.origin_steps(self.threshold) - self.origin_steps(abs(index))

    def value(self, index):
        b = self.posterior(index)
        if abs(index) >= self.threshold:
            return max(b, 1-b)
        return self.stopping_success(self.threshold) - self.observation_cost*self.expected_steps(index)

    def action_values(self, index):
        integer(index, -MAX_THRESHOLD, MAX_THRESHOLD)
        b = self.posterior(index)
        positive = (1-self.accuracy) + self.drift*b
        observe = (-self.observation_cost + positive*self.value(index+1)
                   + (1-positive)*self.value(index-1))
        return (b, 1-b, observe)

    def document(self):
        m = self.threshold
        indices = list(range(-m, m+1))
        beliefs = [self.posterior(k) for k in indices] + [Fraction(1), Fraction(0)]
        q = [self.action_values(k) for k in indices]
        q.extend(((Fraction(1), Fraction(0), 1-self.observation_cost),
                  (Fraction(0), Fraction(1), 1-self.observation_cost)))
        actions = [max(range(3), key=lambda a: row[a]) for row in q]
        values = [self.value(k) for k in indices] + [Fraction(1), Fraction(1)]
        expected_actions = ([1] + [2]*(2*m-1) + [0] if m else [0]) + [0, 1]
        if actions != expected_actions or any(max(row) != value for row, value in zip(q, values)):
            raise ArithmeticError("authored field violates its Bellman identity")
        children = [([i-1, i+1] if actions[i] == 2 else None) for i in range(len(q))]
        task = dict(hidden_state="fixed binary state", initial_belief=[1, 2],
                    conditional_observations="iid given hidden state",
                    positive_symbol_means="evidence for state 0",
                    emission_correct=pair(self.accuracy),
                    terminal_utility=[[1, 0], [0, 1]], action_cost=[0, 0],
                    observation_cost=pair(self.observation_cost), discount=[1, 1],
                    horizon="unbounded with finite expected stopping",
                    other_observation_laws="not admitted")
        return dict(schema="hepta.hcsn.binary-stopping-field-head.v1",
            task=task, task_identity=identity(canonical(task)),
            capacity=self.capacity, threshold=m,
            cost_region=dict(lower_inclusive=pair(self.price(m)),
                             upper_exclusive=pair(self.price(m-1)) if m else None),
            state_indices=indices+["certain_state_0", "certain_state_1"],
            initial_state=m, beliefs=[pair(b) for b in beliefs],
            positive_observation=[pair((1-self.accuracy)+self.drift*b) for b in beliefs],
            children=children, action_labels=list(ACTIONS), actions=actions,
            linear_head=dict(shape=[len(q), 3], input="one-hot admitted state index",
                             orientation="q = transpose(one_hot_state) * weights",
                             weights=[[pair(v) for v in row] for row in q]),
            values=[pair(v) for v in values],
            expected_steps=[pair(self.expected_steps(k)) for k in indices]+[[0, 1], [0, 1]],
            success_probability=[pair(self.stopping_success(m)) for k in indices]+[[1, 1], [1, 1]],
            tie_rule="terminal before observation; state 0 before state 1",
            construction=dict(gradient_steps=0, learned_examples=0, gpu_calls=0,
                              free_task_parameters=["emission_correct", "observation_cost"],
                              materialized_q_scalars=3*len(q)),
            scope="optimal controller for the declared binary law; no general semantic model",
            production_adoption=False, native_profile_qualified=False)

    def dumps(self):
        data = canonical(self.document())
        if len(data) > MAX_ARTIFACT_BYTES:
            raise ValueError("materialized artifact exceeds the declared byte budget")
        return data


def check_json_depth(data):
    depth, quoted, escaped = 0, False, False
    for token in data:
        if quoted:
            if escaped:
                escaped = False
            elif token == 92:
                escaped = True
            elif token == 34:
                quoted = False
        elif token == 34:
            quoted = True
        elif token in (91, 123):
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ValueError("JSON nesting exceeds the explicit depth budget")
        elif token in (93, 125):
            depth -= 1
            if depth < 0:
                raise ValueError("unbalanced JSON containers")


def strict_json(data):
    if type(data) is not bytes or not 1 <= len(data) <= MAX_ARTIFACT_BYTES:
        raise ValueError("bounded canonical bytes required")
    check_json_depth(data)

    def unique(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError("duplicate object key")
            result[key] = value
        return result

    def exact_integer(text):
        if len(text.lstrip("-")) > 4096:
            raise ValueError("JSON integer exceeds parser budget")
        return int(text)

    def forbidden(_text):
        raise ValueError("floating or nonfinite JSON value is not admitted")

    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique,
                           parse_int=exact_integer, parse_float=forbidden, parse_constant=forbidden)
    except RecursionError as error:
        raise ValueError("JSON nesting exceeds decoder budget") from error
    if canonical(value) != data:
        raise ValueError("noncanonical artifact bytes")
    return value


@dataclass(frozen=True)
class LoadedHead:
    payload: bytes
    weights: tuple = field(init=False)
    children: tuple = field(init=False)
    initial_state: int = field(init=False)
    artifact_identity: str = field(init=False)

    def __post_init__(self):
        document = strict_json(self.payload)
        try:
            task = document["task"]
            model = StoppingField(unpack(task["emission_correct"]),
                                  unpack(task["observation_cost"]), document["capacity"])
            if model.dumps() != self.payload:
                raise ValueError("artifact differs from its declared exact parameter field")
            weights = tuple(tuple(unpack(x) for x in row)
                            for row in document["linear_head"]["weights"])
            children = tuple(None if x is None else tuple(x) for x in document["children"])
        except (KeyError, TypeError, IndexError) as error:
            raise ValueError("incomplete field artifact") from error
        object.__setattr__(self, "weights", weights)
        object.__setattr__(self, "children", children)
        object.__setattr__(self, "initial_state", document["initial_state"])
        object.__setattr__(self, "artifact_identity", identity(self.payload))

    def forward(self, state):
        integer(state, 0, len(self.weights)-1)
        row = self.weights[state]
        action = max(range(3), key=lambda a: row[a])
        return dict(action=action, action_label=ACTIONS[action], q=row, value=row[action],
                    artifact_identity=self.artifact_identity)

    def observe(self, state, symbol):
        integer(state, 0, len(self.weights)-1)
        if type(symbol) is not str or symbol not in ("negative", "positive"):
            raise ValueError("declared observation symbol required")
        children = self.children[state]
        if children is None:
            raise ValueError("terminal state cannot consume another observation")
        return children[int(symbol == "positive")]
