"""Recompute deterministic outputs. Do not run Python with assertions disabled."""
from pathlib import Path
from json import dumps, loads

import exhaustive
import experiment
import lease


def verify():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    for filename, fn in (("checks", exhaustive.study), ("lease", lease.study),
                         ("trial", experiment.run_all)):
        expected = loads(Path(__file__).with_name(filename + ".json").read_text())
        actual = loads(dumps(fn()))
        if expected != actual:
            raise RuntimeError((filename, expected, actual))
        print(filename, "passed", flush=True)


if __name__ == "__main__":
    verify()
