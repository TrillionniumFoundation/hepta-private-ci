"""Frozen, runtime-owned prefix and future random-stream identities.

A future key never enters a prefix key, model feature or selector input. Common
future keys across actions are only a comparison coupling, never an oracle for
choosing the action on that same draw. The ideal independence claim still uses
the declared pseudorandom simulation convention; hashes do not prove physical
randomness. A worker must freeze all source/draw allocations before outcomes.
"""

from dataclasses import asdict, dataclass

from .contract import digest


PROFILE = "hepta.sampled-prefix-future-seed-plan.v3"


@dataclass(frozen=True, slots=True)
class SampledSeedPlan:
    policy_seed: int
    prefix_core_seed: int
    continuation_core_seed: int
    emission_seed: int
    prefix_content_transitions: int = 1
    schema: str = PROFILE

    def __post_init__(self):
        seeds = (self.policy_seed, self.prefix_core_seed, self.continuation_core_seed, self.emission_seed)
        if (self.schema != PROFILE or type(self.prefix_content_transitions) is not int
                or self.prefix_content_transitions != 1
                or any(type(value) is not int or not 0 <= value < 2 ** 63 for value in seeds)
                or len(set(seeds)) != len(seeds)):
            raise ValueError("A frozen one-transition prefix and four distinct nonnegative int63 stream seeds are required")

    def receipt(self):
        return asdict(self)


def stream_seeds(seed, plan=None):
    if type(seed) is not int or not 0 <= seed < 2 ** 63:
        raise ValueError("A nonnegative int63 policy seed is required")
    if plan is None:
        result = {"policy": seed, **{name: int(digest({"seed": seed, "stream": name})[:15], 16)
                                     for name in ("sampled_core", "emission")}}
    else:
        if type(plan) is not SampledSeedPlan or seed != plan.policy_seed:
            raise ValueError("The exact frozen seed plan must agree with the policy seed")
        plan.__post_init__()
        result = {"policy": plan.policy_seed, "sampled_core_prefix": plan.prefix_core_seed,
                  "sampled_core_continuation": plan.continuation_core_seed, "emission": plan.emission_seed}
    if len(set(result.values())) != len(result):
        raise ValueError("Distinct named streams cannot share a seed")
    return result


def core_stream_name(content_transitions, plan=None):
    if type(content_transitions) is not int or content_transitions < 0:
        raise ValueError("A nonnegative content transition count is required")
    if plan is None:
        return "sampled_core"
    if type(plan) is not SampledSeedPlan:
        raise ValueError("Only the exact frozen prefix/future plan is supported")
    return "sampled_core_prefix" if content_transitions < plan.prefix_content_transitions else "sampled_core_continuation"
