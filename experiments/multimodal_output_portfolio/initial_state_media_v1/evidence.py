"""Small failure-preserving recorder for one frozen media qualification."""
import hashlib
import json
import os
from pathlib import Path
import time


def raw_pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def tensor_bytes(tensor):
    return tensor.detach().cpu().contiguous().numpy().tobytes(order="C")


class Evidence:
    def __init__(self):
        self.started = time.monotonic_ns()
        self.result = {"schema": "hepta.initial-state-media.qualification.v1",
                       "scope": "synthetic mechanism and continuous proposal only",
                       "complete": False, "first_error": None, "checks": [],
                       "cases": [], "artifacts": {}, "details": {},
                       "counts": {"portfolio_initializations": 0, "media_initializations": 0,
                                  "media_seed_initializations": 0, "bridge_initializations": 0,
                                  "backward_attempts": 0, "backward_completions": 0,
                                  "codec_emit_attempts": 0, "codec_emit_completions": 0,
                                  "codec_decode_attempts": 0, "codec_decode_completions": 0},
                       "optimizer_steps": 0, "natural_quality_claim": False,
                       "native_episode_admission": False}

    def check(self, name, condition):
        if len(self.result["checks"]) >= 256:
            raise RuntimeError("fixed check cap")
        if time.monotonic_ns() - self.started > 120_000_000_000:
            raise TimeoutError("fixed internal wall cap")
        ok = bool(condition)
        self.result["checks"].append({"name": name, "passed": ok})
        if not ok:
            raise AssertionError(name)

    def case(self, name):
        if len(self.result["cases"]) >= 9 or name in self.result["cases"]:
            raise ValueError("fixed unique case cap")
        self.result["cases"].append(name)

    def keep(self, name, raw):
        if type(raw) is not bytes or name in self.result["artifacts"]:
            raise ValueError("fresh immutable byte artifact required")
        self.result["artifacts"][name] = {**raw_pin(raw), "hex": raw.hex()}

    def reject(self, name, function):
        try:
            function()
        except ValueError as error:
            self.result["details"][name] = {"type": type(error).__name__, "message": str(error)}
            self.check(name, True)
        else:
            self.check(name, False)

    def write(self, path):
        self.result["elapsed_ns"] = time.monotonic_ns() - self.started
        raw = (json.dumps(self.result, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()
        # This is an acceptance cap, never a truncation instruction.
        if len(raw) > 2 * 1024 * 1024:
            self.result["complete"] = False
            self.result["output_cap_exceeded"] = len(raw)
            raw = (json.dumps(self.result, sort_keys=True, separators=(",", ":")) + "\n").encode()
        with Path(path).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return raw_pin(raw)


class CountedCodec:
    def __init__(self, codec, evidence):
        self.codec, self.evidence = codec, evidence

    def emit(self, *args):
        counts = self.evidence.result["counts"]
        counts["codec_emit_attempts"] += 1
        value = self.codec.emit(*args)
        counts["codec_emit_completions"] += 1
        return value

    def decode(self, *args):
        counts = self.evidence.result["counts"]
        counts["codec_decode_attempts"] += 1
        value = self.codec.decode(*args)
        counts["codec_decode_completions"] += 1
        return value
