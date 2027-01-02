"""Exact conditional-future rebase proposals; no owner, signature or adoption access."""

from dataclasses import dataclass

from .arbitrary_prior import ArbitraryPriorStoppingField, LoadedArbitraryPriorHead
from .arbitrary_solver import ConstructionLimits
from .field import canonical, identity, integer, rational, strict_json, unpack


@dataclass(frozen=True)
class ExactRebaseProposal:
    """Untrusted portable mathematical evidence, not an owner-issued capability."""

    new_head: bytes
    statement: bytes


def _reachable(document, start):
    integer(start, 0, len(document["state_indices"]) - 1)
    seen, pending = set(), [start]
    while pending:
        state = pending.pop()
        if state in seen:
            continue
        seen.add(state)
        children = document["children"][state]
        if children is not None:
            for child in children:
                integer(child, 0, len(document["state_indices"]) - 1)
                if child not in seen:
                    pending.append(child)
    return seen


def _statement(old_payload, old, current_state, new_payload, new):
    integer(current_state, 0, len(old["state_indices"]) - 1)
    old_task, new_task = old["task"], new["task"]
    prior = rational(unpack(old["beliefs"][current_state]))
    if unpack(new_task["initial_belief"]) != prior:
        raise ValueError("new prior is not the exact current posterior")
    for name in ("emission_correct", "observation_cost"):
        if old_task[name] != new_task[name]:
            raise ValueError("rebase must preserve the observation law and cost")
    initial = new["initial_state"]
    if new["state_indices"][initial] != 0:
        raise ValueError("new initial orbit index must be zero")
    shift = old["state_indices"][current_state]
    old_prior = unpack(old_task["initial_belief"])
    p = unpack(old_task["emission_correct"])
    if old_prior in (0, 1):
        if prior != old_prior:
            raise ValueError("certain posterior changed")
    elif prior / (1 - prior) != old_prior / (1 - old_prior) * (p / (1 - p)) ** shift:
        raise ValueError("posterior odds do not satisfy the exact orbit shift")

    old_reachable = _reachable(old, current_state)
    new_reachable = _reachable(new, initial)
    new_by_index = {index: state for state, index in enumerate(new["state_indices"])}
    if len(new_by_index) != len(new["state_indices"]):
        raise ValueError("new orbit indices are not unique")
    mapping = {}
    for state in sorted(old_reachable):
        shifted = old["state_indices"][state] - shift
        if shifted not in new_by_index:
            raise ValueError("a reachable old row is missing from the new head")
        mapping[state] = new_by_index[shifted]
    if mapping[current_state] != initial or set(mapping.values()) != new_reachable:
        raise ValueError("reachable state correspondence is not onto")
    if len(mapping) != len(new_reachable):
        raise ValueError("reachable state correspondence is not one-to-one")

    rows, edges = [], 0
    for old_state, new_state in sorted(mapping.items()):
        for name in ("beliefs", "positive_observation", "values", "expected_steps",
                     "success_probability", "actions"):
            if old[name][old_state] != new[name][new_state]:
                raise ValueError("reachable state differs in " + name)
        if old["linear_head"]["weights"][old_state] != new["linear_head"]["weights"][new_state]:
            raise ValueError("reachable action Q values differ")
        old_children, new_children = old["children"][old_state], new["children"][new_state]
        if old_children is None:
            if new_children is not None:
                raise ValueError("terminal row gained an observation transition")
        elif new_children != [mapping[child] for child in old_children]:
            raise ValueError("negative/positive observation edges do not commute")
        else:
            edges += len(old_children)
        rows.append(dict(old_state=old_state, new_state=new_state,
                         old_orbit_index=old["state_indices"][old_state],
                         new_orbit_index=new["state_indices"][new_state]))

    return dict(
        schema="hepta.hcsn.arbitrary-prior-rebase-proposal.v1",
        old_artifact_identity=identity(old_payload), new_artifact_identity=identity(new_payload),
        old_task_identity=old["task_identity"], new_task_identity=new["task_identity"],
        task_identity_equal=old["task_identity"] == new["task_identity"],
        old_current_state=current_state, new_initial_state=initial,
        old_current_orbit_index=shift,
        orbit_relation="new_j = old_k - old_current_k",
        orbit_index_semantics="net positive minus negative symbols, not observation count",
        prior=new_task["initial_belief"], emission_correct=new_task["emission_correct"],
        observation_cost=new_task["observation_cost"], correspondence=rows,
        checked_reachable_states=len(rows), checked_symbol_edges=edges,
        equivalence="conditional future Q/V/T/success under the unchanged supplied law and cost",
        current_state_membership_only=True, owner_currentness_verified=False,
        owner_migration_executed=False, signature_issued=False, adoption_authorized=False,
        objective_class_authorized=False, native_profile_qualified=False,
        owner_must_preserve=["actual observation count", "already incurred cost",
                            "original absolute deadline", "source and current epoch/fence"],
        cost_scope="future observations only; no accumulated cost or elapsed time is reset",
        authority_scope="mathematical proposal only; even equal task identities grant no authority",
    )


def propose_exact_rebase(old_payload, current_state, limits=None):
    """Recompile the current posterior's orbit and check its complete reachable future."""
    loaded = LoadedArbitraryPriorHead(old_payload)
    old = strict_json(loaded.payload)
    integer(current_state, 0, len(old["state_indices"]) - 1)
    prior = rational(unpack(old["beliefs"][current_state]))
    if limits is None:
        limits = ConstructionLimits(**old["limits"])
    if type(limits) is not ConstructionLimits:
        raise ValueError("validated ConstructionLimits required")
    new_model = ArbitraryPriorStoppingField(
        prior, unpack(old["task"]["emission_correct"]),
        unpack(old["task"]["observation_cost"]), limits)
    new_payload = new_model.dumps()
    statement = _statement(old_payload, old, current_state, new_payload, new_model.document())
    return ExactRebaseProposal(new_payload, canonical(statement))


def verify_exact_rebase(old_payload, current_state, new_payload, statement):
    """Reopen both canonical heads and verify only mathematical correspondence."""
    old_loaded = LoadedArbitraryPriorHead(old_payload)
    old = strict_json(old_loaded.payload)
    integer(current_state, 0, len(old["state_indices"]) - 1)
    new_loaded = LoadedArbitraryPriorHead(new_payload)
    new = strict_json(new_loaded.payload)
    supplied = strict_json(statement)
    expected = _statement(old_payload, old, current_state, new_payload, new)
    if supplied != expected or canonical(expected) != statement:
        raise ValueError("rebase statement differs from the exact artifacts and current row")
    return True
