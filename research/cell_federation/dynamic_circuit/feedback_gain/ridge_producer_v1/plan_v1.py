"""Immutable caller plan; its digest and derived key are not authority."""
from dataclasses import dataclass
from pathlib import Path

from research.cell_federation.memory_router_adapter.io_bound import write_new
from research.cell_federation.memory_router_adapter.records import AuthorityKey
from ..online_head_owner.records_v1 import Model, Snapshot
from .codec_v1 import (
    PROFILE, QUERY_BYTES, SOURCE_WORDS, decoded, source_recipe_digest, digest,
    encoded, is_digest, require, words)


@dataclass(frozen=True)
class Plan:
    snapshot: Snapshot
    epoch_id: str
    observation_id: str
    objective_digest: str
    target_projection_digest: str

    def __post_init__(self):
        require(type(self.snapshot) is Snapshot and not self.snapshot.poisoned
                and self.snapshot.active is not None and self.snapshot.pending is None,
                "ridge_original_live_snapshot")
        require(type(self.model) is Model and words(self.model.artifact) == SOURCE_WORDS,
                "ridge_registered_complete_source")
        require(all(is_digest(value) and value != "0"*64 for value in (
            self.epoch_id, self.observation_id, self.objective_digest,
            self.target_projection_digest)), "ridge_plan_nonzero_bindings")

    @property
    def model(self):
        return self.snapshot.active.gain.model

    def request(self, directory, execution, build_identity):
        directory = Path(directory)
        require(directory.is_absolute(), "ridge_absolute_operation_directory")
        require(type(execution) is str and 1 <= len(execution) <= 96
                and execution not in (".", "..")
                and all(char in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-"
                        for char in execution), "ridge_execution_id")
        endpoint = self.model.endpoint(QUERY_BYTES)
        result = dict(schema="hepta.memory-ridge.producer.request.v1",
            execution_id=execution, profile_sha256=digest(PROFILE),
            source=endpoint.wire(directory/"source.artifact.bin", directory/"source.manifest.json"),
            source_selected_path=str(directory/"source.selected.raw"),
            source_model_identity=self.model.identity,
            expected_frontier=self.snapshot.frontier, producer_build_identity=build_identity,
            epoch_id=self.epoch_id, observation_id=self.observation_id,
            objective_digest=self.objective_digest,
            target_projection_digest=self.target_projection_digest)
        result["candidate_source_recipe"] = source_recipe_digest(result, digest(self.model.artifact))
        return result

    def authority_keys(self, build_identity):
        selected = decoded(self.model.selected_json)
        recipe = recipe_scope(self.model, producer_build_identity=build_identity,
            epoch_id=self.epoch_id, observation_id=self.observation_id,
            objective_digest=self.objective_digest,
            target_projection_digest=self.target_projection_digest)
        source = self.model.endpoint(QUERY_BYTES).authority_key(build_identity)
        candidate = AuthorityKey(recipe, selected["runtime_digest"],
            selected["device_digest"], build_identity)
        return source, candidate


def recipe_scope(model, *, producer_build_identity, epoch_id, observation_id,
                 objective_digest, target_projection_digest):
    """Name a predeclarable recipe, without an owner observation or a grant.

    A caller may explicitly admit this scope before entering the owner. The
    actual frontier is later bound by Request/PRELABEL/observation/receipt and
    the original Snapshot comparison; it is not claimed by this recipe.
    """
    require(type(model) is Model and words(model.artifact) == SOURCE_WORDS,
            "ridge_recipe_original_model")
    request = dict(source_model_identity=model.identity,
        producer_build_identity=producer_build_identity, epoch_id=epoch_id,
        observation_id=observation_id, objective_digest=objective_digest,
        target_projection_digest=target_projection_digest,
        source=dict(selected=decoded(model.selected_json), query_bytes=list(QUERY_BYTES)))
    return source_recipe_digest(request, digest(model.artifact))


def prepare(plan, directory, execution, build_identity):
    request = plan.request(directory, execution, build_identity)
    write_new(directory/"source.artifact.bin", plan.model.artifact, len(plan.model.artifact))
    write_new(directory/"source.manifest.json", plan.model.manifest, 32768)
    write_new(directory/"source.selected.raw", plan.model.selected_json, 16384)
    write_new(directory/"source.query.bin", QUERY_BYTES, 16)
    raw = encoded(request)+b"\n"
    write_new(directory/"REQUEST.json", raw, 65536)
    return raw, request
