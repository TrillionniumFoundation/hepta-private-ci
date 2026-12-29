"""Full 3->6 tanh->two 4-sigmoid interval encoder; no Torch dependency."""
from dataclasses import dataclass
import hashlib
import json

from enclosure.arithmetic import Interval, PRECISION, SCALE
from enclosure.transcendental import tanh_nonpositive
from radial_exact import Exact
from radial_input import RadialRay, canonical, record_failure

_ENCODING_TOKEN = object()
PARAMETER_NAMES = ("trunk.weight", "trunk.bias", "z_head.weight", "z_head.bias",
                   "alpha_head.weight", "alpha_head.bias")
PARAMETER_SHAPES = ((6, 3), (6,), (4, 6), (4,), (4, 6), (4,))
SOURCE_C_NUMERATOR = 3602879701896397
SOURCE_C_DENOMINATOR = 1 << 54


@dataclass(frozen=True, slots=True)
class EncodedIntervals:
    _work: object
    _ray: object
    _initial: tuple
    _alpha: tuple
    _binding: str
    _receipt_json: str
    _use: dict
    _token: object

    def __post_init__(self):
        if self._token is not _ENCODING_TOKEN:
            raise ValueError("use encode_radial for the actual interval NN")

    @property
    def work(self):
        return self._work

    @property
    def ray(self):
        return self._ray

    @property
    def binding(self):
        return self._binding

    def report(self):
        return json.loads(self._receipt_json)

    def claim_control(self):
        self._ray.assert_active()
        if self._use["attempted"]:
            raise RuntimeError("encoded state control enclosure already attempted")
        self._use["attempted"] = True
        self._work.hit("radial_control_enclosure_attempt")

    def finish_control(self):
        self._use["complete"] = True

    def consumption(self):
        return dict(self._use)

    def ports(self, work):
        if work is not self._work or self._ray.work is not work:
            raise ValueError("encoder/control Work identity mismatch")
        self._ray.assert_active()
        initial = [Interval(lo, hi, work) for lo, hi in self._initial]
        alpha = [Interval(lo, hi, work) for lo, hi in self._alpha]
        return initial, alpha


def _point_tanh(word, work):
    work.hit("radial_tanh_endpoint", word)
    if abs(word) > 64 * SCALE:
        raise ValueError("original exponential domain: |tanh argument| <= 64")
    if word <= 0:
        return tanh_nonpositive(Interval(word, word, work))
    return -tanh_nonpositive(Interval(-word, -word, work))


def _tanh(value):
    left = _point_tanh(value.lo, value.work)
    right = left if value.lo == value.hi else _point_tanh(value.hi, value.work)
    return Interval(left.lo, right.hi, value.work).intersect(low=-SCALE, high=SCALE)


def _sigmoid(value):
    value.work.hit("radial_sigmoid", value.lo, value.hi)
    if max(abs(value.lo), abs(value.hi)) > 128 * SCALE:
        raise ValueError("original exponential domain: |sigmoid argument| <= 128")
    return ((1 + _tanh(value / 2)) / 2).intersect(low=0, high=SCALE)


def _linear(parameters, inputs, weight_offset, bias_offset, outputs, work):
    rows = []
    for row in range(outputs):
        value = Interval(0, 0, work)
        for column, observed in enumerate(inputs):
            value = value + parameters[weight_offset + row * len(inputs) + column] * observed
        rows.append(value + parameters[bias_offset + row])
    return rows


def encode_radial(ray, observation_words, receipt):
    """One complete interval NN at the already admitted same 80-vector."""
    if type(ray) is not RadialRay:
        raise ValueError("admitted RadialRay required")
    if type(receipt) is not dict or receipt:
        raise ValueError("empty caller-owned NN receipt required")
    work = ray.work
    receipt.update({"schema": "ndu.real-radius.interval-encoder.v1", "complete": False,
                    "first_error": None, "cleanup_errors": [], "stage": "input",
                    "parameter_binding": ray.binding, "nodes_completed": []})
    start_count = work.total
    try:
        work.hit("radial_encoder_entry")
        if (type(observation_words) not in (list, tuple) or len(observation_words) != 3
                or any(type(word) is not str or len(word) != 16 for word in observation_words)):
            raise ValueError("three public binary64 observation words required")
        words = tuple(observation_words)
        context_index = ray.begin_context(words)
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
        parameters = ray.parameter_intervals()
        if len(parameters) != 80:
            raise ValueError("complete eighty-coordinate parameter box")
        receipt["stage"] = "trunk"
        pre_hidden = _linear(parameters, inputs, 0, 18, 6, work)
        hidden = []
        for index, value in enumerate(pre_hidden):
            result = _tanh(value)
            hidden.append(result)
            receipt["nodes_completed"].append(
                {"node": "trunk", "index": index, "preactivation": value.wire(),
                 "activation": result.wire()})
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
        identity = {"schema": "ndu.real-radius.encoder-binding.v1",
                    "parameter_binding": ray.binding, "observation_words": list(words),
                    "parameter_names": list(PARAMETER_NAMES),
                    "parameter_shapes": [list(shape) for shape in PARAMETER_SHAPES],
                    "source_constant_c": [str(SOURCE_C_NUMERATOR), str(SOURCE_C_DENOMINATOR)],
                    "initial": [v.wire() for v in initial],
                    "alpha": [v.wire() for v in alpha]}
        text = canonical(identity)
        work.hit("radial_encoder_binding", len(text))
        binding = hashlib.sha256(text.encode("ascii")).hexdigest()
        receipt.update({"stage": "complete", "complete": True,
                        "encoding_binding": binding, "initial": identity["initial"],
                        "alpha": identity["alpha"], "precision": PRECISION,
                        "linear_multiplications": 66, "bias_additions": 14,
                        "tanh_nodes": 6, "sigmoid_nodes": 8,
                        "interval_work_calls": work.total - start_count,
                        "target_semantics": "real extension; not rounded Torch intermediate identity",
                        "work": work.report()})
        ray.finish_context(context_index, binding)
        return EncodedIntervals(work, ray, tuple((v.lo, v.hi) for v in initial),
                                tuple((v.lo, v.hi) for v in alpha), binding,
                                canonical(receipt), {"attempted": False, "complete": False},
                                _ENCODING_TOKEN)
    except Exception as error:
        record_failure(receipt, receipt["stage"], error, work)
        ray.fail("interval_encoder/" + receipt["stage"], error)
        raise
