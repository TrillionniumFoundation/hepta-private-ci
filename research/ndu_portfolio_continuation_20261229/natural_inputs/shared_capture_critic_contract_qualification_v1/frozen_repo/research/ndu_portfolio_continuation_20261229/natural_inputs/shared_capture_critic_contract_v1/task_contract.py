"""Fixed shared-capture task preferences, separate from learned artifacts."""
from dataclasses import dataclass
from fractions import Fraction

from shared_capture_conditional_selector_v1.portfolio_catalog import (
    AXES, COSTS, HORIZON, PRICE_SPEC, PROFILE)
from shared_capture_conditional_selector_v1.return_contract import FEATURE_SPEC, SCORE_SPEC

from ._wire import canonical, digest, exact, float_word, identity, integer, strict_json

CATALOG_SOURCE_SHA256 = "a943a34a6451c0b7bdc53d6fd80fdbe24c358759c90c5f2805716da9f99b4d66"
CATALOG_RULE = "ten front-loaded image0..1/video0..4 prefix plans; no content reselection"
TARGET_KIND = "cell_estimated_generation_catalog_value_before_common_setup"
FEATURE_BYTES = canonical(FEATURE_SPEC)
SCORE_BYTES = canonical(SCORE_SPEC)
FEATURE_DIGEST = identity(FEATURE_SPEC)
SCORE_DIGEST = identity(SCORE_SPEC)
PHYSICAL_ACTIONS = tuple((kind, action, tuple(COSTS[kind, action]))
                         for kind, action in sorted(COSTS))


def catalog_descriptor():
    return dict(source_sha256=CATALOG_SOURCE_SHA256, horizon=HORIZON,
        rule=CATALOG_RULE, axes=list(AXES), maximum_operations=32,
        physical_actions=[[kind, action, list(cost)]
                          for kind, action, cost in PHYSICAL_ACTIONS],
        terminal_score_rule_digest=SCORE_DIGEST,
        cleanup="stop unfinished image/video and decision, then separate close")


CATALOG_DIGEST = identity(catalog_descriptor())


@dataclass(frozen=True)
class TaskPreferenceManifest:
    resource_profile_digest: str
    profile_words: tuple[str, ...]
    resource_ticks_per_unit: tuple[int, ...]
    owner_operation_ticks: int
    selector_fixed_ticks: int
    native_tick_price: int
    scale: int = 10_000_000_000

    def __post_init__(self):
        digest(self.resource_profile_digest, "resource profile")
        if type(self.profile_words) is not tuple or len(self.profile_words) != 6:
            raise ValueError("six immutable profile words")
        delta, rho, lam, beta, bound, rate_bound = (
            exact(word, "finite profile word") for word in self.profile_words)
        # This small interface supports the existing eight-slot problem only.
        if (delta != 1 or bound != 4 or rate_bound != Fraction(1, 32)
                or not 0 <= lam < rho <= 1
                or rho-lam < Fraction(1, 1_000_000)
                or beta < 0 or beta*bound > 1
                or rate_bound > (rho-lam)*bound):
            raise ValueError("unsupported shared-capture profile")
        if (type(self.resource_ticks_per_unit) is not tuple
                or len(self.resource_ticks_per_unit) != 4):
            raise ValueError("four immutable prices")
        for value in self.resource_ticks_per_unit:
            integer(value, "resource price")
        for value in (self.owner_operation_ticks, self.selector_fixed_ticks,
                      self.native_tick_price):
            integer(value, "economic price")
        if type(self.scale) is not int or self.scale != 10_000_000_000:
            raise ValueError("unchanged utility tick scale")
        # A conservative per-slot bound includes generation and final cleanup.
        upper = tuple(sum(max(cost[j] for kind, _, cost in PHYSICAL_ACTIONS
                              if kind == modality) for modality in ("image", "video"))
                      for j in range(4))
        rate_ticks = sum(x*p for x, p in zip(upper, self.resource_ticks_per_unit))
        rate_ticks += 8*self.owner_operation_ticks
        # Existing native catalog allows at most two 10-million-tick calls.
        setup_ticks = (self.selector_fixed_ticks + 20_000_000*self.native_tick_price
                       + 3*self.owner_operation_ticks)
        if max(rate_ticks, setup_ticks) > rate_bound*self.scale:
            raise ValueError("declared price/profile rate domain")

    @classmethod
    def from_frozen_catalog(cls, resource_profile_digest):
        return cls(resource_profile_digest, tuple(float_word(v) for v in PROFILE),
                   tuple(PRICE_SPEC["resource_ticks_per_unit"]),
                   PRICE_SPEC["owner_operation_ticks"], PRICE_SPEC["selector_fixed_ticks"],
                   PRICE_SPEC["native_tick_price"], PRICE_SPEC["scale"])

    def profile_digest(self):
        return identity(dict(schema="hepta.fixed-ndu-profile-words.v1",
                             fields=["delta", "rho", "lambda", "beta", "M", "R"],
                             words=list(self.profile_words)))

    def descriptor(self):
        return dict(schema="hepta.shared-capture-task-preference.v1",
            score_rule=strict_json(SCORE_BYTES, 65536),
            feature_schema=strict_json(FEATURE_BYTES, 65536),
            catalog=catalog_descriptor(), profile_words=list(self.profile_words),
            resource_profile_digest=self.resource_profile_digest,
            prices=dict(scale=self.scale, resource_ticks_per_unit=list(self.resource_ticks_per_unit),
                owner_operation_ticks=self.owner_operation_ticks,
                selector_fixed_ticks=self.selector_fixed_ticks, native_tick_price=self.native_tick_price),
            horizon=8, maximum_operations=32, retained_limit_bytes=4*1024*1024,
            decision_value_limit_bytes=65536,
            information="past integer cell and real progress/budget; terminal future revelation",
            image_target="known frame3 reconstruction, not a future image",
            video_target="four same-capture future frames4..7",
            setup="one common outer h inverse; actual decision cost accounted separately",
            failure="no automatic retry or refund; unobserved value/cost remains unknown",
            evaluation_scope="fixed pixel task, not semantic alignment or all output schedules")

    def identity(self):
        return identity(self.descriptor())
