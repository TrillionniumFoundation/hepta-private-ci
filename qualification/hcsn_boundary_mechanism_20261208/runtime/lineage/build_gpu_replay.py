"""Build an offline CUDA cold replay job for an already-frozen, pinned model."""
import argparse
import base64
import hashlib
from pathlib import Path
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gpu_pen"))
sys.path.insert(0, str(HERE.parent))
from build import build

MODEL_PIN = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
FIXTURE_PIN = "0652ec8e0bcfbc9c487a410cae1d0b6f9851253a42be8f5adf24a27d27576230"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    model = (HERE / "phase.bin").read_bytes()
    assert hashlib.sha256(model).hexdigest() == MODEL_PIN
    with tempfile.TemporaryDirectory() as directory:
        original = Path(directory) / "payload.py"
        build(args.archive, original)
        header, _ = original.read_text().rsplit("if __name__=='__main__':", 1)
    encoded = base64.b64encode(zlib.compress(model, 9)).decode()
    program = (HERE / "gpu_replay_program.py").read_text()
    args.output.write_text(header + "\nMODEL = " + repr(encoded) + "\nMODEL_PIN = " + repr(MODEL_PIN)
                           + "\nFIXTURE_PIN = " + repr(FIXTURE_PIN) + "\n" + program)


if __name__ == "__main__":
    main()
