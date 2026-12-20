"""Use the existing owner registry, policy, qualification and pinned sessions."""

import json

from hepta_cells.component_types import Budget, CellError, Partition, digest
from hepta_cells.deterministic import NumericAlgorithm
from hepta_cells.population import LINEAGES, CellSpec, PopulationPlan

BUDGET = Budget(
    max_work_units=1000000,
    max_input_bytes=262144,
    max_output_bytes=262144,
    max_elapsed_ms=60000,
)
TOTAL = 100000000
PRINCIPAL, AGENT = "principal:calibrated-profile", "agent:calibrated-profile"


def partition(name, run="training"):
    return Partition(PRINCIPAL, AGENT, name, run)


def scaffold(p):
    return {
        lineage.lower(): NumericAlgorithm(
            "dot", digest(["calibrated-owner-scaffold-v1", lineage])
        )
        for lineage in LINEAGES
        if lineage != p["lineage"]
    }


def plan(p, source, rule, evaluation, observations):
    cells, specs = scaffold(p), []
    cells[p["cell_id"]] = source
    for lineage in LINEAGES:
        plastic = lineage == p["lineage"]
        name = p["cell_id"] if plastic else lineage.lower()
        specs.append(
            CellSpec(
                name,
                lineage,
                "shared_semantic" if plastic else "deterministic",
                "shared_head" if plastic else "numerical",
                cells[name].identity.digest,
                "independent-binary-profile-admission"
                if plastic
                else "frozen-scaffold",
                trainable="heads" if plastic else "frozen",
                update_rule=rule if plastic else None,
                evaluation_profile=evaluation if plastic else None,
                min_observations=observations if plastic else 1,
                budget=BUDGET,
                total_work_units=TOTAL,
            )
        )
    return PopulationPlan(PRINCIPAL, AGENT, tuple(specs), max_plastic_cells=1), cells


def loader(p, models):
    fixed = scaffold(p)
    by_identity = {model.identity.digest: model for model in models.values()}

    def load(part, binding):
        if part.cell_id != p["cell_id"]:
            return fixed[part.cell_id]
        try:
            return by_identity[binding["identity_digest"]]
        except KeyError as error:
            raise CellError(
                "the exact retained alpha/source combination is unavailable"
            ) from error

    return load


def state_image(owner):
    result = {}
    for table in (
        "cells",
        "population_current",
        "population_partitions",
        "population_consumed",
    ):
        rows = [dict(row) for row in owner.db.execute("SELECT * FROM " + table)]
        result[table] = sorted(rows, key=lambda row: json.dumps(row, sort_keys=True))
    return result
