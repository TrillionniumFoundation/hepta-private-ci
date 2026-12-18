"""Observe two frozen solve returns without changing targets, parameters or call results."""
import json
import os
from pathlib import Path
import sys


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


class Capture:
    def __init__(self, solve, output):
        self.code, self.output = solve.__code__, Path(output)
        self.entered, self.completed = 0, 0
        self.records = []

    def trace(self, frame, event, value):
        if frame.f_code is not self.code:
            return
        if event == "call":
            self.entered += 1
            if self.entered > 2:
                raise RuntimeError("More than two ridge solves are forbidden")
            write(self.output / f"RIDGE_STAGE_{self.entered}_START.json",
                  {"solve": self.entered, "source": frame.f_code.co_filename})
        elif event == "return":
            if not isinstance(value, tuple) or len(value) != 2:
                write(self.output / f"RIDGE_STAGE_{self.entered}_FAILED.json",
                      {"solve": self.entered, "complete": False})
                return
            weights, record = value
            row = {"solve": self.entered, "node": 1 if self.entered == 1 else 0,
                   "coefficients": weights.tolist(), "record": record, "complete": True}
            write(self.output / f"RIDGE_STAGE_{self.entered}.json", row)
            self.completed += 1
            self.records.append(row)

    def __enter__(self):
        if sys.getprofile() is not None:
            raise RuntimeError("A pre-existing profile hook is not admitted")
        sys.setprofile(self.trace)
        return self

    def __exit__(self, exc_type, exc, traceback):
        sys.setprofile(None)
        return False
