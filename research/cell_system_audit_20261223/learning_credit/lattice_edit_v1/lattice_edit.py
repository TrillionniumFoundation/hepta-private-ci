"""Fixed two-parameter Q24 stencil after a stalled frozen trace proposal.

Numeric replay only. This rule has no production parameter-write authority.
"""

from dataclasses import asdict, dataclass

from finite_edit import propose, select
from memoized_edit import assess_cached, validate_episode
from native_client import Q, require


STENCIL = tuple((axis, sign * radius)
                for radius in (1, 2) for axis in (0, 1) for sign in (1, -1))


class StencilBudgetExceeded(ValueError):
    """The declared neighborhood is incomplete; no selection is returned."""


@dataclass(frozen=True)
class Candidate:
    ordinal: int
    axis: int
    offset: int
    theta: tuple
    admissible: bool
    context: str
    parent_version: str


def candidates(episode):
    validate_episode(episode)
    rows = []
    for ordinal, (axis, offset) in enumerate(STENCIL):
        theta = tuple(value + (offset if index == axis else 0)
                      for index, value in enumerate(episode.theta))
        rows.append(Candidate(ordinal, axis, offset, theta,
                              all(abs(value) <= Q for value in theta),
                              episode.binding, episode.version))
    return tuple(rows)


def run_policy(cache, episode, policy, *, stencil_budget=8):
    """Return the old choice, or a complete bounded actual-replay fallback.

All candidates derive from the same baseline. An exception returns no choice,
including after a partial native replay. Cache/Kernel keep its original trace.
The stencil budget counts legal candidate lookups, not elapsed time or MACs.
"""
    validate_episode(episode)
    require(policy in ("full", "diagonal"), "fixed trace policy")
    require(type(stencil_budget) is int and 0 <= stencil_budget <= len(STENCIL),
            "bounded legal-stencil lookup budget")
    baseline = cache.evaluate(episode, episode.theta, "baseline", policy + "/baseline")
    residual = baseline["final"][1] - episode.target
    view = baseline["final"][4:6] if policy == "full" else (0, baseline["final"][7])
    proposals = propose(episode, residual, view, policy)
    evaluated = tuple(assess_cached(cache, episode, item, baseline) for item in proposals)
    old_choice = select(episode, baseline, evaluated)
    common = dict(context=episode.binding, parent_version=episode.version,
                  baseline=baseline, trace_candidates=evaluated,
                  original_selection=old_choice, production_commit=False)
    if old_choice["accepted"]:
        return dict(common, stage="trace", selection=old_choice,
                    stencil=(), stencil_evaluations=0,
                    neighborhood_conclusion="not_evaluated")
    if baseline["loss_numerator"] == 0:
        return dict(common, stage="zero_loss", selection=old_choice,
                    stencil=(), stencil_evaluations=0,
                    neighborhood_conclusion="nonnegative_loss_lower_bound")
    proposed = candidates(episode)
    admissible_count = sum(item.admissible for item in proposed)
    if stencil_budget < admissible_count:
        raise StencilBudgetExceeded("insufficient complete-stencil budget; no selection")
    rows = []
    for item in proposed:
        if not item.admissible:
            rows.append(dict(candidate=asdict(item), status="outside_parameter_domain",
                             evaluation=None))
            continue
        value = cache.evaluate(episode, item.theta, "candidate",
                               f"{policy}/stencil/{item.ordinal}")
        require(value["context"] == item.context
                and value["parent_version"] == item.parent_version
                and value["theta"] == item.theta, "actual stencil result binding")
        rows.append(dict(candidate=asdict(item), status="evaluated", evaluation=value))
    chosen = next((row for row in rows if row["evaluation"] is not None
                   and row["evaluation"]["loss_numerator"] < baseline["loss_numerator"]), None)
    value = baseline if chosen is None else chosen["evaluation"]
    choice = dict(accepted=chosen is not None,
                  selected_index=None if chosen is None else chosen["candidate"]["ordinal"],
                  theta=value["theta"], loss_numerator=value["loss_numerator"],
                  parent_version=episode.version, context=episode.binding,
                  production_commit=False)
    return dict(common, stage="stencil", selection=choice, stencil=tuple(rows),
                stencil_evaluations=admissible_count,
                neighborhood_conclusion=("strict_declared_neighbor_descent" if chosen is not None
                                         else "no_declared_neighbor_descent"))
