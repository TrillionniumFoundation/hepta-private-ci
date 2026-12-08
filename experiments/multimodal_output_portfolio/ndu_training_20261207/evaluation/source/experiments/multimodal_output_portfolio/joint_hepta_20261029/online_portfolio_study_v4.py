"""Prespecified complete online populations; no outcomes or model access."""

from dataclasses import asdict, dataclass
import itertools
import random

from .online_portfolio_policy_v4 import ARMS
from .sampled_branch_dataset_v3 import ANCESTORS, BranchSeeds, identity


NAMESPACE = "closure-v4-sampled-online-portfolio-20261207"
SCHEMA = "hepta.sampled-online-portfolio.complete-study.v4"


@dataclass(frozen=True)
class OnlineCaseV4:
    ancestor: str
    ancestor_file_sha256: str
    source_id: int
    prefix_draw: int
    future_draw: int
    arm: str
    integration: bool = False

    @property
    def namespace(self):
        return NAMESPACE + ("/qualification" if self.integration else "")

    @property
    def data_role(self):
        return "QUALIFICATION" if self.integration else "DEV"

    @property
    def source_namespace(self):
        return self.namespace + "/" + self.data_role.lower()

    @property
    def seeds(self):
        prefix = {"namespace": self.namespace, "data_role": self.data_role, "ancestor": self.ancestor,
                  "ancestor_file_sha256": self.ancestor_file_sha256, "source_id": self.source_id,
                  "prefix_draw": self.prefix_draw, "schema": "hepta.online-portfolio.four-stream-allocation.v4"}
        future = {**prefix, "future_draw": self.future_draw}
        seed = lambda key, stream: int(identity({**key, "stream": stream})[:15], 16)
        return BranchSeeds(seed(prefix, "policy"), seed(prefix, "prefix_core"),
                           seed(future, "continuation_core"), seed(future, "emission"))

    def declaration(self):
        return {**asdict(self), "namespace": self.namespace, "data_role": self.data_role,
                "seeds": asdict(self.seeds), "budget_service_credits": 140, "horizon": 2,
                "resource_observation": "logical_zero"}

    @property
    def case_id(self):
        return identity(self.declaration())


@dataclass(frozen=True)
class OnlinePlanV4:
    integration: bool = False

    def __post_init__(self):
        if type(self.integration) is not bool:
            raise ValueError("A separate qualification population must be explicitly declared")

    @property
    def sources(self):
        return 2 if self.integration else 32

    @property
    def prefix_draws(self):
        return 2 if self.integration else 4

    @property
    def future_draws(self):
        return 2 if self.integration else 4

    @property
    def sources_per_block(self):
        return 2 if self.integration else 4

    def cases(self):
        for source, prefix, future in itertools.product(range(self.sources), range(self.prefix_draws), range(self.future_draws)):
            block = [OnlineCaseV4(ancestor, pin, source, prefix, future, arm, self.integration)
                     for ancestor, pin in ANCESTORS for arm in ARMS]
            order_seed = int(identity({"order_seed": 9700502, "integration": self.integration,
                "source_id": source, "prefix_draw": prefix, "future_draw": future})[:16], 16)
            random.Random(order_seed).shuffle(block)
            yield from block

    def block(self, index):
        count = self.sources // self.sources_per_block
        if type(index) is not int or not 0 <= index < count:
            raise ValueError("A complete prespecified source block is required")
        start = index * self.sources_per_block
        cases = [case for case in self.cases() if start <= case.source_id < start + self.sources_per_block]
        return {"index": index, "source_start": start, "source_stop": start + self.sources_per_block,
                "planned_requests": len(cases)}, cases

    def declaration(self):
        return {"schema": SCHEMA, "namespace": NAMESPACE + ("/qualification" if self.integration else ""),
            "integration_only": self.integration, "ancestors": dict(ANCESTORS), "arms": list(ARMS),
            "sources": self.sources, "prefix_draws": self.prefix_draws, "future_draws": self.future_draws,
            "source_blocks": self.sources // self.sources_per_block, "sources_per_block": self.sources_per_block,
            "actual_requests": self.sources * self.prefix_draws * self.future_draws * len(ANCESTORS) * len(ARMS),
            "interleaved_order_seed": 9700502, "bootstrap_seed": 9700503,
            "bootstrap_replicates": 32 if self.integration else 2000,
            "primary": "full_invocation_return", "gamma": 2., "budget_service_credits": 140, "horizon": 2,
            "all_failures_retained": True, "deployed_feature_query_cost_measured": True,
            "head_or_generator_updates": 0, "seed_or_threshold_selection_from_DEV": False}


def validate_online_rows(rows, cases):
    cases = list(cases)
    if [row["case_id"] for row in rows] != [case.case_id for case in cases]:
        raise ValueError("The complete ordered online population, including failed requests, is required")
    if any(identity(row["case"]) != identity(case.declaration()) for row, case in zip(rows, cases)):
        raise ValueError("An online request declaration changed")

