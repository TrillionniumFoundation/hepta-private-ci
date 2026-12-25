"""R5-only same-width seasonal retrieval; the original Metro state stays frozen."""
import numpy as np

from metro_state import FeatureStream

SCHEMA = "hepta.metro-r5.seasonal-state.v1"
ARMS = ("A", "B")


class SeasonalFeatureStream(FeatureStream):
    """S1/N0 in both arms; B replaces exactly two traffic feature coordinates.

    The callback is wrapped inside the parent's pre-update emission point. Raw
    history is still owned by the parent; snapshots explicitly retain the R5 arm.
    """

    def __init__(self, arm, keep, m0, s0):
        if arm not in ARMS:
            raise ValueError("R5 arm must be A or B")
        super().__init__(1, 0, keep, m0, s0)
        self.arm = arm

    def step(self, row, tick, emit=True, on_emit=None):
        def before_update(result):
            result["r5_arm"] = self.arm
            result["retrieval_clip_low"] = None
            result["retrieval_clip_high"] = None
            if self.arm == "B":
                if len(self.history) != 168:
                    raise AssertionError("R5 retrieval requires the full common warmup")
                width, traffic = len(self.keep), self.traffic_pos
                lags = np.array([self.history[0][traffic], self.history[5][traffic]], dtype=np.float64)
                normalized = (lags - result["anchor"]) / (4.0 * result["scale"])
                result["features"][[4 * width + traffic, 5 * width + traffic]] = np.clip(normalized, -1, 1)
                result["retrieval_clip_low"] = normalized < -1
                result["retrieval_clip_high"] = normalized > 1
            return None if on_emit is None else on_emit(result)

        return super().step(row, tick, emit=emit, on_emit=before_update)

    def snapshot(self):
        return {"schema": SCHEMA, "arm": self.arm, "base": super().snapshot()}

    @classmethod
    def restore(cls, snapshot):
        if not isinstance(snapshot, dict) or set(snapshot) != {"schema", "arm", "base"} or snapshot["schema"] != SCHEMA:
            raise ValueError("invalid R5 state envelope")
        base = FeatureStream.restore(snapshot["base"])
        if base.S != 1 or base.N != 0:
            raise ValueError("R5 restoration cannot change S1/N0")
        out = cls(snapshot["arm"], base.keep, base.m0, base.s0)
        out.__dict__.update(base.__dict__)
        return out


def new_state(arm, statistics):
    return SeasonalFeatureStream(arm, statistics["keep"], statistics["m0"], statistics["s0"])
