"""Complete static/conditional populations; no model, target or outcome access."""

from dataclasses import asdict, dataclass
import itertools
import random

from .budget_v3 import ACTIONS, FEES, MINIMUM_BUDGET
from .sampled_branch_dataset_v3 import ANCESTORS, BranchSeeds, NAMESPACE, SEED_SCHEMA, identity


def static_schedules():
    result = []
    for length in range(3):
        for actions in itertools.product(ACTIONS[:-1], repeat=length):
            if any(a == b == "verify" for a, b in zip(actions, actions[1:])):
                continue
            if MINIMUM_BUDGET + sum(FEES[action] for action in actions) <= 140:
                result.append(actions + ("stop",))
    return tuple(result)


SUFFIXES = (("stop",), ("image", "stop"), ("audio", "stop"), ("video", "stop"), ("text", "stop"))


@dataclass(frozen=True)
class StudyCase:
    namespace: str
    data_role: str
    phase: str
    source_id: int
    ancestor: str
    ancestor_file_sha256: str
    prefix_draw: int
    future_draw: int
    choice: int
    actions: tuple
    initial_credits: int = 140
    horizon: int = 2
    resource_observation: str = "logical_zero"

    @property
    def source_namespace(self):
        return f"{self.namespace}/{self.data_role.lower()}"

    @property
    def seeds(self):
        prefix = {"schema": SEED_SCHEMA, "namespace": self.namespace, "role": self.data_role,
                  "source_id": self.source_id, "ancestor": self.ancestor,
                  "ancestor_file_sha256": self.ancestor_file_sha256, "prefix_draw": self.prefix_draw}
        future = {**prefix, "future_draw": self.future_draw}
        seed = lambda key, stream: int(identity({**key, "stream": stream})[:15], 16)
        return BranchSeeds(seed(prefix, "policy"), seed(prefix, "prefix_core"),
                           seed(future, "continuation_core"), seed(future, "emission"))

    def declaration(self):
        return {**asdict(self), "actions": list(self.actions), "seeds": asdict(self.seeds)}

    @property
    def case_id(self):
        return identity(self.declaration())

    @property
    def prefix_key(self):
        return (self.namespace, self.data_role, self.source_id, self.ancestor, self.prefix_draw)

    @property
    def conditional(self):
        return self.phase in {"TRAIN_BRANCH", "CAL_BRANCH"}


@dataclass(frozen=True)
class StudyPlan:
    ancestors: tuple = ANCESTORS
    integration: bool = False

    def __post_init__(self):
        if type(self.integration) is not bool:
            raise ValueError("Integration population must be explicitly declared")
        if self.integration:
            if len(self.ancestors) != 1 or self.ancestors[0][0] != "fixture":
                raise ValueError("Integration is one explicitly named synthetic parameter fixture")
        elif dict(self.ancestors) != dict(ANCESTORS):
            raise ValueError("Formal research retains exactly the four original ancestors")

    @property
    def namespace(self):
        return NAMESPACE + ("/integration-v2" if self.integration else "")

    @property
    def sizes(self):
        return ({"TRAIN": 4, "TRAIN_STATIC": 4, "CAL": 2, "prefix": 1, "future": 2, "static_draw": 2}
                if self.integration else
                {"TRAIN": 32, "TRAIN_STATIC": 32, "CAL": 16, "prefix": 4, "future": 4, "static_draw": 4})

    def _shuffle(self, block, *, role, source, prefix, future):
        order_seed = {"TRAIN": 9700200, "TRAIN_STATIC": 9700201, "CAL": 9700202}[role]
        key = {"order_seed": order_seed, "namespace": self.namespace, "role": role,
               "source": source, "prefix_draw": prefix, "future_draw": future}
        random.Random(int(identity(key), 16)).shuffle(block)
        return block

    def training_branches(self):
        for source, prefix, future in itertools.product(range(self.sizes["TRAIN"]),
                range(self.sizes["prefix"]), range(self.sizes["future"])):
            block = [StudyCase(self.namespace, "TRAIN", "TRAIN_BRANCH", source, label, pin,
                      prefix, future, choice, ("shared",) + suffix)
                     for (label, pin), (choice, suffix) in itertools.product(self.ancestors, enumerate(SUFFIXES))]
            yield from self._shuffle(block, role="TRAIN", source=source, prefix=prefix, future=future)

    def static_selection(self):
        for source, draw in itertools.product(range(self.sizes["TRAIN_STATIC"]), range(self.sizes["static_draw"])):
            block = [StudyCase(self.namespace, "TRAIN_STATIC", "TRAIN_STATIC", source, label, pin,
                      draw, draw, choice, schedule)
                     for (label, pin), (choice, schedule) in itertools.product(self.ancestors, enumerate(static_schedules()))]
            yield from self._shuffle(block, role="TRAIN_STATIC", source=source, prefix=draw, future=draw)

    def calibration(self, frozen_static_choices):
        if set(frozen_static_choices) != {name for name, _ in self.ancestors}:
            raise ValueError("Every ancestor needs its already frozen global static choice")
        schedules = static_schedules()
        if any(type(i) is not int or not 0 <= i < len(schedules) for i in frozen_static_choices.values()):
            raise ValueError("Global static choice is outside the complete candidate set")
        for source, prefix, future in itertools.product(range(self.sizes["CAL"]),
                range(self.sizes["prefix"]), range(self.sizes["future"])):
            block = []
            for label, pin in self.ancestors:
                block.extend(StudyCase(self.namespace, "CAL", "CAL_BRANCH", source, label, pin,
                             prefix, future, choice, ("shared",) + suffix) for choice, suffix in enumerate(SUFFIXES))
                block.append(StudyCase(self.namespace, "CAL", "CAL_STOP0", source, label, pin,
                             prefix, future, 0, ("stop",)))
                selected = frozen_static_choices[label]
                block.append(StudyCase(self.namespace, "CAL", "CAL_STRONG_FIXED", source, label, pin,
                             prefix, future, selected, schedules[selected]))
            yield from self._shuffle(block, role="CAL", source=source, prefix=prefix, future=future)

    def declaration(self):
        size = self.sizes; models = len(self.ancestors)
        counts = {"TRAIN_BRANCH": models * size["TRAIN"] * size["prefix"] * size["future"] * 5,
                  "TRAIN_STATIC": models * size["TRAIN_STATIC"] * size["static_draw"] * len(static_schedules()),
                  "CAL_BRANCH": models * size["CAL"] * size["prefix"] * size["future"] * 5,
                  "CAL_GLOBAL": models * size["CAL"] * size["prefix"] * size["future"] * 2}
        return {"schema": "hepta.sampled-innovation.headroom-population.v3", "namespace": self.namespace,
                "ancestors": dict(self.ancestors), "integration_only": self.integration, "sizes": size,
                "episodes": counts, "total_episodes": sum(counts.values()),
                "successful_media_files_upper_bound": 4 * sum(counts.values()),
                "complete_static_schedules": static_schedules(), "source_cv_folds": 4,
                "source_cv_assignment": "source_id_mod_4; grouping_metadata_only",
                "source_ids_namespaces_and_seeds_are_features": False}
