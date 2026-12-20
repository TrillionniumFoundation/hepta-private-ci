"""Predeclared paired confirmation summaries; raw MSE inference is descriptive.

Input families within a seed share a latent task law. They are weighted equally
inside that seed, never counted as independent replications. No bounded-loss
confidence bound or significance claim is computed for the unbounded MSE.
"""

from dataclasses import dataclass
import math


ARMS = ("parent", "generation1", "generation2", "ordinary_search")


@dataclass(frozen=True)
class ConfirmationDesign:
    seeds: tuple
    families: tuple
    residuals: tuple
    arm_programs: tuple
    primary_arm: str
    inner_mac_cap: int

    def record(self):
        programs = dict(self.arm_programs)
        return dict(
            schema="hepta.finite-improvement-confirmation-design.v1",
            primary_comparison=dict(
                candidate_arm=self.primary_arm,
                candidate_program_digest=programs[self.primary_arm],
                reference_arm="parent",
                reference_program_digest=programs["parent"],
                selection_source="meta_validation",
                frozen_before_confirmation=True,
            ),
            arm_programs=programs,
            confirmation_seeds=list(self.seeds),
            confirmation_families=list(self.families),
            residual_by_seed=list(zip(self.seeds, self.residuals)),
            sampling_unit="seed",
            family_weighting="equal_within_seed",
            seed_weighting="equal",
            inner_mac_cap=self.inner_mac_cap,
            metric="raw_observed_mse_on_B",
            inference="descriptive_only_unbounded_mse",
            other_arm_comparisons="descriptive_controls_not_posthoc_selection",
        )


def freeze_confirmation_design(plan, arms, promoted_program_digest):
    """Bind the actual validation-selected program before confirmation exists."""
    seeds, families = (
        tuple(plan["confirmation_seeds"]),
        tuple(plan["confirmation_families"]),
    )
    residuals = tuple(plan["confirmation_residuals"])
    if (
        not 1 <= len(seeds) <= 8
        or any(type(seed) is not int or seed < 0 for seed in seeds)
        or len(set(seeds)) != len(seeds)
        or not families
        or any(type(family) is not str or not family for family in families)
        or len(set(families)) != len(families)
        or not residuals
        or any(
            type(value) not in (int, float)
            or not math.isfinite(value)
            or not 0 <= value <= 1
            for value in residuals
        )
        or type(plan["inner_mac_cap"]) is not int
        or plan["inner_mac_cap"] <= 0
        or set(arms) != set(ARMS)
    ):
        raise ValueError("complete distinct confirmation design required")
    programs = tuple((arm, arms[arm]["program_digest"]) for arm in ARMS)
    if any(type(pin) is not str or not pin for _, pin in programs):
        raise ValueError("each confirmation arm must bind its program")
    primary = next(
        (arm for arm, pin in programs[:3] if pin == promoted_program_digest), None
    )
    if primary is None:
        raise ValueError("promoted program is absent from the frozen generations")
    return ConfirmationDesign(
        seeds,
        families,
        tuple(residuals[index % len(residuals)] for index in range(len(seeds))),
        programs,
        primary,
        plan["inner_mac_cap"],
    )


def _mean(values):
    return math.fsum(value / len(values) for value in values)


def summarize_confirmation(results, design):
    """Validate paired cases, retain their deltas, then aggregate by seed.

    This checks recorded consistency, not evaluator custody or independence of
    arbitrary external data. The study's source generator defines seed groups.
    """
    programs = dict(design.arm_programs)
    expected = {
        (seed, family): residual
        for seed, residual in zip(design.seeds, design.residuals)
        for family in design.families
    }
    rows, identities, directories = {}, {}, {}
    for row in results:
        try:
            seed, family, fit = row["seed"], row["family"], row["fit"]
            arm, key = fit["label"], (seed, family)
            if (
                type(seed) is not int
                or type(family) is not str
                or key not in expected
                or arm not in programs
                or row["partition"] != "confirmation"
                or row["residual"] != expected[key]
                or fit["program_digest"] != programs[arm]
                or fit["initial_digest"] != row["initial_digest"]
            ):
                raise ValueError("confirmation case or frozen arm differs")
            if (key, arm) in rows:
                raise ValueError("duplicate confirmation seed/family/arm")
            mse, cost = row["metrics"]["B"]["observed_mse"], fit["dense_mac_used"]
            if (
                type(mse) not in (int, float)
                or not math.isfinite(mse)
                or mse < 0
                or type(cost) is not int
                or not 0 <= cost <= design.inner_mac_cap
                or type(fit["selected_digest"]) is not str
                or not fit["selected_digest"]
            ):
                raise ValueError("finite raw MSE and bounded recorded cost required")
            identity = (
                row["directory"],
                row["initial_digest"],
                row["initial_checkpoint_sha256"],
            )
            if any(type(value) is not str or not value for value in identity):
                raise ValueError("confirmation case identity is incomplete")
            if key in identities and identities[key] != identity:
                raise ValueError("paired arms do not share the same initial case")
            if identity[0] in directories and directories[identity[0]] != key:
                raise ValueError("different cases reuse a confirmation directory")
            identities[key], directories[identity[0]] = identity, key
            rows[key, arm] = row
        except (KeyError, TypeError) as exc:
            raise ValueError("incomplete confirmation case record") from exc
    if len(rows) != len(expected) * len(programs):
        raise ValueError("missing confirmation seed/family/arm")

    paired, seed_rows = [], []
    ordinary = dict(
        same_program=programs[design.primary_arm] == programs["ordinary_search"],
        same_candidate_models=True,
        same_case_mse=True,
        same_case_dense_mac=True,
    )
    for seed in design.seeds:
        members = []
        for family in design.families:
            key = seed, family
            old, new, plain = (
                rows[key, arm]
                for arm in ("parent", design.primary_arm, "ordinary_search")
            )
            member = dict(
                seed=seed,
                family=family,
                mse_delta=new["metrics"]["B"]["observed_mse"]
                - old["metrics"]["B"]["observed_mse"],
                saved_dense_mac=old["fit"]["dense_mac_used"]
                - new["fit"]["dense_mac_used"],
            )
            paired.append(member)
            members.append(member)
            ordinary["same_candidate_models"] &= (
                new["fit"]["selected_digest"] == plain["fit"]["selected_digest"]
            )
            ordinary["same_case_mse"] &= (
                new["metrics"]["B"]["observed_mse"]
                == plain["metrics"]["B"]["observed_mse"]
            )
            ordinary["same_case_dense_mac"] &= (
                new["fit"]["dense_mac_used"] == plain["fit"]["dense_mac_used"]
            )
        seed_rows.append(
            dict(
                seed=seed,
                family_count=len(members),
                mean_raw_mse_delta=_mean([r["mse_delta"] for r in members]),
                mean_saved_dense_mac=_mean([r["saved_dense_mac"] for r in members]),
            )
        )
    ordinary["equivalent_on_recorded_confirmation"] = all(ordinary.values())
    return paired, dict(
        schema="hepta.finite-improvement-confirmation-summary.v1",
        status="DESCRIPTIVE_ONLY",
        design=design.record(),
        independent_seed_groups=len(seed_rows),
        paired_family_cases=len(paired),
        seed_aggregates=seed_rows,
        mean_seed_raw_mse_delta=_mean([r["mean_raw_mse_delta"] for r in seed_rows]),
        mean_seed_saved_dense_mac=_mean([r["mean_saved_dense_mac"] for r in seed_rows]),
        ordinary_control=ordinary,
        inferential_claims=False,
        interpretation="negative MSE delta favors the fixed candidate; positive saved MAC favors it; neither establishes a population-level or RSI claim",
    )
