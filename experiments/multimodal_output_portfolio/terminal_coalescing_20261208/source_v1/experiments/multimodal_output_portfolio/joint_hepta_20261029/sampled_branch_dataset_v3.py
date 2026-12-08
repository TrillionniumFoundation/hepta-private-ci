"""Pure planning interface for sampled-prefix continuation experiments.

This module neither imports Torch nor executes a model. BranchExecutor is a
contract for a separately qualified runtime adapter, not an implementation of
that adapter. Seeds and private targets must never enter a controller view.
"""

from dataclasses import asdict, dataclass
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import random
from typing import Protocol

from .budget_v3 import FEES, MINIMUM_BUDGET


SCHEMA = "hepta.sampled-innovation.branch-plan.v3"
SEED_SCHEMA = "hepta.sampled-prefix-future-seed-plan.v3"
NAMESPACE = "closure-v3-sampled-innovation-headroom-20261207"
ANCESTOR_MANIFEST_SHA256 = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
ANCESTORS = (
    ("hepta-17-32", "61e71dc1f4923a6a8941592a769b857bbd2396d607c19e2f006fe3af4ea4076c"),
    ("hepta-29-32", "9cb8143bce026ef0fc56cd7d5b2a1c1ab2591bf132de5aa12cf37622f885af78"),
    ("ordinary-17-32", "7be4502a00063321358734340b85fafd87ca2e13df2eaba5341e362f0c2ab98f"),
    ("ordinary-29-32", "338c09aab1fa35370936aac53c93868ae86f6c8d0d69e3fe23d666ff89a522ac"),
)
SUFFIXES = (("stop",), ("image", "stop"), ("audio", "stop"),
            ("video", "stop"), ("text", "stop"))


def identity(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def _sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


@dataclass(frozen=True)
class BranchSeeds:
    """Runtime-only seeds; prefix has no suffix/future dependence.

    These field names define the worker-side wire contract. A runtime adapter
    must bind an explicitly versioned sampled_seed_plan and audit the mapping.
    It may not mutate generators or patch methods inside a running episode.
    """

    policy_seed: int
    prefix_core_seed: int
    continuation_core_seed: int
    emission_seed: int
    prefix_content_transitions: int = 1
    schema: str = SEED_SCHEMA

    def __post_init__(self):
        seeds = (self.policy_seed, self.prefix_core_seed, self.continuation_core_seed, self.emission_seed)
        if (any(type(seed) is not int or not 0 <= seed < 2 ** 63 for seed in seeds)
                or len(set(seeds)) != len(seeds)):
            raise ValueError("Every stream requires a nonnegative 63-bit integer seed")
        if (type(self.prefix_content_transitions) is not int or self.prefix_content_transitions != 1
                or self.schema != SEED_SCHEMA):
            raise ValueError("This experiment binds exactly one prefix content transition")


@dataclass(frozen=True)
class BranchCase:
    namespace: str
    role: str
    source_id: int
    ancestor: str
    ancestor_file_sha256: str
    prefix_draw: int
    future_draw: int
    suffix: tuple
    seeds: BranchSeeds
    initial_credits: int = 140
    horizon: int = 2
    resource_observation: str = "logical_zero"

    def __post_init__(self):
        if (self.namespace not in (NAMESPACE, NAMESPACE + "/qualification")
                or self.role not in ("TRAIN", "CAL", "QUALIFICATION")
                or any(type(x) is not int or x < 0 for x in (self.source_id, self.prefix_draw, self.future_draw))
                or dict(ANCESTORS).get(self.ancestor) != self.ancestor_file_sha256
                or self.suffix not in SUFFIXES or type(self.seeds) is not BranchSeeds
                or self.initial_credits != 140 or self.horizon != 2
                or self.resource_observation != "logical_zero"):
            raise ValueError("Case differs from the declared branch experiment")

    @property
    def source_namespace(self):
        return f"{self.namespace}/{self.role.lower()}"

    @property
    def actions(self):
        return ("shared",) + self.suffix

    @property
    def required_service_credits(self):
        return MINIMUM_BUDGET + sum(FEES[action] for action in self.actions if action != "stop")

    @property
    def case_id(self):
        return identity(asdict(self))

    @property
    def prefix_key(self):
        return (self.namespace, self.role, self.source_id, self.ancestor, self.prefix_draw)


class BranchExecutor(Protocol):
    """Runs one whole fixed episode, including its prefix, exactly once.

    The implementation owns registered public/observer lookup by source identity;
    it never supplies an observer, branch table, seed or target to a selector.
    Directory creation is exclusive. A failed admitted request still returns a
    row and its actual cost. An unadmitted identity/contract error aborts the run.
    """

    def execute_branch(self, case: BranchCase, directory: Path) -> dict: ...


@dataclass(frozen=True)
class BranchPlan:
    qualification: bool = False

    def __post_init__(self):
        if type(self.qualification) is not bool:
            raise ValueError("Qualification is an explicit Boolean population choice")

    @property
    def namespace(self):
        return NAMESPACE + ("/qualification" if self.qualification else "")

    @property
    def roles(self):
        return (("QUALIFICATION", 2),) if self.qualification else (("TRAIN", 32), ("CAL", 16))

    @property
    def draws(self):
        return 2 if self.qualification else 4

    def cases(self, role):
        """Fixed source/prefix/future blocks, randomized ancestor/suffix order.

        CAL is a separate call so a future worker can require a frozen TRAIN
        predictor manifest before admitting it. No target is accessed here.
        """
        if role not in dict(self.roles):
            raise ValueError("Role is outside this frozen population")
        for source_id, prefix_draw, future_draw in itertools.product(
                range(dict(self.roles)[role]), range(self.draws), range(self.draws)):
            block = []
            for (ancestor, pin), suffix in itertools.product(ANCESTORS, SUFFIXES):
                prefix = {"schema": SEED_SCHEMA, "namespace": self.namespace, "role": role,
                          "source_id": source_id, "ancestor": ancestor, "ancestor_file_sha256": pin,
                          "prefix_draw": prefix_draw}
                future = {**prefix, "future_draw": future_draw}
                seed = lambda key, stream: int(identity({**key, "stream": stream})[:15], 16)
                streams = BranchSeeds(seed(prefix, "policy"), seed(prefix, "prefix_core"),
                                      seed(future, "continuation_core"), seed(future, "emission"))
                block.append(BranchCase(self.namespace, role, source_id, ancestor, pin,
                                        prefix_draw, future_draw, suffix, streams))
            order = {"order_seed": 9700200, "namespace": self.namespace, "role": role,
                     "source": source_id, "prefix_draw": prefix_draw, "future_draw": future_draw}
            random.Random(int(identity(order), 16)).shuffle(block)
            yield from block

    def declaration(self):
        counts = {role: count * self.draws ** 2 * len(ANCESTORS) * len(SUFFIXES)
                  for role, count in self.roles}
        return {"schema": SCHEMA, "status": "design_only_runtime_adapter_pending",
                "namespace": self.namespace, "roles": dict(self.roles), "prefix_draws": self.draws,
                "future_draws": self.draws, "ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
                "ancestor_files": dict(ANCESTORS), "prefix": ["shared"], "suffixes": SUFFIXES,
                "initial_credits": 140, "horizon": 2, "resource_observation": "logical_zero",
                "episodes_by_role": counts, "total_episodes": sum(counts.values()),
                "successful_media_files_upper_bound": 4 * sum(counts.values()),
                "execution_order": "source_prefix_future_block_interleaved", "order_seed": 9700200,
                "bootstrap_replicates": 2000, "gamma": 2., "all_failed_requests_retained": True,
                "prefix_cost_accounting": "execute_and_charge_prefix_once_per_branch_request",
                "core_noise_partition": "first_content_transition_prefix;_later_content_continuation",
                "private_target_access": "registered_observer_after_actual_four_file_readback",
                "raw_noise_and_seed_access": "audit_only;_never_controller_features",
                "CAL_is_confirmation": False, "physical_cost_gradient_certified": False,
                "trained_under_sampled_law": False, "semantic_qualification": False}


def validate_receipt(case, row):
    """Validate interface binding, not media bytes or the runtime cost ledger.

    The independent file/ledger verifier remains mandatory. In particular a
    well-formed digest in this row is not proof that a file was actually written.
    """
    if row.get("case_id") != case.case_id or row.get("seed_plan") != asdict(case.seeds):
        raise ValueError("Branch row is not bound to its planned streams and case")
    if row.get("resource_observation") != "logical_zero":
        raise ValueError("Measured clocks are outside this information experiment")
    for name in ("trajectory_sha256", "runtime_profile_sha256", "model_execution_sha256", "public_sha256"):
        if not _sha(row.get(name)):
            raise ValueError(f"Missing execution identity: {name}")
    state = row.get("prefix_state_sha256")
    if state is not None and not _sha(state):
        raise ValueError("Invalid realized prefix-state identity")
    files = row.get("artifact_sha256")
    if not isinstance(files, dict) or not set(files) <= {"image", "audio", "video", "text"}:
        raise ValueError("Unexpected media schema")
    if any(not _sha(pin) for pin in files.values()):
        raise ValueError("Invalid media identity")
    if row.get("failure") is None and (state is None or len(files) != 4):
        raise ValueError("Successful branch requires a realized prefix and four files")
    if row.get("failure") is not None and (not isinstance(row["failure"], str) or not row["failure"]):
        raise ValueError("Failures need an explicit receipt, not silent omission")
    if row.get("requested_actions") != list(case.actions):
        raise ValueError("Branch action request changed")


def validate_complete_population(plan, role, rows):
    """Reject duplicates/missing cells, and compare all available prefix states.

    Early failures remain in the population. They reduce identifiable public
    selection coverage; they are never filled from another successful branch.
    A selection estimate requiring absent states must fail closed as a whole.
    """
    expected = {case.case_id: case for case in plan.cases(role)}
    seen, prefixes, early_failures = set(), {}, 0
    for row in rows:
        key = row.get("case_id")
        if key not in expected or key in seen:
            raise ValueError("Unknown or duplicated planned branch")
        case = expected[key]; validate_receipt(case, row); seen.add(key)
        state = row.get("prefix_state_sha256")
        if state is None:
            early_failures += 1
        else:
            bound = (row["public_sha256"], row["model_execution_sha256"],
                     row["runtime_profile_sha256"], state)
            if prefixes.setdefault(case.prefix_key, bound) != bound:
                raise ValueError("One frozen prefix changed across future draws or suffixes")
    if seen != set(expected):
        raise ValueError("The planned population has missing branches, including failures")
    return {"planned": len(expected), "retained": len(seen), "prefix_groups_observed": len(prefixes),
            "predecision_failure_rows": early_failures,
            "complete_prefix_observation": early_failures == 0,
            "actual_media_and_cost_ledger_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qualification", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    plan = BranchPlan(args.qualification)
    with args.output.open("x") as file:
        json.dump(plan.declaration(), file, indent=2, sort_keys=True, allow_nan=False)
        file.write("\n")


if __name__ == "__main__":
    main()
