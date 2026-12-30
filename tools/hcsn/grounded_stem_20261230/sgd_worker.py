"""Line-oriented worker. Its only inputs are a trusted module and utterances."""
import contextlib
import importlib.util
import json
from pathlib import Path
import sys


def main(path):
    path = Path(path).resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("sgd_candidate", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    with contextlib.redirect_stdout(sys.stderr):
        spec.loader.exec_module(module)
    for line in sys.stdin.buffer:
        pairs, text = json.loads(line)
        history = [(a, b) for a, b in pairs]
        with contextlib.redirect_stdout(sys.stderr):
            value = module.predict(history, text)
        blob = json.dumps(value, allow_nan=False, sort_keys=True).encode()
        sys.stdout.buffer.write(blob + b"\n")
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main(sys.argv[1])
