"""Bind generation1 to original ordered T1 and generation2 to original ordered G2."""
from dataclasses import dataclass
import pathlib
from bindings import require, integer, pinned, decode, sha, put_json, unit
from curator_inputs import CuratorInputs, Window, TRAIN, DATA_SOURCE, DESIGN

@dataclass(frozen=True)
class TrainingRole:
    generation: int
    role: str
    curator_result: dict
    role_file: dict
    windows: tuple

    def recheck(self):
        require(type(self.generation) is int and self.generation in (1, 2) and self.role == ("T1" if self.generation == 1 else "G2"),
                "fixed generation-to-training role")
        result = decode(pinned(self.curator_result))
        require(result["schema"] == "hepta.learn.har-curator.result.v1"
                and result["status"] == "DATA_PREPARED_NO_MODEL_EXECUTION"
                and result["source_manifest_sha256"] == DATA_SOURCE and result["design_freeze_sha256"] == DESIGN
                and result["model_calls"] == result["native_calls"] == result["training_runs"] == 0
                and result["outputs"][TRAIN[self.role]] == self.role_file,
                "actual complete original role pin")
        require(pathlib.Path(self.role_file["path"]) ==
                pathlib.Path(self.curator_result["path"]).parent / TRAIN[self.role],
                "exact original curator role location")
        lines = pinned(self.role_file).splitlines(keepends=True)
        require(len(lines) == len(self.windows) == 256, "whole original training population")
        for line, window in zip(lines, self.windows, strict=True):
            row = decode(line)
            require(line.endswith(b"\n") and type(window) is Window
                    and window.original_line_sha256 == sha(line) and window.original == row
                    and list(window.values) == [x for values in row["x_q24"] for x in values]
                    and type(window.target) is int and window.target in (0, 1)
                    and window.target == row["target"], "unaltered original file order and labels")
        require(len({w.original["id"] for w in self.windows}) == 256, "unique source rows")
        return self

def from_curator(curator, generation):
    require(type(curator) is CuratorInputs, "real original curator adapter")
    integer(generation, 1, 2, "exact learning generation")
    role = "T1" if generation == 1 else "G2"
    windows = tuple(curator.rows(role))
    result = TrainingRole(generation, role, dict(curator.result_pin),
                          dict(curator.result["outputs"][TRAIN[role]]), windows)
    return result.recheck()

def role_binding(training):
    require(type(training) is TrainingRole, "original generation-bound role")
    training.recheck()
    return {"schema": "hepta.learn.har.a4-training-role.v2",
            "learning_generation": training.generation, "role": training.role,
            "curator_result": training.curator_result, "whole_role_file": training.role_file,
            "source_rows": 256, "order": "complete original curator JSONL order"}

def window_identity(window):
    value = window.a2()
    return {name: value[name] for name in ("window_id", "source_sha256", "numeric_le_sha256")}

@dataclass(frozen=True)
class TrainingBatch:
    role: TrainingRole
    arm: str
    seed: int
    epoch: int
    batch: int
    schedule: dict
    windows: tuple
    original_indices: tuple

    @property
    def step(self):
        return self.epoch*16+self.batch

    def binding(self):
        self.role.recheck()
        value = decode(pinned(self.schedule, 65536))
        require(value["schema"] == "hepta.learn.har.schedule.v1" and value["seed"] == self.seed
                and value["numpy_version"] == "2.3.5" and value["bit_generator"] == "PCG64"
                and value["initialization_is_label_independent"] is True
                and value["task_data_reads"] == value["model_forwards"] == 0, "actual fixed schedule")
        require(self.arm in ("hia_local", "reverse_mode", "two_sided", "last_row", "shuffled_credit"),
                "original minibatch arms")
        integer(self.epoch, 0, 1 if self.arm == "two_sided" else 3, "fixed epoch")
        integer(self.batch, 0, 15, "fixed batch")
        generation = value["generations"][self.role.generation-1]
        require(generation["generation"] == self.role.generation, "same original generation")
        permutation = generation["permutations"][self.epoch]
        require(type(permutation) is list and all(type(x) is int for x in permutation)
                and sorted(permutation) == list(range(256)), "exact frozen permutation")
        expected = tuple(permutation[16*self.batch:16*(self.batch+1)])
        require(self.original_indices == expected
                and self.windows == tuple(self.role.windows[i] for i in expected),
                "batch is derived from original whole file, never caller-reordered T1/T2")
        return {"schema": "hepta.learn.har.a4-training-batch.v2", "unit": unit(self.arm,self.seed),
                "learning_generation": self.role.generation, "role": self.role.role,
                "curator_result": self.role.curator_result, "whole_role_file": self.role.role_file,
                "schedule": self.schedule, "epoch": self.epoch, "batch": self.batch, "step": self.step,
                "original_indices": list(expected), "ordered_windows": [window_identity(w) for w in self.windows]}

def batches(training, schedule_pin, seed, generation, epoch, arm):
    require(type(training) is TrainingRole and training.generation == generation,
            "generation-bound original training role")
    training.recheck()
    value = decode(pinned(schedule_pin, 65536))
    require(value["seed"] == seed and value["generations"][generation-1]["generation"] == generation,
            "actual seed/generation schedule")
    integer(epoch, 0, 1 if arm == "two_sided" else 3, "original epoch")
    permutation = value["generations"][generation-1]["permutations"][epoch]
    output = []
    for batch in range(16):
        indices = tuple(permutation[16*batch:16*(batch+1)])
        result = TrainingBatch(training,arm,seed,epoch,batch,dict(schedule_pin),
                               tuple(training.windows[i] for i in indices),indices)
        result.binding()
        output.append(result)
    return output

def retain_binding(path, batch):
    require(type(batch) is TrainingBatch, "fixed original batch")
    return put_json(path,batch.binding(),65536)
