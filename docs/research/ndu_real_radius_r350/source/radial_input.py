"""One immutable full-80 radial target, with one shared interval Work."""
import copy
from dataclasses import dataclass
import hashlib
import json

from radial_binding import parse_saved

from enclosure.arithmetic import Interval, PRECISION, Work
from radial_exact import Exact, rational_wire

PARAMETER_COUNT = 80
MAX_CONTEXTS = 64
MAX_SELECTED_BYTES = 262144
_BUILD_TOKEN = object()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def record_failure(receipt, stage, error, work, *, attach=True):
    if receipt.get("first_error") is None:
        receipt["first_error"] = {"stage": stage, "type": type(error).__name__,
                                  "message": str(error)}
    receipt["complete"] = False
    try:
        receipt["work"] = work.report()
    except Exception as cleanup:
        receipt.setdefault("cleanup_errors", []).append(
            {"stage": "work_report", "type": type(cleanup).__name__,
             "message": str(cleanup)})
    if attach:
        try:
            error.radial_diagnostics = copy.deepcopy(receipt)
        except Exception as cleanup:
            receipt.setdefault("cleanup_errors", []).append(
                {"stage": "attach_diagnostics", "type": type(cleanup).__name__,
                 "message": str(cleanup)})


@dataclass(frozen=True, slots=True)
class RadialRay:
    _work: object
    _bounds: tuple
    _binding: str
    _source_json: str
    _source_pin: tuple
    _proposal_identity: tuple
    _candidate_parameter_pin: tuple
    _comparison_binding: str
    _audit: dict
    _token: object

    def __post_init__(self):
        if self._token is not _BUILD_TOKEN:
            raise ValueError("use build_radial to admit the complete parameter vector")

    @property
    def work(self):
        return self._work

    @property
    def binding(self):
        return self._binding

    def report(self):
        return copy.deepcopy(self._audit)

    def source_pin(self):
        return {"bytes": self._source_pin[0], "sha256": self._source_pin[1]}

    def proposal_identity(self):
        return self._proposal_identity

    def candidate_parameter_pin(self):
        return {"bytes": self._candidate_parameter_pin[0],
                "sha256": self._candidate_parameter_pin[1]}

    @property
    def comparison_binding(self):
        return self._comparison_binding

    def parameter_bounds(self):
        return self._bounds

    def assert_active(self):
        if self._audit["first_error"] is not None:
            raise RuntimeError("radial ray is failed; no continuation or replay")

    def begin_context(self, observation_words):
        if self._audit["first_error"] is not None:
            raise RuntimeError("radial ray is failed; no continuation or replay")
        if len(self._audit["contexts"]) >= self._audit["max_contexts"]:
            raise RuntimeError("frozen radial context-attempt budget")
        row = {"index": len(self._audit["contexts"]), "complete": False,
               "observation_words": list(observation_words)}
        self._audit["contexts"].append(row)
        self._work.hit("radial_encoder_attempt", len(self._bounds))
        return row["index"]

    def finish_context(self, index, encoding_binding):
        row = self._audit["contexts"][index]
        if row["complete"]:
            raise RuntimeError("radial context already completed")
        row["encoding_binding"] = encoding_binding
        row["complete"] = True

    def fail(self, stage, error):
        record_failure(self._audit, stage, error, self._work, attach=False)

    def parameter_intervals(self):
        if self._audit["first_error"] is not None:
            raise RuntimeError("radial ray is failed")
        self._work.hit("radial_parameter_vector_use", len(self._bounds))
        return tuple(Interval(lo, hi, self._work) for lo, hi in self._bounds)


def _snapshot_record(record):
    if type(record) is not dict or record.get("schema") != "ndu.equal-radius.proposal.v1":
        raise ValueError("original equal-radius proposal schema required")
    definition = record.get("definition")
    if (type(definition) is not dict or type(definition.get("id")) is not str
            or not 1 <= len(definition["id"]) <= 128
            or type(definition.get("seed")) is not int
            or type(definition.get("arm")) is not str
            or not 1 <= len(definition["arm"]) <= 64
            or type(definition.get("radius_power")) is not int):
        raise ValueError("original proposal identity required")
    identity = {key: definition[key] for key in ("id", "seed", "arm", "radius_power")}
    initial, after = record.get("initial_parameter_words"), record.get("parameter_words")
    delta = record.get("actual_delta_exact")
    if any(type(row) is not list or len(row) != PARAMETER_COUNT
           for row in (initial, after, delta)):
        raise ValueError("complete eighty-coordinate proposal fields required")
    if any(type(word) is not str or len(word) != 16 for word in initial + after):
        raise ValueError("bounded binary64 words required")
    copied_delta = []
    text_bytes = sum(len(word) for word in initial + after)
    for row in delta:
        if type(row) is not dict or set(row) != {"numerator", "denominator"}:
            raise ValueError("exact delta schema")
        if any(type(row[k]) is not str or len(row[k]) > 1235 for k in row):
            raise ValueError("bounded exact delta integers")
        text_bytes += sum(len(row[k]) for k in row)
        copied_delta.append(dict(row))
    radius = record.get("common_nominal_radius_word")
    if type(radius) is not str or len(radius) != 16:
        raise ValueError("original nominal radius word required")
    if text_bytes > MAX_SELECTED_BYTES:
        raise ValueError("radial selected-input text limit")
    return {"definition": identity,
            "initial_parameter_words": list(initial), "parameter_words": list(after),
            "actual_delta_exact": copied_delta, "common_nominal_radius_word": radius}


def build_radial(proposal_bytes, work, receipt, *, max_contexts):
    """No NN/solver call. receipt must be caller-owned and initially empty."""
    if type(receipt) is not dict or receipt:
        raise ValueError("empty caller-owned construction receipt required")
    receipt.update({"schema": "ndu.real-radius.construction.v1", "complete": False,
                    "first_error": None, "cleanup_errors": [], "stage": "admission",
                    "coordinates_completed": [], "parameter_bounds_completed": [],
                    "contexts": []})
    exact = Exact(work)
    try:
        if type(work) is not Work:
            raise ValueError("original enclosure Work required")
        work.hit("radial_construction_attempt", PARAMETER_COUNT)
        if type(max_contexts) is not int or not 1 <= max_contexts <= MAX_CONTEXTS:
            raise ValueError("explicit bounded context-attempt budget required")
        receipt["max_contexts"] = max_contexts
        record, source_pin = parse_saved(proposal_bytes, work, receipt, "original_proposal",
                                         MAX_SELECTED_BYTES)
        source = _snapshot_record(record)
        source_json = canonical(source)
        if len(source_json.encode("ascii")) > MAX_SELECTED_BYTES:
            raise ValueError("radial canonical selected-input byte limit")
        work.hit("radial_input_binding", len(source_json))
        source_hash = hashlib.sha256(source_json.encode("ascii")).hexdigest()
        receipt["selected_input_sha256"] = source_hash
        radius = exact.word(source["common_nominal_radius_word"])
        if radius <= 0:
            raise ValueError("positive original nominal radius required")
        receipt["radius_exact"] = rational_wire(radius)
        before, directions = [], []
        norm_squared = exact.fraction(0)
        receipt["stage"] = "exact_delta"
        for index in range(PARAMETER_COUNT):
            old = exact.word(source["initial_parameter_words"][index])
            new = exact.word(source["parameter_words"][index])
            supplied = exact.recorded_fraction(source["actual_delta_exact"][index])
            direction = exact.sub(new, old)
            if not exact.equal(direction, supplied):
                raise ValueError("recorded actual_delta_exact differs from saved endpoints")
            before.append(old)
            directions.append(direction)
            norm_squared = exact.add(norm_squared, exact.mul(direction, direction))
            receipt["coordinates_completed"].append(
                {"index": index, "delta": rational_wire(direction),
                 "norm_squared_prefix": rational_wire(norm_squared)})
        if norm_squared <= 0:
            raise ValueError("positive radius cannot normalize a zero actual direction")
        receipt["direction_norm_squared_exact"] = rational_wire(norm_squared)
        work.hit("radial_saved_parameter_bytes_binding", 640)
        raw_parameters = b"".join(bytes.fromhex(word)[::-1]
                                  for word in source["parameter_words"])
        parameter_pin = {"bytes": len(raw_parameters),
                         "sha256": hashlib.sha256(raw_parameters).hexdigest()}
        if (type(record.get("parameter_file")) is not dict
                or record["parameter_file"].get("bytes") != parameter_pin["bytes"]
                or record["parameter_file"].get("sha256") != parameter_pin["sha256"]):
            raise ValueError("original complete parameter file pin does not match its eighty words")
        receipt["saved_candidate_parameter_file"] = parameter_pin
        comparison = {"initial_parameter_words": source["initial_parameter_words"],
                      "nominal_radius_word": source["common_nominal_radius_word"],
                      "seed": source["definition"]["seed"],
                      "radius_power": source["definition"]["radius_power"]}
        comparison_text = canonical(comparison)
        work.hit("radial_comparison_binding", len(comparison_text))
        comparison_binding = hashlib.sha256(comparison_text.encode("ascii")).hexdigest()
        receipt["comparison_binding"] = comparison_binding
        receipt["stage"] = "radial_scale"
        scale_squared = exact.div(exact.mul(radius, radius), norm_squared)
        lower_scale, upper_scale = exact.sqrt_grid(scale_squared)
        receipt["scale_squared_exact"] = rational_wire(scale_squared)
        receipt["scale_bounds"] = [rational_wire(lower_scale), rational_wire(upper_scale)]
        bounds = []
        receipt["stage"] = "parameter_box"
        for index, (old, direction) in enumerate(zip(before, directions)):
            low_product = exact.mul(direction, lower_scale)
            high_product = exact.mul(direction, upper_scale)
            lower = exact.add(old, min(low_product, high_product))
            upper = exact.add(old, max(low_product, high_product))
            pair = exact.outward(lower, upper)
            bounds.append(pair)
            receipt["parameter_bounds_completed"].append(
                {"index": index, "lower_integer": str(pair[0]),
                 "upper_integer": str(pair[1]), "denominator_power_of_two": PRECISION})
        identity = {"schema": "ndu.real-radius.parameter-box.v1",
                    "source": source, "precision": PRECISION,
                    "bounds": receipt["parameter_bounds_completed"],
                    "max_contexts": max_contexts}
        binding_text = canonical(identity)
        work.hit("radial_parameter_binding", len(binding_text))
        binding = hashlib.sha256(binding_text.encode("ascii")).hexdigest()
        receipt.update({"stage": "complete", "complete": True, "parameter_binding": binding,
                        "target": "theta0 + nominal_radius * exact_saved_delta / exact_norm",
                        "same_real_radius_identity": "sum((theta-theta0)^2) = radius_exact^2",
                        "box_points_not_all_same_radius": True,
                        "exact_preparation_checkpoint_attempts": exact.operations,
                        "work": work.report()})
        identity = source["definition"]
        return RadialRay(work, tuple(bounds), binding, source_json,
                         (source_pin["bytes"], source_pin["sha256"]),
                         tuple(identity[key] for key in ("id", "seed", "arm", "radius_power")),
                         (parameter_pin["bytes"], parameter_pin["sha256"]), comparison_binding,
                         copy.deepcopy(receipt), _BUILD_TOKEN)
    except Exception as error:
        receipt["exact_preparation_checkpoint_attempts"] = exact.operations
        record_failure(receipt, receipt["stage"], error, work)
        raise
