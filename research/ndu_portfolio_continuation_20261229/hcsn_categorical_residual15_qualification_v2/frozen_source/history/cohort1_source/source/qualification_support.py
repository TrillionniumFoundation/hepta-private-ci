"""Small qualification-only retention and independent scalar references."""
from decimal import Decimal, localcontext
import hashlib
import io
import json
import math
import os
from pathlib import Path
import traceback
import numpy as np

SECONDARY_ERRORS = []
SECONDARY_RECORDING_FAILED = False


def note_secondary(stage, error):
    global SECONDARY_RECORDING_FAILED
    try:
        if len(SECONDARY_ERRORS) >= 128:
            SECONDARY_RECORDING_FAILED = True
            return
        SECONDARY_ERRORS.append({"stage": stage, "type": type(error).__name__,
            "message": str(error)[:512],
            "traceback": "".join(traceback.format_exception(error))[-4096:]})
    except BaseException:
        SECONDARY_RECORDING_FAILED = True


def secondary_report():
    return {"errors": list(SECONDARY_ERRORS),
            "secondary_recording_failed": SECONDARY_RECORDING_FAILED}


def keep_first(primary, stage, error):
    if primary is None:
        return error, error.__traceback__
    note_secondary(stage, error)
    return primary


def raise_first(primary):
    raise primary[0].with_traceback(primary[1])


def require(value, name):
    if not bool(value):
        raise AssertionError(name)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def exclusive(path, data):
    require(len(data) <= 2097152, "QUALIFICATION_FILE_CAP")
    handle = path.open("xb")
    primary = None
    try:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    except BaseException as error:
        primary = keep_first(primary, "file_write:" + path.name, error)
    finally:
        try:
            handle.close()
        except BaseException as error:
            primary = keep_first(primary, "file_close:" + path.name, error)
    if primary is not None:
        raise_first(primary)
    require(path.read_bytes() == data, "QUALIFICATION_WRITE_READBACK")
    return identity(data)


def write_json(path, value):
    return exclusive(path, (json.dumps(value, sort_keys=True, indent=2,
                                      allow_nan=False) + "\n").encode())


class Ledger:
    def __init__(self, root, name, checkpoint):
        self.directory = root / name
        self.directory.mkdir(mode=0o700)
        (self.directory / "weights").mkdir(mode=0o700)
        self.events = []
        self.saved = []
        self.finalized = False
        self.checkpoint = checkpoint
        self.stream = (self.directory / "events.jsonl").open("xb")

    def record(self, event):
        self.checkpoint()
        data = (json.dumps(event, sort_keys=True, allow_nan=False) + "\n").encode()
        require(len(data) <= 16384 and len(self.events) < 2048,
                "QUALIFICATION_EVENT_CAP")
        self.stream.write(data)
        self.stream.flush()
        os.fsync(self.stream.fileno())
        # Detached objects cannot be changed by a later mutation of the work ledger.
        self.events.append(json.loads(data))

    def retain(self, step, weights):
        self.checkpoint()
        require(step == len(self.saved) and 0 <= step <= 128,
                "QUALIFICATION_WEIGHT_ORDER")
        buffer = io.BytesIO()
        np.save(buffer, weights, allow_pickle=False)
        name = "weights/step_{:03d}.npy".format(step)
        pin = exclusive(self.directory / name, buffer.getvalue())
        self.saved.append({"step": step, "path": name, **pin})

    def close(self, work, outcome):
        require(not self.finalized, "QUALIFICATION_LEDGER_ALREADY_FINALIZED")
        self.finalized = True
        primary, event_pin, result_pin = None, None, None
        try:
            self.stream.close()
        except BaseException as error:
            primary = keep_first(primary, "ledger_close:" + self.directory.name, error)
        try:
            event_pin = identity((self.directory / "events.jsonl").read_bytes())
        except BaseException as error:
            primary = keep_first(primary, "ledger_event_read:" + self.directory.name, error)
        try:
            result_pin = write_json(self.directory / "RESULT.json", {
                "outcome": outcome, "work": dict(work), "weights": self.saved,
                "events": len(self.events), "event_file": event_pin,
                "preceding_cleanup_complete": primary is None})
        except BaseException as error:
            primary = keep_first(primary, "ledger_result_write:" + self.directory.name, error)
        if primary is not None:
            raise_first(primary)
        return result_pin


def scalar_reference(effective_regularization):
    """Independent 80-digit numeric bisection, not an outward interval proof.

    Solve lambda * a * (1 + exp(2*a)) = 1 for a > 0.
    The caller uses the declared float tolerance and retains the bracket.
    """
    with localcontext() as context:
        context.prec = 80
        regularization = Decimal(str(effective_regularization))
        lower, upper = Decimal(0), Decimal(10)
        for _ in range(128):
            middle = (lower + upper) / 2
            value = regularization * middle * (1 + (2 * middle).exp()) - 1
            if value <= 0:
                lower = middle
            else:
                upper = middle
        return {"lower_decimal": str(lower), "upper_decimal": str(upper),
                "midpoint_float": float((lower + upper) / 2),
                "decimal_precision": 80, "bisections": 128,
                "strict_real_error_bound": None}


def scalar_objective_and_gradient(a, regularization, columns):
    """Binary paired examples with row weights +/- a / columns."""
    cross_entropy = math.log1p(math.exp(-2 * a))
    penalty = regularization * a * a / columns
    component = -1 / (1 + math.exp(2 * a)) + regularization * a / columns
    return cross_entropy + penalty, 2 * columns * component * component


def successful_observations(result, ledger):
    saved = [event for event in ledger.events if event["event"] == "update_saved"]
    require(len(saved) == result["accepted_updates"], "SAVED_ACCEPTED_COUNT")
    require(len(ledger.saved) == result["accepted_updates"] + 1, "RETAINED_STEPS")
    previous = result["baseline_objective"]
    for event in saved:
        require(event["objective"] <= previous, "OBSERVED_TRAINING_DESCENT")
        previous = event["objective"]
    require(result["objective"] <= result["baseline_objective"],
            "RETURNED_TRAINING_DESCENT")
    require(result["strict_real_optimality_gap"] is None
            and result["calibration_error_bound"] is None, "UNPROVED_FIELDS_NULL")
    require(result["feature_producer_gradient_calls"] == 0, "FROZEN_PRODUCER")


def serial_result(result):
    return {key: value for key, value in result.items() if key != "weights"}
