"""Direct theta0 interval encoder; original linear/activation arithmetic reused."""
from dataclasses import dataclass
import hashlib
import json

from enclosure.arithmetic import Interval, PRECISION, SCALE
from radial_binding import canonical
from radial_exact import Exact
from radial_network import (_linear, _tanh, _sigmoid, PARAMETER_NAMES, PARAMETER_SHAPES,
                            SOURCE_C_NUMERATOR, SOURCE_C_DENOMINATOR)
from initial_input import InitialPoint, failure

_ENCODING_TOKEN = object()


@dataclass(frozen=True, slots=True)
class InitialEncoding:
    _point: object
    _initial: tuple
    _alpha: tuple
    _binding: str
    _receipt_json: str
    _context_index: int
    _use: dict
    _token: object

    def __post_init__(self):
        if self._token is not _ENCODING_TOKEN:
            raise ValueError("use encode_initial for an admitted direct initial point")

    @property
    def point(self):
        return self._point

    @property
    def work(self):
        return self._point.work

    @property
    def binding(self):
        return self._binding

    def report(self):
        return json.loads(self._receipt_json)

    def claim_control(self):
        self._point.assert_active()
        if self._use["attempted"]:
            raise RuntimeError("initial encoding control already attempted")
        self._use["attempted"] = True
        self.work.hit("initial_control_enclosure_attempt")

    def finish_control(self):
        self._point.finish_control(self._context_index, self._binding)
        self._use["complete"] = True

    def consumption(self):
        return dict(self._use)

    def ports(self, work):
        if work is not self.work:
            raise ValueError("initial encoder/control Work identity mismatch")
        self._point.assert_active()
        return ([Interval(lo, hi, work) for lo, hi in self._initial],
                [Interval(lo, hi, work) for lo, hi in self._alpha])


def encode_initial(point, observation_words, receipt):
    """One real extension at theta0, never rounded Torch intermediate replay."""
    if type(point) is not InitialPoint:
        raise ValueError("admitted InitialPoint required; a RadialRay is not accepted")
    if type(receipt) is not dict or receipt:
        raise ValueError("empty caller-owned initial NN receipt required")
    work = point.work
    receipt.update({"schema": "ndu.initial-baseline.interval-encoder.v1", "complete": False,
                    "first_error": None, "cleanup_errors": [], "stage": "input",
                    "parameter_binding": point.binding, "nodes_completed": []})
    start_count = work.total
    try:
        work.hit("initial_encoder_entry")
        if (type(observation_words) not in (list, tuple) or len(observation_words) != 3
                or any(type(word) is not str or len(word) != 16 for word in observation_words)):
            raise ValueError("three public binary64 observation words required")
        words = tuple(observation_words)
        context_index = point.begin_context(words)
        receipt["context_index"] = context_index
        receipt["public_observation_words"] = list(words)
        exact = Exact(work)
        inputs = []
        for word in words:
            rational = exact.word(word)
            value = Interval.ratio(rational.numerator, rational.denominator, work)
            if value.lo != value.hi:
                raise ValueError("original observation exceeds exact P160 point precision")
            inputs.append(value)
        parameters = point.parameter_intervals()
        if len(parameters) != 80:
            raise ValueError("complete eighty-coordinate initial vector")
        receipt["stage"] = "trunk"
        pre_hidden = _linear(parameters, inputs, 0, 18, 6, work)
        hidden = []
        for index, value in enumerate(pre_hidden):
            activation = _tanh(value)
            hidden.append(activation)
            receipt["nodes_completed"].append(
                {"node": "trunk", "index": index, "preactivation": value.wire(),
                 "activation": activation.wire()})
        receipt["stage"] = "heads"
        z_pre = _linear(parameters, hidden, 24, 48, 4, work)
        alpha_pre = _linear(parameters, hidden, 52, 76, 4, work)
        half = Interval(SCALE // 2, SCALE // 2, work)
        length = Interval(3 * SCALE // 2, 3 * SCALE // 2, work)
        c = Interval.ratio(SOURCE_C_NUMERATOR, SOURCE_C_DENOMINATOR, work)
        if c.lo != c.hi:
            raise AssertionError("source binary64 constant must be exact in P160")
        initial, alpha = [], []
        for index in range(4):
            z_sigmoid = _sigmoid(z_pre[index])
            z = half * z_sigmoid
            initial.append(z)
            receipt["nodes_completed"].append(
                {"node": "z_head", "index": index, "preactivation": z_pre[index].wire(),
                 "sigmoid": z_sigmoid.wire(), "output": z.wire()})
            alpha_sigmoid = _sigmoid(alpha_pre[index])
            rate = (c + 2 * c * alpha_sigmoid) / length
            alpha.append(rate)
            receipt["nodes_completed"].append(
                {"node": "alpha_head", "index": index,
                 "preactivation": alpha_pre[index].wire(),
                 "sigmoid": alpha_sigmoid.wire(), "output": rate.wire()})
        identity = {"schema": "ndu.initial-baseline.encoder-binding.v1",
                    "parameter_binding": point.binding, "observation_words": list(words),
                    "parameter_names": list(PARAMETER_NAMES),
                    "parameter_shapes": [list(shape) for shape in PARAMETER_SHAPES],
                    "source_constant_c": [str(SOURCE_C_NUMERATOR), str(SOURCE_C_DENOMINATOR)],
                    "initial": [v.wire() for v in initial],
                    "alpha": [v.wire() for v in alpha]}
        text = canonical(identity)
        work.hit("initial_encoder_binding", len(text))
        binding = hashlib.sha256(text.encode("ascii")).hexdigest()
        receipt.update({"stage": "complete", "complete": True,
                        "encoding_binding": binding, "initial": identity["initial"],
                        "alpha": identity["alpha"], "precision": PRECISION,
                        "linear_multiplications": 66, "bias_additions": 14,
                        "tanh_nodes": 6, "sigmoid_nodes": 8,
                        "interval_work_calls": work.total - start_count,
                        "target_semantics": "real theta0; not rounded Torch intermediate identity",
                        "work": work.report()})
        point.finish_context(context_index, binding)
        return InitialEncoding(point, tuple((v.lo, v.hi) for v in initial),
                               tuple((v.lo, v.hi) for v in alpha), binding,
                               canonical(receipt), context_index,
                               {"attempted": False, "complete": False}, _ENCODING_TOKEN)
    except BaseException as error:
        failure(receipt, receipt["stage"], error, work)
        point.fail("initial_encoder/" + receipt["stage"], error)
        raise
