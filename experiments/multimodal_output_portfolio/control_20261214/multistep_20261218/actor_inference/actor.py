#!/usr/bin/env python3
"""One finite synthetic state -> frozen actor probabilities; no DP or training."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
RESULTS_SHA256 = "936c5d4878d04b7fed983f99991c3194936d20dfd57937f8cef3a56f00e0eb1b"
PARAMETER_SHA256 = {
    "exact_risk_adjoint_seed11": "1f3bee2bac020205c6e857f374066f58ff85d5e4a75d7279fbf133354da1d423",
    "exact_risk_adjoint_seed29": "832033e9205273eb98490bd5090b8d6749ab8b007c9b6ce7831aeebce66c8eba",
    "exact_risk_adjoint_seed47": "ca63c2474fc8594b4c4dea493c6fbf0c82d5cbe1b9ed9fe172f76f1a4c674a4b",
    "physical_occupancy_ablation_seed11": "b80d6e05e963eab7db0c4c5a95b52972528952a7e1bde4f8a3e88aec8554f650",
    "physical_occupancy_ablation_seed29": "1700ddb53a22a74076e00b195a1420343dc50df5359cdc0d0ece59a127e1ec68",
    "physical_occupancy_ablation_seed47": "623471d5da85eb0a1b1a1e94d18e0d9aac37c1b3540efed3a88cef28a72066be",
}
ACTIONS = ("emit", "refine_text", "refine_audio", "refine_image", "refine_video")
LOWER = np.repeat([0.45, 0.0, 0.02], 4)
UPPER = np.repeat([0.95, 0.25, 0.09], 4)
CENTER, SCALE = (LOWER + UPPER) / 2, (UPPER - LOWER) / 2


class Actor:
    """Load one explicitly selected, identity-checked final trained policy."""

    def __init__(self, model_id, artifact_directory=ROOT):
        if not isinstance(model_id, str) or model_id not in PARAMETER_SHA256:
            raise ValueError("An explicit registered model_id is required; there is no default")
        artifact = json.loads((Path(artifact_directory) / f"{model_id}.json").read_text())
        method, seed = model_id.rsplit("_seed", 1)
        expected = {"schema": "hepta.synthetic.actor.parameters.v1", "model_id": model_id,
                    "method": method, "seed": int(seed), "dtype": "float64_le",
                    "results_sha256": RESULTS_SHA256, "parameter_sha256": PARAMETER_SHA256[model_id]}
        if any(artifact.get(k) != v for k, v in expected.items()):
            raise ValueError("Actor metadata does not match the pinned trained source")
        theta = np.asarray(artifact["parameters"], dtype="<f8")
        if theta.shape != (581,) or not np.all(np.isfinite(theta)):
            raise ValueError("Exactly 581 finite float64 parameters are required")
        if hashlib.sha256(theta.tobytes()).hexdigest() != PARAMETER_SHA256[model_id]:
            raise ValueError("Actor parameters differ from the frozen training result")
        theta.setflags(write=False)
        self.model_id = model_id
        self.w1, self.b1 = theta[:432].reshape(18, 24), theta[432:456]
        self.w2, self.b2 = theta[456:576].reshape(24, 5), theta[576:]

    def infer(self, state):
        """Validate one public state and return probabilities plus first-max action.

        h counts remaining refinements, not elapsed time. The domain has exactly
        h+1 unit-work credits including compulsory emission; arbitrary budgets
        and contexts outside the original declared ranges are unsupported.
        """
        fields = {"context", "quality_bits", "remaining_steps", "budget"}
        if not isinstance(state, dict) or set(state) != fields:
            raise ValueError("State must contain exactly context, quality_bits, remaining_steps, budget")
        s, h, budget = (state[k] for k in ("quality_bits", "remaining_steps", "budget"))
        for value, lower, upper in ((s, 0, 15), (h, 0, 4), (budget, 1, 5)):
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                raise ValueError("Quality bits, remaining steps and budget must be integers")
            if not lower <= value <= upper:
                raise ValueError("State is outside the registered finite domain")
        if budget != h + 1:
            raise ValueError("The exact remaining budget must equal remaining_steps + 1")
        s, h, budget = int(s), int(h), int(budget)
        raw = state["context"]
        if not isinstance(raw, (list, tuple, np.ndarray)):
            raise ValueError("Context must be a twelve-element numeric sequence")
        if any(isinstance(v, (bool, np.bool_)) for v in raw):
            raise ValueError("Boolean context coordinates are unsupported")
        context = np.asarray(raw)
        if context.shape != (12,) or context.dtype.kind not in "fiu":
            raise ValueError("Context must contain exactly twelve real numbers")
        context = context.astype(np.float64)
        if not np.all(np.isfinite(context)) or np.any(context < LOWER) or np.any(context > UPPER):
            raise ValueError("Context coordinates must be finite and within the frozen ranges")
        if h == 0:
            probability = np.array([1., 0., 0., 0., 0.])
        else:
            features = np.empty(18)
            features[:12] = (context - CENTER) / SCALE
            features[12:16] = 2 * ((s >> np.arange(4)) & 1) - 1
            features[16:] = (h / 4, budget / 5)
            hidden = np.tanh(features @ self.w1 + self.b1)
            logits = hidden @ self.w2 + self.b2
            probability = np.exp(logits - logits.max())
            probability /= probability.sum()
        action = int(probability.argmax())
        return {"model_id": self.model_id, "probabilities": probability.tolist(),
                "greedy_action_index": action, "greedy_action": ACTIONS[action], "forced_emit": h == 0}

    def infer_json(self, text):
        """Parse a JSON request and perform the complete single-state operation."""
        return self.infer(json.loads(text))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, choices=tuple(PARAMETER_SHA256))
    args = parser.parse_args()
    actor = Actor(args.model)
    for line in sys.stdin:
        try:
            result = actor.infer_json(line)
        except (ValueError, TypeError, OverflowError) as error:
            result = {"error": type(error).__name__, "message": str(error)}
        print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
