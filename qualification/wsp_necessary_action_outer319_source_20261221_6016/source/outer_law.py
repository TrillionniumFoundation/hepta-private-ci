"""Thin adapter to the unchanged original raw-mass normalization and row kernel."""
from dataclasses import dataclass
from types import MappingProxyType
from catalog_contracts import need, digest_object
from frozen_value_core import prepare_law as original_prepare_law
from frozen_value_core import _row as original_row, TERMINAL

CORE_SHA256 = "b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"


@dataclass(frozen=True)
class PreparedOuterLaw:
    identity: str
    source_identity: str
    name: str
    problem_digest: str
    raw_digest: str
    core: object


class _OnlyStateAction:
    __slots__ = ("state", "action")
    def __init__(self, state, action):
        self.state, self.action = state, action
    def __getitem__(self, state):
        need(state == self.state, "original row reads only its declared action")
        return self.action


def prepare(problem, name, budget):
    need(name in problem.floors and name in problem.world["raw_laws"],
         "law belongs to this fixed floor problem")
    raw = problem.world["raw_laws"][name]
    raw_digest = digest_object(raw)
    source_identity = digest_object({
        "domain": problem.source_domain_digest, "world": problem.world_sha256,
        "case_id": problem.case_id, "law": name, "raw_law": raw_digest,
        "normalization_source": CORE_SHA256})
    need(source_identity == problem.source_law_identities[name],
         "same original law semantics as the completed reference qualification")
    budget.add("raw_law_prepare_intents")
    local = {}
    core = original_prepare_law(raw, problem.world["states"], problem.masks, local)
    need(core["n"] == problem.n, "complete original law state axis")
    budget.add("raw_law_graphs_validated", local["law_graphs_validated"])
    edges = local["all_action_edges_validated"]
    budget.add("raw_law_edges_validated", edges)
    # These are source-derived counts ONLY for a returned original call. A
    # failed in-flight prepare has unknown internal completed work, not zero.
    budget.add("raw_word_conversions_derived_from_completed_laws", 1 + 7 * problem.n + 2 * edges)
    budget.add("raw_mass_additions_derived_from_completed_laws", edges)
    budget.add("normalization_divisions_derived_from_completed_laws", edges)
    for state in range(problem.n):
        budget.check()
        for reward in core["rewards"][state]:
            budget.add("stored_normalized_fraction_checks")
            budget.fraction(reward, "stored terminal reward")
        for row in core["edges"][state]:
            if row is not None:
                for probability, child, fee in row:
                    budget.add("stored_normalized_fraction_checks", 2)
                    budget.fraction(probability, "normalized original probability")
                    budget.fraction(fee, "stored original fee")
                    budget.add("normalized_nonnegative_checks", 2)
                    need(probability >= 0 and fee >= 0 and state < child < problem.n,
                         "fixed nonnegative strict DAG")
    identity = digest_object({"problem_digest": problem.digest,
                              "source_law_identity": source_identity,
                              "normalization_source": CORE_SHA256})
    budget.add("raw_law_prepare_completed")
    return PreparedOuterLaw(identity, source_identity, name, problem.digest,
                            raw_digest, MappingProxyType(core))


def backup(law, state, action, upper, budget):
    need(type(state) is int and 0 <= state < law.core["n"] and
         type(action) is int and 0 <= action < 6 and
         law.core["masks"][state][action] and len(upper) == law.core["n"],
         "one legal original backup with a complete allocated axis")
    edge_count = 0
    if action not in TERMINAL:
        row = law.core["edges"][state][action]
        edge_count = len(row)
        for probability, child, fee in row:
            # This also rejects an unprocessed successor even when its mass is
            # zero; no undefined 0*None or invented ancestor value is admitted.
            budget.fraction(upper[child], "completed strictly later successor")
    budget.add("outer_backup_intents")
    budget.add("backup_edge_terms_intended", edge_count)
    value = original_row(law.core, _OnlyStateAction(state, action), state, upper)
    budget.fraction(value, "completed original necessary-outer backup")
    budget.add("outer_backups_completed")
    budget.add("backup_edge_terms_completed", edge_count)
    budget.add("backup_subtractions_derived_from_completed_rows", edge_count)
    budget.add("backup_multiplications_derived_from_completed_rows", edge_count)
    budget.add("backup_additions_derived_from_completed_rows", edge_count)
    return value
