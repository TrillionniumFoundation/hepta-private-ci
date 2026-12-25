"""Run unchanged audit bodies with explicit public artifact paths, no model calls."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generations", type=Path, required=True)
    parser.add_argument("--upstream", type=Path, required=True,
                        help="Pinned public checkout containing wsp/tasks.py and results/v2")
    parser.add_argument("--out", type=Path, required=True,
                        help="New output directory; existing directories are rejected")
    args = parser.parse_args()
    package = Path(__file__).resolve().parent
    artifact = json.loads((package / "evidence/FULL_GENERATIONS_ARTIFACT.json").read_text())
    raw = args.generations.read_bytes()
    assert len(raw) == artifact["bytes"] and hashlib.sha256(raw).hexdigest() == artifact["sha256"]
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="icl-public-audit-") as directory:
        cloud = Path(directory)
        (cloud / "GENERATIONS.json").symlink_to(args.generations.resolve())
        (cloud / "RESULT.json").symlink_to(package / "evidence/RESULT.json")
        review = load_module("review", package / "independent/review.py")
        review.REPLAY = package / "execution_v2"
        review.CLOUD = cloud
        review.UP = args.upstream.resolve()
        review.OUT = args.out.resolve()
        review.main()
        paired = load_module("paired_review", package / "independent/paired_review.py")
        paired.main()


if __name__ == "__main__":
    main()
