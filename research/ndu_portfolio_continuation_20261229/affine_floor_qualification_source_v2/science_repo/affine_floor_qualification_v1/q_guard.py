"""Observe the two real entries and refuse any old scientific entry."""
import sys
from pathlib import Path

class EntryGuard:
    def __init__(self, root):
        from affine_observation_floor_v1.core import joint_observation_floor
        from affine_observation_floor_v1.bridge import request_from_quantized_bridge
        from dyadic_endpoint_v1.quantizer import quantize_endpoints
        from joint_mass_trainable_critic_v1.core import directional_moments
        declared = (
            ("floor", joint_observation_floor, "affine_observation_floor_v1/core.py"),
            ("adapter", request_from_quantized_bridge, "affine_observation_floor_v1/bridge.py"),
            ("old_quantizer", quantize_endpoints, "dyadic_endpoint_v1/quantizer.py"),
            ("old_directional", directional_moments, "joint_mass_trainable_critic_v1/core.py"),
        )
        self.codes = {}
        self.counts = {name: 0 for name, _, _ in declared}
        for name, function, path in declared:
            if function.__code__.co_filename != str(Path(root) / "science_repo" / path):
                raise ValueError("entry code origin")
            self.codes[function.__code__] = name
        if len(self.codes) != 4:
            raise ValueError("entry code identity collision")
        self.installed = False

    def profile(self, frame, event, arg):
        if event == "call" and frame.f_code in self.codes:
            name = self.codes[frame.f_code]
            self.counts[name] += 1
            if name.startswith("old_"):
                raise RuntimeError("forbidden prior scientific entry: " + name)

    def install(self):
        if sys.getprofile() is not None:
            raise RuntimeError("preexisting profile observer")
        sys.setprofile(self.profile)
        self.installed = True

    def close(self):
        if self.installed:
            sys.setprofile(None)
            self.installed = False

    def record(self):
        return dict(self.counts)
