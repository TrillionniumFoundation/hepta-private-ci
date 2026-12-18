"""Label-free current-node observations; no evaluation file is opened here."""
import hashlib

import numpy as np


def array_sha(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def finite(value, shape):
    if value.dtype != np.float32 or value.shape != shape or not np.isfinite(value).all():
        raise ValueError("Finite original whole-batch float32 observations required")


class Observations:
    def __init__(self, encoder, generation, config):
        self.encoder, self.generation, self.config = encoder, generation, config
        self.index = encoder.json("POLICY_INPUT_INDEX.json")
        if [r["path_id"] for r in self.index] != ["cohort_" + str(i).zfill(3) for i in range(12)]:
            raise ValueError("All twelve opaque cohort identities are required")
        columns = {"path_id", "input_file", "input_file_sha256", "context_sha256", "initial_noise_sha256"}
        if any(set(row) != columns for row in self.index):
            raise ValueError("Policy index must not contain seed or condition labels")
        self.loaded, self.states, self.metadata = {}, {}, {}

    def cohort(self, identity):
        if identity not in self.loaded:
            row = next(r for r in self.index if r["path_id"] == identity)
            name = "policy_inputs/" + identity + ".npz"
            if row["input_file"] != name or self.encoder.entries[name]["sha256"] != row["input_file_sha256"]:
                raise ValueError("The opaque input path binding differs")
            values = self.encoder.arrays(name)
            if set(values) != {"context_c", "initial_noise_z"}:
                raise ValueError("Only current context and initial noise may enter policy")
            c, z = values["context_c"], values["initial_noise_z"]
            finite(c, (8, 1, 768))
            finite(z, (8, 1, 768))
            if array_sha(c) != row["context_sha256"] or array_sha(z) != row["initial_noise_sha256"]:
                raise ValueError("Context/noise array identity differs")
            self.loaded[identity] = (c, z, row)
        return self.loaded[identity]

    def state(self, identity, node):
        if type(node) is not int or node not in (0, 1, 7):
            raise ValueError("Only a requested current node is admitted")
        key = (identity, node)
        if key not in self.states:
            c, z, row = self.cohort(identity)
            prefix = "policy_observations/" + identity + "/node" + str(node)
            meta = self.generation.json(prefix + ".json")
            arrays = self.generation.arrays(prefix + ".npz")
            if set(arrays) != {"state_x"}:
                raise ValueError("A single current state is required")
            x = arrays["state_x"]
            finite(x, (8, 1, 768))
            required = {
                "schema": "muni-new8-current-node-observation-v1", "path_id": identity,
                "snapshot_revision": {0: 0, 1: 1, 7: 2}[node], "node": node,
                "u": self.config["node_u"][str(node)], "shared_owner_begin_commit_executed": False,
                "snapshot_can_restore_spendable_owner_budget": False,
                "state_sha256": array_sha(x),
                "state_file_sha256": self.generation.entries[prefix + ".npz"]["sha256"],
                "prefix_entered_batch_nfe": 2*node, "prefix_completed_batch_nfe": 2*node,
                "total_path_cap": 16, "remaining_path_cap": 16-2*node,
                "terminal_reserve": 2, "remaining_control_decisions": {0: 3, 1: 2, 7: 1}[node],
                "effective_eta_supplied_by_policy_state": True,
            }
            if any(meta.get(k) != v for k, v in required.items()):
                raise ValueError("Current observation cost, clock or binding differs")
            if set(meta) != set(required) | {"binding", "master_trace_ranges"}:
                raise ValueError("Unexpected current-node metadata fields")
            binding = meta["binding"]
            wanted = {**self.config["sampler_binding"], "path_id": identity,
                      "context_sha256": row["context_sha256"],
                      "initial_noise_sha256": row["initial_noise_sha256"],
                      "policy_input_file_sha256": row["input_file_sha256"],
                      "encoder_manifest_sha256": self.encoder.manifest_sha256,
                      "source_git_blobs": self.config["generation_source_git_blobs"]}
            if any(binding.get(k) != v for k, v in wanted.items()):
                raise ValueError("Frozen generator/context/model-clock provenance differs")
            if node == 0 and array_sha(x) != array_sha(z):
                raise ValueError("The initial state must equal original initial noise")
            ranges = meta["master_trace_ranges"]
            if len(ranges) != node or any(
                    len(r) != 2 or any(type(v) is not int for v in r)
                    or not 0 <= r[0] < r[1] <= 624 or r[1]-r[0] != 2 for r in ranges):
                raise ValueError("Exactly the paid prior master fields are required")
            if any(a[1] > b[0] for a, b in zip(ranges, ranges[1:])):
                raise ValueError("Prior field ranges overlap")
            self.states[key], self.metadata[key] = x, meta
        return self.states[key]
