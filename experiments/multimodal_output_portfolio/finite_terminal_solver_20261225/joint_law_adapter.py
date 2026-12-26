"""Bridge from the pinned complete joint digit/image law to free terminal outputs."""
from dataclasses import dataclass
import numpy as np
from solver_problem import TerminalProblem, readonly
from solver_reference import target_law, model


@dataclass(frozen=True)
class BridgeBars:
    bridge: object
    finite_owner: object
    partial_input: np.ndarray
    law_logits: np.ndarray
    support_images: np.ndarray


@dataclass(frozen=True)
class JointImageBridge:
    observed: np.ndarray
    law: object
    problem: TerminalProblem

    def pullback(self, bars):
        self.law.validate_for(self.observed)
        if bars.owner.problem is not self.problem:
            raise ValueError("Finite cotangents belong to another exact bridge problem")
        n, k = self.law.probabilities.shape
        coefficient_bar = bars.coefficients.sum(axis=1)
        difference = self.observed[:, None, model.VISIBLE]-self.law.images[:, :, model.VISIBLE]
        visible_bar = coefficient_bar[:, :, None]*difference/64
        partial = np.zeros((n, 64))
        partial[:, model.VISIBLE] = -visible_bar.sum(axis=1)
        image_bar = np.zeros((n, k, 64))
        image_bar[:, :, model.VISIBLE] = visible_bar
        image_bar[:, :, model.MISSING] = bars.support
        return BridgeBars(self, bars.owner, partial, bars.law_logits, image_bar)

    def total_input(self, bars, provider):
        if bars.bridge is not self or bars.finite_owner.problem is not self.problem:
            raise ValueError("Input cotangents must belong to this exact bridge")
        if type(provider) is not target_law.FrozenAffineLawMap:
            raise ValueError("A declared frozen input-to-law map is required for a total derivative")
        return bars.partial_input+provider.pullback(self.observed, self.law,
                                                    bars.law_logits, bars.support_images)


def from_joint_law(observed, law):
    if type(law) is not target_law.JointTargetLaw:
        raise ValueError("A complete admitted joint law is required")
    observed = np.asarray(observed, dtype=np.float64)
    law.validate_for(observed)
    difference = observed[:, None, model.VISIBLE]-law.images[:, :, model.VISIBLE]
    common = .5-np.sum(difference*difference, axis=2)/128
    a = common[:, None, :]+.5*(np.arange(10)[None, :, None] == law.labels[:, None, :])
    problem = TerminalProblem(law.probabilities, law.images[:, :, model.MISSING], a,
                              np.full(32, 1/128), tuple(f"token_{j}" for j in range(10)),
                              law.observed_digest, law.content_digest)
    return JointImageBridge(readonly(observed), law, problem)
