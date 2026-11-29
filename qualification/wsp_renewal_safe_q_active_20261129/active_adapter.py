"""Freeze the executed V2 target/halfspaces while replacing only its solver."""
import hashlib
import numpy as np
import active_projection


def array_hash(array):
    return hashlib.sha256(memoryview(np.ascontiguousarray(array, dtype="<f8"))).hexdigest()


class ActiveCore:
    def __init__(self, gain_core, expected):
        self.core, self.expected = gain_core, expected

    def __getattr__(self, name):
        return getattr(self.core, name)

    def select_target(self, worlds, work, budget):
        selected = self.core.select_target(worlds, work, budget)
        if selected is None:
            raise ValueError("executed V2 target unexpectedly missing; no fallback")
        world = worlds[selected["world"]]
        bound = selected["path_gain_bound"]
        actual = dict(world=selected["world"], world_index=world["world_index"],
            node=selected["node"], target=selected["target"],
            path_gain_bound=dict(numerator=str(bound.numerator), denominator=str(bound.denominator)))
        if actual != self.expected["target"]:
            raise ValueError("executed V2 target identity changed")
        self.core.charge(work, "v2_target_identity_checks")
        return selected

    def constraints(self, worlds, selected, work, budget):
        matrix, rhs, identities, path = self.core.constraints(worlds, selected, work, budget)
        budget()
        if (array_hash(matrix) != self.expected["matrix_sha256"]
                or array_hash(rhs) != self.expected["rhs_sha256"]
                or path != self.expected["path_predecessors"]):
            raise ValueError("executed V2 halfspace bytes or protected path changed")
        self.core.charge(work, "v2_matrix_rhs_identity_checks", 2)
        self.core.charge(work, "v2_matrix_rhs_bytes_hashed", matrix.nbytes + rhs.nbytes)
        return matrix, rhs, identities, path

    def solve_dual(self, matrix, rhs, work, budget):
        return active_projection.solve_dual(matrix, rhs, work, budget)
