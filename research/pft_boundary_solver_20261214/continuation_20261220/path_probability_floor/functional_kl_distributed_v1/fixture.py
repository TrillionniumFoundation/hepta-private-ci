"""Fixed algebraic fixtures; building them is reserved for registered execution.

No RNG, samples, model download, forward pass or trained reference update.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.linalg import block_diag

from contracts import (array_identity, file_digest, make_shared, readonly,
                       shard_descriptor)


@dataclass(frozen=True)
class Fixture:
    shared: object
    hidden: np.ndarray
    calibration: np.ndarray
    protection: np.ndarray
    metric: np.ndarray
    parent_head: np.ndarray
    metric_blocks: tuple

    @property
    def joint(self):
        return np.vstack((self.hidden, self.calibration))

    def owner_arrays(self, index):
        begin, end = self.shared.identity["owners"][index]["feature_columns"]
        return (self.hidden[:, begin:end], self.calibration[:, begin:end],
                self.protection[:, begin:end], self.metric_blocks[index])


def build_fixture(protocol, *, fullrank_control=False):
    """Create the protocol's one registered fixture or its geometry-only variant."""
    definition = protocol["fixture"]
    root = Path(__file__).resolve().parent
    nodes = np.array(definition["node_numerators"], dtype=float) / definition["node_denominator"]
    h = np.vstack([nodes ** degree for degree in definition["target_degrees"]])
    p = np.vstack([nodes ** degree for degree in definition["protection_degrees"]])
    if fullrank_control:
        r = np.vstack([nodes ** degree for degree in definition["fullrank_control_calibration_degrees"]])
        row_ids = ["polynomial-degree-4", "polynomial-degree-5", "polynomial-degree-6"]
    else:
        r = np.vstack((nodes ** 4, nodes ** 5, nodes ** 2 + nodes ** 4))
        row_ids = ["polynomial-degree-4", "polynomial-degree-5", "polynomial-degree-2-plus-4"]
    factors = [np.array(value, dtype=float) for value in definition["block_cholesky"]]
    blocks = tuple(readonly(value @ value.T) for value in factors)
    q = block_diag(*blocks)
    head = np.array([[(((i + 2) * (v + 3)) % 11 - 5) / 16.
                      for v in range(definition["vocabulary_size"])] for i in range(len(nodes))])
    z, zc = h @ head, r @ head
    registry = []
    start = 0
    for index, width in enumerate(definition["owner_widths"]):
        end = start + width
        registry.append(shard_descriptor("owner-" + str(index), start, h[:, start:end],
                        r[:, start:end], p[:, start:end], blocks[index]))
        start = end
    if start != len(nodes):
        raise ValueError("fixed owner partition does not cover fixture")
    shared = make_shared(
        z, zc, definition["targets"], definition["writable"], registry,
        kappa=definition["kappa"], rho=definition["rho"],
        parent_model_id="synthetic-parent-head:" + array_identity(head)["sha256"],
        feature_basis_id="polynomial-feature-coordinates-nine-nodes-v1",
        vocabulary_id="synthetic-vocabulary-ordered-0-through-6-v1",
        target_row_ids=["polynomial-degree-2", "polynomial-degree-3"],
        calibration_row_ids=row_ids, protection_row_ids=["polynomial-degree-0", "polynomial-degree-1"],
        owner_source_sha256=file_digest(root / "owner.py"),
        coordinator_source_sha256=file_digest(root / "coordinator.py"))
    return Fixture(shared, readonly(h), readonly(r), readonly(p), readonly(q),
                   readonly(head), blocks)


def shared_arguments(fixture):
    """Exact arguments for the fixed negative-admission controls."""
    shared, identity = fixture.shared, fixture.shared.identity
    return {
        "target_logits": shared.target_logits, "calibration_logits": shared.calibration_logits,
        "targets": shared.targets, "writable": shared.writable, "owners": identity["owners"],
        "kappa": shared.kappa, "rho": shared.rho,
        "parent_model_id": identity["parent_model_id"], "feature_basis_id": identity["feature_basis_id"],
        "vocabulary_id": identity["vocabulary_id"], "target_row_ids": identity["target_row_ids"],
        "calibration_row_ids": identity["calibration_row_ids"], "protection_row_ids": identity["protection_row_ids"],
        "owner_source_sha256": identity["owner_source_sha256"],
        "coordinator_source_sha256": identity["coordinator_source_sha256"]}
