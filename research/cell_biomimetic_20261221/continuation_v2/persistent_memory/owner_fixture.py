"""Frozen real-owner fixture; other six responsibilities are explicit placeholders."""

from dataclasses import asdict
import hashlib

from scripts.hepta_cells.component_types import Budget, Partition, digest
from scripts.hepta_cells.deterministic import NumericAlgorithm
from scripts.hepta_cells.native_persistent_memory import COMMAND_SCHEMA, KERNEL, NativePersistentMemoryComponent
from scripts.hepta_cells.native_persistent_runtime import LIMIT, decode_checkpoint
from scripts.hepta_cells.population import LINEAGES, CellSpec, PopulationPlan

BUDGET = Budget(max_work_units=8, max_elapsed_ms=60000)
CUE = [LIMIT, -LIMIT, 1, -1, 0]
PRINCIPAL, AGENT = "persistent:principal", "persistent:agent"


def partition(run="main"):
    return Partition(PRINCIPAL, AGENT, "mem", run)


def component(native, run="main"):
    return NativePersistentMemoryComponent(native, "mem", run, len(CUE), 7)


def create_population(owner_type, database, native):
    models = {lineage.lower(): NumericAlgorithm("dot", digest(["unused-placeholder", lineage])) for lineage in LINEAGES}
    models["mem"] = component(native)
    plan = PopulationPlan(PRINCIPAL, AGENT, tuple(
        CellSpec(name, name.upper(), "persistent_memory" if name == "mem" else "deterministic",
                 KERNEL if name == "mem" else "numerical", model.identity.digest,
                 "objective:functional-first-cue-only", budget=BUDGET, total_work_units=10000)
        for name, model in models.items()), max_plastic_cells=0)
    owner = owner_type(database, population=plan)
    for name, model in models.items():
        owner.create(Partition(PRINCIPAL, AGENT, name, "main"), model, budget=BUDGET, total_work_units=10000)
    return owner


def payload(snapshot, operation, sequence, values=None):
    raw = bytes.fromhex(snapshot["state"]["checkpoint_hex"])
    state = decode_checkpoint(raw)
    return dict(schema=COMMAND_SCHEMA, operation=operation, owner_epoch=snapshot["epoch"],
                source_checkpoint_sha256=hashlib.sha256(raw).hexdigest(), kernel_generation=state["generation"],
                memory_epoch=state["memory_epoch"], revision=state["revision"], request_sequence=sequence,
                target_epoch=state["memory_epoch"] + (operation == "reset"),
                values_q24=[0] * state["width"] if values is None else values)


def source_manifest(repository, directory):
    paths = [*sorted((repository / "scripts/hepta_cells").glob("*.py")),
             *sorted((repository / "scripts/hepta_pred1").glob("*.py")),
             directory / "owner_fixture.py", directory / "verify_owner.py"]
    return {str(path.relative_to(repository)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def describe(part, model):
    return dict(partition=asdict(part), identity=asdict(model.identity), execution_binding=model.execution_binding)
