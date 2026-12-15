"""A fixed-anchor coordinate change of the sealed SG classifier.

This module trains the same hidden parameters and readout. The offset stores
zeta in anchored coordinates. The reference input is deterministic and has no
labels or learnable parameters. Its feature branch receives its exact VJP.
"""
import hashlib
from pathlib import Path

import numpy as np

import sealed_classifier as original
from kernel import FeatureKernel


SEALED_SHA256 = "568b7388f4bae3d5141db8d61df0df8cf7a622d5adfd2f25ba83337f2d63be7d"
if hashlib.sha256(Path(original.__file__).read_bytes()).hexdigest() != SEALED_SHA256:
    raise RuntimeError("The sealed reference classifier changed")

SHAPES, TRAINABLE, CELLS, LOWER, CLASSES = (
    original.SHAPES, original.TRAINABLE, original.CELLS, original.LOWER, original.CLASSES)
STEPS, SUBSTEPS = 16, 2


def fixed_anchor():
    """One 16-step zero-position/zero-change sequence with the fixed clock."""
    result = np.zeros((1, STEPS, 5), dtype=np.float64)
    result[0, :, 4] = np.repeat(np.linspace(-1., 1., 8), SUBSTEPS)
    return result


def trainable_keys(pricing):
    if pricing not in ("live", "frozen"):
        raise ValueError("Unknown pricing arm")
    return tuple(k for k in TRAINABLE if pricing != "frozen" or k != "initial_control")


class Network:
    def __init__(self, pricing="live"):
        self.pricing = pricing
        self.kernel = FeatureKernel(pricing=pricing)
        self.anchor = fixed_anchor()

    def anchor_feature(self, params, anchor_override=None):
        anchor = self._anchor(anchor_override)
        result, _ = self.kernel.primal(params, anchor, record=False)
        return result["features"][0]

    def _anchor(self, anchor_override):
        # Override is a derivative-qualification interface. Training never uses
        # it, and it does not add a parameter to the model.
        anchor = self.anchor if anchor_override is None else np.asarray(anchor_override, dtype=np.float64)
        if anchor.shape != (1, STEPS, 5) or not np.isfinite(anchor).all():
            raise ValueError("Expected one finite 16-step reference input")
        return anchor

    def to_anchored(self, params):
        original.validate(params)
        result = {k:v.copy() for k,v in params.items()}
        baseline = self.anchor_feature(params)
        result["offset"] += ((baseline-params["center"])/params["scale"])@params["readout"]
        return result

    def to_original(self, params):
        original.validate(params)
        result = {k:v.copy() for k,v in params.items()}
        baseline = self.anchor_feature(params)
        result["offset"] -= ((baseline-params["center"])/params["scale"])@params["readout"]
        return result

    def forward(self, params, inputs, target=None, gradient=False,
                cotangent=None, anchor_override=None):
        original.validate(params)
        x = np.asarray(inputs, dtype=np.float64)
        if x.ndim != 3 or x.shape[1:] != (STEPS,5) or len(x)<1 or not np.isfinite(x).all():
            raise ValueError("This fixed-horizon model requires nonempty [batch,16,5] inputs")
        n = len(x)
        if cotangent is not None and target is not None:
            raise ValueError("Choose a logit cotangent or a CE target, not both")
        if gradient and target is None and cotangent is None:
            raise ValueError("An adjoint needs a valid CE target or explicit logit cotangent")
        if target is not None:
            target = np.asarray(target, dtype=np.float64)
            if (target.shape != (n,CLASSES) or not np.isfinite(target).all()
                    or np.any(target<0)
                    or not np.allclose(target.sum(1),1.,atol=1e-12,rtol=0.)):
                raise ValueError("CE targets must belong to the probability simplex")
        if cotangent is not None:
            cotangent = np.asarray(cotangent, dtype=np.float64)
            if cotangent.shape != (n,CLASSES) or not np.isfinite(cotangent).all():
                raise ValueError("Expected a finite batch-by-class logit cotangent")
        record = gradient or cotangent is not None
        anchor = self._anchor(anchor_override)
        joint = np.concatenate((x,anchor), axis=0)
        full, context = self.kernel.primal(params, joint, record=record)
        features, reference = full["features"][:-1], full["features"][-1]
        standardized = (features-reference)/params["scale"]
        prediction = standardized@params["readout"]+params["offset"]
        if not np.isfinite(prediction).all():
            raise ArithmeticError("Nonfinite anchored logits")
        result = dict(prediction=prediction,features=features,anchor_features=reference,
                      standardized_features=standardized,mass_error=full["mass_error"],
                      minimum_state=full["minimum_state"],
                      final_state=full["final_state"][:-1],
                      final_boundary_state=full["final_boundary_state"][:-1],
                      final_pricing_control=full["final_pricing_control"][:-1],
                      final_value_fields=full["final_value_fields"][:-1],
                      anchor_final_state=full["final_state"][-1],
                      examples_including_anchor=n+1)
        if target is not None:
            shift = prediction-prediction.max(1,keepdims=True)
            logprob = shift-np.log(np.exp(shift).sum(1,keepdims=True))
            result["loss"] = float(-np.mean(np.sum(target*logprob,axis=1)))
            if gradient:
                cotangent = (np.exp(logprob)-target)/n
        if not record:
            return result
        # Every sample contributes +B_i to its own feature row and -B_i to
        # the one shared reference row. No CE target is fabricated here.
        feature_bar = (cotangent@params["readout"].T)/params["scale"]
        anchor_bar = -feature_bar.sum(0,keepdims=True)
        joint_bar = np.concatenate((feature_bar,anchor_bar),axis=0)
        hidden, input_bar = self.kernel.pullback(params, context, joint_bar)
        hidden["readout"] = standardized.T@cotangent
        hidden["offset"] = cotangent.sum(0)
        if not all(np.isfinite(value).all() for value in hidden.values()):
            raise ArithmeticError("Nonfinite anchored parameter VJP")
        result.update(gradient=hidden,input_gradient=input_bar[:-1],
                      anchor_input_gradient=input_bar[-1:],
                      feature_cotangent=feature_bar,anchor_feature_cotangent=anchor_bar)
        return result
