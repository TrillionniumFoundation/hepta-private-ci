"""Direct initial-preference conditioning of the pinned affine finite portfolio.

No body/formation implementation is copied or modified. The inherited actor
is called once with b_eff = b + v*u0; binary64 association is W@f + b_eff.
This is a restricted scalar research policy, not a state-complete controller.
"""
from dataclasses import replace
from types import MappingProxyType
import math
import numpy as np
from dynamic_portfolio import frozen
from formation_forward import AffineFormationPortfolio


class DirectPreferencePortfolio(AffineFormationPortfolio):
    profile = "hepta.ndu.fixed-H.direct-preference.scalar-fixture.v1"

    def default_parameters(self):
        parameters = super().default_parameters()
        if sum(value.size for value in parameters.values()) != 131:
            raise ValueError("this adapter requires the pinned 131-parameter base")
        parameters["actor.preference"] = np.zeros(3, dtype=np.float64)
        return parameters

    def forward(self, supplied, encoded_input, *, u0=0.0):
        if isinstance(u0, bool) or not math.isfinite(u0):
            raise ValueError("finite scalar initial preference required")
        u0 = float(u0)
        # DynamicPortfolio.parameters calls this subclass's default_parameters:
        # the complete 134 names/shapes are checked before the bias mapping.
        parameters = self.parameters(supplied)
        preference = parameters["actor.preference"]
        zero_v = not bool(np.count_nonzero(preference))
        if zero_v:
            # Preserve the old bias, including signed zero. This does NOT
            # disable the v derivative in reverse at the zero-v face.
            term, effective_bias = frozen([0., 0., 0.]), parameters["actor.bias"]
        else:
            term = frozen(preference*u0)
            effective_bias = frozen(parameters["actor.bias"]+term)
        call_parameters = dict(parameters)
        call_parameters["actor.bias"] = effective_bias
        trace = super().forward(call_parameters, encoded_input, u0=u0)
        work = dict(trace.work)
        work.update(direct_preference_conditioning=True,
                    conditioning_scalar_parameters=3,
                    conditioning_zero_v_passthrough=zero_v,
                    conditioning_term=tuple(float(v) for v in term),
                    conditioning_effective_bias=tuple(float(v) for v in effective_bias),
                    conditioning_forward_products=0 if zero_v else 3,
                    conditioning_forward_additions=0 if zero_v else 3,
                    conditioning_operation_scope="declared scalar algebra; copies/checks extra; not measured hardware cost",
                    conditioning_logit_order="W@f + (b + v*u0); zero-v preserves b bytes")
        # Routes and their tapes are unchanged. Restore the untransformed
        # parameter snapshot for the chain rule and for the caller's evidence.
        return replace(trace, parameters=parameters, work=MappingProxyType(work))

    def reverse(self, trace):
        # The parent first enforces owner/configuration and differentiates all
        # original routes with trace.probability. It never reads bias values.
        original = super().reverse(trace)
        logits_bar = original["logits_cotangent"]
        preference = trace.parameters["actor.preference"]
        preference_gradient = trace.initial_preference*logits_bar
        direct_u0 = float(preference@logits_bar)
        indirect_u0 = original["initial_preference"]
        u0_bar = (indirect_u0 if not bool(np.count_nonzero(preference))
                  else float(indirect_u0+direct_u0))
        if (not np.isfinite(preference_gradient).all()
                or not math.isfinite(direct_u0) or not math.isfinite(u0_bar)):
            raise ArithmeticError("nonfinite direct-preference VJP")
        gradients = dict(original["parameters"])
        gradients["actor.preference"] = np.array(preference_gradient, copy=True)
        result = dict(original)
        result.update(parameters=gradients, initial_preference=float(u0_bar),
                      direct_preference_cotangent=direct_u0,
                      non_actor_preference_cotangent=float(indirect_u0))
        result["work"] = dict(original["work"], conditioning_vjp_products=6,
                              conditioning_vjp_additions=2 if not np.count_nonzero(preference) else 3,
                              conditioning_operation_scope="scalar algebra count, not measured instructions")
        return result
