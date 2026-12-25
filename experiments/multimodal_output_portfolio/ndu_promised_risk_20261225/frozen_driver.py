"""Load the unchanged, explicitly bounded weighted implicit NDU reference."""

import hashlib
import importlib.util
from pathlib import Path
import sys

SOURCE_SHA256 = "12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd"
path = Path(__file__).resolve().parent / "upstream" / "weighted_implicit_feedback.py"
if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCE_SHA256:
    raise RuntimeError("the frozen weighted NDU dependency has changed")
spec = importlib.util.spec_from_file_location("hepta_promised_risk_driver_12ac94", path)
driver = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = driver
spec.loader.exec_module(driver)
