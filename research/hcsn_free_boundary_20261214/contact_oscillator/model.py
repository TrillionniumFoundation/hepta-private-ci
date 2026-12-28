"""Explicit d=0 variant: change both restoring target and contact section.

The state x is the logarithmic distance log(V/Vb). The parent fixed-centre
cache and continuous field are inherited unchanged; the boundary is constant.
"""

import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "oscillator"
SPEC = importlib.util.spec_from_file_location("contact_parent_model", PARENT / "model.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ContactOscillator(MODULE.AutonomousOscillator):
    def __init__(self):
        super().__init__()
        protocol = json.loads((HERE / "protocol.json").read_text())
        for name, expected in protocol["source_sha256"].items():
            if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != expected:
                raise ValueError("contact oscillator source identity: " + name)
        if protocol["section"] != 0 or protocol["epsilon"] != self.epsilon:
            raise ValueError("frozen zero-contact variant required")
        if protocol["outer_interval"] != [self.low, self.high]:
            raise ValueError("parent outer interval changed")
        if protocol["guard"] != {"margin": self.margin, "strength": self.strength}:
            raise ValueError("parent guard changed")
        self.protocol = protocol
        self.section = 0.0
