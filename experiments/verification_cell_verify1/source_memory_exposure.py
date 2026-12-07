"""Explicit prior-source exposure; neither labels nor independence claims."""

import json
from pathlib import Path

from .model_protocol import digest


def read_registry(path):
    registry = json.loads(Path(path).read_text())
    if (registry["schema"] != "hepta.prior-public-source-registry.v1"
            or registry["task_ids"] != sorted(set(registry["task_ids"]))
            or registry["task_ids_sha256"] != digest(registry["task_ids"])
            or any(type(value) is not str or len(value) != 64
                   or any(character not in "0123456789abcdef" for character in value)
                   for value in registry["task_ids"])):
        raise ValueError("frozen exact prior public-source identity registry required")
    return registry


def exposure_record(groups, registry):
    prior = set(registry["task_ids"])
    populations = {}
    for group in groups:
        populations.setdefault(group["population"], set()).update(case["task_id"] for case in group["cases"])
    rows = {population: dict(unique_public_programs=len(identities),
            previously_exposed_task_ids=sorted(identities & prior),
            previously_exposed_public_programs=len(identities & prior),
            public_programs_absent_from_registry=len(identities-prior))
            for population, identities in populations.items()}
    return dict(schema="hepta.source-memory-exposure-check.v1", prior_task_ids_sha256=registry["task_ids_sha256"],
        populations=rows, registry_scope=registry["scope"], prior_observations_loaded=0,
        new_population_sources_disjoint=all(row["previously_exposed_public_programs"] == 0
            for population, row in rows.items() if population != "declared_edges"),
        exposed_edges_are_not_new_samples=True, statistical_independence_claim=False)
