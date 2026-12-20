"""Four-combination policies and explicit adoption modes for the v2 study.

The finite gate ordering is conditional on a common source/candidates/panel.
It makes no held-out, trajectory, statistical, native-serving or RSI claim.
"""

import math

from .component_types import GroupQualification, Qualification, digest
from .joint_continual_support import StudyOwner


POLICIES = ("frozen", "sequential", "joint", "enumeration")


def decide(gate, old, anchor, policy, order, p):
    """Choose from cached scores; record the finite set-inclusion witness."""
    if (
        policy not in POLICIES
        or len(gate) != 4
        or len(old) != 4
        or sorted(order) != [0, 1]
        or any(type(i) is not int for i in order)
        or not all(math.isfinite(x) for x in [*gate, *old, anchor])
    ):
        raise ValueError("invalid finite four-combination decision")
    epsilon, tolerance = p["minimum_gate_improvement"], p["old_task_tolerance_nll"]
    if not all(math.isfinite(x) and x > 0 for x in (epsilon, tolerance)):
        raise ValueError("finite positive gate constants required")
    if old[0] > anchor + tolerance:
        raise ValueError("HOLD: source violates the fixed old-task guard")

    def passes(target, source):
        return (
            gate[target] <= gate[source] - epsilon and old[target] <= anchor + tolerance
        )

    acceptable = [0] + [j for j in (1, 2, 3) if passes(j, 0)]
    sequential, current = [], 0
    for cell in order:
        target = current | (1 << cell)
        if passes(target, current):
            sequential.append(cell)
            current = target
    masks = dict(
        frozen=0,
        sequential=current,
        joint=3 if passes(3, 0) else 0,
        enumeration=min(acceptable, key=lambda j: (gate[j], j.bit_count(), j)),
    )
    if any(masks[k] not in acceptable for k in POLICIES) or any(
        gate[masks["enumeration"]] > gate[masks[k]] for k in POLICIES
    ):
        raise ValueError("finite gate set-inclusion contract failed")
    mask = masks[policy]
    selected = (
        sequential if policy == "sequential" else [i for i in (0, 1) if mask & (1 << i)]
    )
    mode = (
        "none"
        if not selected
        else "single"
        if len(selected) == 1
        else "ordered_single"
        if policy == "sequential"
        else "atomic_group"
    )
    return dict(
        policy=policy,
        mask=mask,
        selected=selected,
        adoption_mode=mode,
        acceptable_masks=acceptable,
        counterfactual_masks=masks,
        exact_gate_dominance_checked=True,
        tie_break=["gate_nll", "changed_component_count", "mask_integer"],
    )


class StudyOwnerV2(StudyOwner):
    """Reuse real observation admission; never infer atomicity from an arm name."""

    def adopt_selected(self, source, candidate, partitions, evaluation):
        selection = decide(
            evaluation["gate"],
            evaluation["old"]["nll"],
            evaluation["anchor"],
            evaluation["selection_policy"],
            evaluation["order"],
            self.p,
        )
        if evaluation["selection"] != selection:
            raise ValueError(
                "selection or adoption mode differs from the scored policy"
            )
        if evaluation["source_identities"] != [
            c.identity.digest for c in source
        ] or evaluation["candidate_identities"] != [
            c.identity.digest for c in candidate
        ]:
            raise ValueError("scored candidate identities differ")
        snapshot = self.owner.population_snapshot()
        if evaluation["source_population_digest"] != snapshot["digest"]:
            raise ValueError("scored population snapshot is stale")
        versions = {row["cell_id"]: row for row in snapshot["versions"]}
        if any(
            versions[partitions[i].cell_id]["identity"] != source[i].identity.digest
            for i in (0, 1)
        ):
            raise ValueError("the scored source pair is stale")
        selected, mode = selection["selected"], selection["adoption_mode"]
        before = {
            tuple(row)
            for row in self.owner.db.execute(
                "SELECT partition,request FROM population_consumed"
            )
        }
        required = set()
        for i in selected:
            required.update(
                self.owner._population.observations(
                    partitions[i].cell_id,
                    source[i].identity,
                    versions[partitions[i].cell_id]["logical_epoch"],
                )
            )
        receipts = []
        if mode == "atomic_group":
            qualification = GroupQualification(
                snapshot["digest"],
                tuple(
                    sorted(
                        (
                            partitions[i].digest,
                            source[i].identity.digest,
                            candidate[i].identity.digest,
                        )
                        for i in selected
                    )
                ),
                digest(evaluation),
            )
            self.owner.qualify_group = lambda value: value == qualification
            receipts.append(
                self.owner.adopt_group(
                    tuple((partitions[i], candidate[i]) for i in selected),
                    qualification,
                )
            )
        elif mode in ("single", "ordered_single"):
            for i in selected:
                qualification = Qualification(
                    source[i].identity.digest,
                    candidate[i].identity.digest,
                    digest(evaluation),
                )
                self.owner.qualify = lambda value: value == qualification
                receipts.append(
                    self.owner.adopt(partitions[i], candidate[i], qualification)
                )
        elif mode != "none":
            raise ValueError("unknown adoption mode")
        after = {
            tuple(row)
            for row in self.owner.db.execute(
                "SELECT partition,request FROM population_consumed"
            )
        }
        if not before <= after or after - before != required:
            raise ValueError("adoption consumption differs from committed observations")
        return tuple(
            candidate[i] if i in selected else source[i] for i in (0, 1)
        ), dict(
            mode=mode,
            receipts=receipts,
            consumed=len(after - before),
            consumed_keys=[list(row) for row in sorted(after - before)],
            source_population_digest=snapshot["digest"],
            result_population_digest=self.owner.population_snapshot()["digest"],
        )
