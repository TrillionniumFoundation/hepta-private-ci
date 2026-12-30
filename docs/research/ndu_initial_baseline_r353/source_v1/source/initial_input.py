"""Direct theta0 admission; never manufacture a radial ray or a zero radius."""
import copy
from dataclasses import dataclass
import hashlib
import json

from enclosure.arithmetic import Interval, PRECISION, Work
from radial_binding import canonical, parse_saved, require_pin
from radial_exact import Exact
from radial_input import _snapshot_record, MAX_SELECTED_BYTES
from protocol import ARMS, RADIUS_POWERS, SEEDS

_INITIAL_TOKEN = object()


def failure(receipt, stage, error, work):
    """Register the primary object before optional diagnostics can fail."""
    if receipt.get("first_error") is None:
        receipt["first_error"] = {"stage": stage, "type": type(error).__name__,
                                  "message": None}
        try:
            receipt["first_error"]["message"] = str(error)
        except BaseException:
            receipt["first_error"]["message"] = "exception rendering failed"
    receipt["complete"] = False
    for label, operation in (("work_report", lambda: work.report()),
                             ("attach_diagnostics", lambda: copy.deepcopy(receipt))):
        try:
            result = operation()
            if label == "work_report":
                receipt["work"] = result
            else:
                error.initial_diagnostics = result
        except BaseException as cleanup:
            try:
                receipt.setdefault("cleanup_errors", []).append(
                    {"stage": label, "type": type(cleanup).__name__})
            except BaseException:
                pass  # The original exception remains the one re-raised by the caller.


@dataclass(frozen=True, slots=True)
class InitialPoint:
    _work: object
    _bounds: tuple
    _words: tuple
    _binding: str
    _seed: int
    _context_words: tuple
    _audit: dict
    _token: object

    def __post_init__(self):
        if self._token is not _INITIAL_TOKEN:
            raise ValueError("use admit_initial for the complete direct theta0")

    @property
    def work(self):
        return self._work

    @property
    def binding(self):
        return self._binding

    @property
    def seed(self):
        return self._seed

    def initial_words(self):
        return self._words

    def report(self):
        return copy.deepcopy(self._audit)

    def anchor_identity(self):
        return ("s" + str(self._seed) + "-joint-r3", self._seed, "joint", 3)

    def assert_active(self):
        if self._audit["first_error"] is not None:
            raise RuntimeError("initial point failed; no replay or continuation")

    def begin_context(self, words):
        self.assert_active()
        rows = self._audit["contexts"]
        position = len(rows)
        if (position >= 4 or tuple(words) != self._context_words[position]
                or (position and rows[-1]["control_complete"] is not True)):
            raise ValueError("fixed four contexts, preceding full evaluation required")
        rows.append({"index": position, "observation_words": list(words),
                     "complete": False, "control_complete": False})
        self._work.hit("initial_encoder_attempt", 80)
        return position

    def finish_context(self, index, binding):
        self.assert_active()
        row = self._audit["contexts"][index]
        if index != len(self._audit["contexts"]) - 1 or row["complete"]:
            raise RuntimeError("initial encoder context already completed")
        row.update({"complete": True, "encoding_binding": binding})

    def finish_control(self, index, binding):
        self.assert_active()
        row = self._audit["contexts"][index]
        if (row["complete"] is not True or row["control_complete"]
                or row["encoding_binding"] != binding):
            raise RuntimeError("initial control consumption identity")
        row["control_complete"] = True

    def fail(self, stage, error):
        failure(self._audit, stage, error, self._work)

    def parameter_intervals(self):
        self.assert_active()
        self._work.hit("initial_parameter_vector_use", 80)
        return tuple(Interval(lo, hi, self._work) for lo, hi in self._bounds)


def admit_initial(records, seed, context_words, work, receipt):
    """Eight original proposal+endpoint byte pairs, fixed arm/radius order."""
    if type(receipt) is not dict or receipt:
        raise ValueError("empty initial admission receipt required")
    receipt.update({"schema": "ndu.initial-baseline.admission.v1", "complete": False,
                    "first_error": None, "cleanup_errors": [], "stage": "admission",
                    "seed": seed, "proposals_completed": [], "coordinates_completed": [],
                    "contexts": [], "radial_constructions": 0, "radius_normalizations": 0})
    exact = Exact(work)
    try:
        if type(work) is not Work or type(seed) is not int or seed not in SEEDS:
            raise ValueError("original Work and fixed seed required")
        work.hit("initial_admission_attempt", 8, 80)
        if type(records) is not list or len(records) != 8:
            raise ValueError("all eight original proposals for this seed required")
        if (type(context_words) is not list or len(context_words) != 4
                or any(type(row) not in (list, tuple) or len(row) != 3
                       for row in context_words)):
            raise ValueError("four fixed public three-word contexts required")
        for row in context_words:
            for word in row:
                exact.word(word)
        initial = None
        for position, ((arm, power), original) in enumerate(zip(
                ((a, p) for a in ARMS for p in RADIUS_POWERS), records)):
            if type(original) is not tuple or len(original) != 2:
                raise ValueError("original proposal and parameter bytes pair")
            raw, parameters = original
            record, source_pin = parse_saved(raw, work, receipt, "proposal_" + str(position),
                                             MAX_SELECTED_BYTES)
            source = _snapshot_record(record)
            definition = source["definition"]
            expected = {"id": "s" + str(seed) + "-" + arm + "-r" + str(power),
                        "seed": seed, "arm": arm, "radius_power": power}
            if definition != expected:
                raise ValueError("fixed seed/arm/radius proposal order")
            work.hit("initial_endpoint_bytes_binding", 640)
            if type(parameters) is not bytes or len(parameters) != 640:
                raise ValueError("complete original 80-word endpoint bytes")
            recovered = b"".join(bytes.fromhex(w)[::-1] for w in source["parameter_words"])
            if recovered != parameters:
                raise ValueError("original endpoint words/file differ")
            parameter_pin = {"bytes": len(parameters),
                             "sha256": hashlib.sha256(parameters).hexdigest()}
            require_pin(record.get("parameter_file"), parameter_pin)
            candidate_initial = tuple(source["initial_parameter_words"])
            work.hit("initial_word_vector_equality", 80)
            if initial is None:
                initial = candidate_initial
            elif initial != candidate_initial:
                raise ValueError("same-seed initial 80 words disagree across proposals")
            receipt["proposals_completed"].append(
                {"definition": expected, "proposal": source_pin,
                 "endpoint": parameter_pin, "initial_words_equal": True})
        receipt["stage"] = "exact_point"
        bounds = []
        for index, word in enumerate(initial):
            rational = exact.word(word)
            low, high = exact.outward(rational, rational)
            bounds.append((low, high))
            receipt["coordinates_completed"].append(
                {"index": index, "word": word, "lower_integer": str(low),
                 "upper_integer": str(high), "denominator_power_of_two": PRECISION})
        identity = {"schema": "ndu.initial-baseline.parameter-binding.v1", "seed": seed,
                    "initial_parameter_words": list(initial),
                    "parameters": receipt["coordinates_completed"],
                    "original_proposals": receipt["proposals_completed"],
                    "context_words": [list(row) for row in context_words],
                    "target": "exact real interpretation of saved theta0 binary64 words",
                    "precision": PRECISION}
        text = canonical(identity)
        work.hit("initial_parameter_binding", len(text))
        binding = hashlib.sha256(text.encode("ascii")).hexdigest()
        receipt.update({"complete": True, "stage": "complete", "parameter_binding": binding,
                        "initial_parameter_words": list(initial), "max_contexts": 4,
                        "exact_preparation_checkpoint_attempts": exact.operations,
                        "work": work.report()})
        return InitialPoint(work, tuple(bounds), initial, binding, seed,
                            tuple(tuple(row) for row in context_words),
                            copy.deepcopy(receipt), _INITIAL_TOKEN)
    except BaseException as error:
        receipt["exact_preparation_checkpoint_attempts"] = exact.operations
        failure(receipt, receipt["stage"], error, work)
        raise
