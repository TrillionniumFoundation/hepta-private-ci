"""Load only the unchanged published weighted driver after byte admission."""
import hashlib
import importlib.util
from pathlib import Path
import sys

UPSTREAM_COMMIT = '4a0aba521262405c5d91f99ee01d14c84868e449'
UPSTREAM_SHA256 = '12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd'
PATH = Path(__file__).resolve().parent/'upstream/weighted_implicit_feedback.py'
NAME = '_hepta_weighted_implicit_12ac94cab932'


def driver():
    if hashlib.sha256(PATH.read_bytes()).hexdigest() != UPSTREAM_SHA256:
        raise ValueError('The unchanged published weighted driver bytes differ')
    if NAME not in sys.modules:
        spec = importlib.util.spec_from_file_location(NAME, PATH)
        module = importlib.util.module_from_spec(spec)
        sys.modules[NAME] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            del sys.modules[NAME]
            raise
    module = sys.modules[NAME]
    if Path(module.__file__).resolve() != PATH:
        raise ValueError('The frozen driver namespace is not its admitted file')
    return module
