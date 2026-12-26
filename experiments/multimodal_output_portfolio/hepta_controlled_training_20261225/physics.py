"""Load the frozen real QVI implementation; no alternative neuron dynamics."""
import hashlib
import importlib.util
from pathlib import Path
import sys

QVI_SHA256 = "40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca"
QVI_PATH = Path(__file__).resolve().parent.parent / "hepta_initial_state_20261225" / "qvi_batch.py"
if hashlib.sha256(QVI_PATH.read_bytes()).hexdigest() != QVI_SHA256:
    raise RuntimeError("controlled training requires the frozen QVI operator")
_spec = importlib.util.spec_from_file_location("hepta_controlled_frozen_qvi", QVI_PATH)
q = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = q
_spec.loader.exec_module(q)
