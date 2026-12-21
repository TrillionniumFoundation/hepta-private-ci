"""Original-owner fixture; pin the already qualified ring numerical artifact."""

from contextlib import closing
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[3]
NUMERIC = HERE.parent / "delay_line"
sys.path.insert(0, str(REPOSITORY))
sys.path.insert(0, str(REPOSITORY / "scripts"))

from scripts.hepta_cells.component_types import Budget, OwnerLimits, Partition, digest
from scripts.hepta_cells.deterministic import NumericAlgorithm
from scripts.hepta_cells.native_ring_delay import COMMAND_SCHEMA, KERNEL, NativeRingDelayComponent, state_digest
from scripts.hepta_cells.native_ring_runtime import LIBRARY_SHA256, NativeRingDelayRuntime
from scripts.hepta_cells.population import LINEAGES, CellSpec, PopulationPlan

BUDGET = Budget(max_work_units=16, max_elapsed_ms=60000)
TOTAL_WORK = 10000
CAPACITY, LAG, GENERATION = 5, 4, 7
PRINCIPAL, AGENT = "ring-delay:principal", "ring-delay:agent"
NUMERIC_FREEZE_SHA = "a2fb307df4e0164ac185d6486c09197b0d294e64027aad39ef08cd04ce012416"
COMPILER_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
MAIN_VALUES = (0, 1 << 24, -(1 << 24), 2 << 24, -(2 << 24), 3 << 24)
PENDING_VALUES = tuple(value << 24 for value in range(1, 6))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def partition(run="main"):
    return Partition(PRINCIPAL, AGENT, "mem", run)


def component(native, run="main"):
    return NativeRingDelayComponent(native, "mem", run, CAPACITY, LAG, GENERATION)


def create_population(owner_type, database, native):
    models = {lineage.lower(): NumericAlgorithm("dot", digest(["unused-placeholder", lineage])) for lineage in LINEAGES}
    models["mem"] = component(native)
    plan = PopulationPlan(PRINCIPAL, AGENT, tuple(
        CellSpec(name, name.upper(), "persistent_memory" if name == "mem" else "deterministic",
                 KERNEL if name == "mem" else "numerical", model.identity.digest,
                 "objective:functional-ring-owner-only", budget=BUDGET, total_work_units=TOTAL_WORK)
        for name, model in models.items()), max_plastic_cells=0)
    owner = owner_type(database, population=plan, limits=OwnerLimits(max_intents=64, max_checkpoints=64))
    for name, model in models.items():
        owner.create(Partition(PRINCIPAL, AGENT, name, "main"), model, budget=BUDGET, total_work_units=TOTAL_WORK)
    return owner


def payload(state, owner_epoch=0, *, operation="push_read", value_q24=0):
    return dict(schema=COMMAND_SCHEMA, operation=operation, owner_epoch=owner_epoch,
                source_state_digest=state_digest(state), macro_sequence=state["macro_sequence"] + 1,
                value_q24=value_q24)


def inspect_state(database, part):
    # A measured observation of the original DB, never a free task READ.
    with closing(sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute("SELECT state,generation,sequence,remaining FROM cells WHERE partition=?", (part.digest,)).fetchone()
        require(row is not None, "original owner partition exists")
        return dict(state=json.loads(row[0]), owner_epoch=row[1], owner_sequence=row[2], remaining=row[3])


def source_manifest():
    paths = [*sorted((REPOSITORY / "scripts/hepta_cells").glob("*.py")),
             *sorted((REPOSITORY / "scripts/hepta_pred1").glob("*.py")),
             *sorted(HERE.glob("*.py")), HERE / "CONTRACT_ZH.md"]
    return {str(path.relative_to(REPOSITORY)): dict(bytes=path.stat().st_size, sha256=sha(path)) for path in paths}


def validate_source_freeze():
    freeze = read(HERE / "SOURCE_FREEZE.json")
    require(freeze["files"] == source_manifest() and freeze["library_sha256"] == LIBRARY_SHA256,
            "frozen ring owner sources differ")
    require(sha(NUMERIC / "SOURCE_FREEZE.json") == freeze["numeric_source_freeze_sha256"] == NUMERIC_FREEZE_SHA,
            "original numerical source freeze changed")
    numeric = read(NUMERIC / "SOURCE_FREEZE.json")
    require(freeze["numeric_sources"] == numeric["files"]
            and all(dict(bytes=(NUMERIC / name).stat().st_size, sha256=sha(NUMERIC / name)) == pin
                    for name, pin in numeric["files"].items()), "original numerical source bytes changed")
    for name in ("BUILD_RESULT.json", "QUALIFICATION.json"):
        require(sha(NUMERIC / "execution_native_v1" / name) == freeze["numeric_receipts"][name],
                "original numerical receipt changed")
    return freeze


def load_native(build_dir, numeric_dir):
    build, numeric = read(build_dir / "BUILD_RESULT.json"), read(numeric_dir / "QUALIFICATION.json")
    require(sha(build_dir / "BUILD_RESULT.json") == sha(NUMERIC / "execution_native_v1/BUILD_RESULT.json")
            and sha(numeric_dir / "QUALIFICATION.json") == sha(NUMERIC / "execution_native_v1/QUALIFICATION.json")
            and build["status"] == numeric["status"] == "PASS" and build["compiler_sha256"] == COMPILER_SHA
            and build["library_sha256"] == numeric["library_sha256"] == LIBRARY_SHA256
            and build["library"] == "libcell_ring_delay_q24.so"
            and numeric["native_calls"] == 2185 and numeric["zero_write_rejections"] == 98
            and set(build["source_files"]) == set(read(NUMERIC / "SOURCE_FREEZE.json")["build_input_names"])
            and all(sha(NUMERIC / name) == expected for name, expected in build["source_files"].items()),
            "reuse the unchanged separately qualified HIA ring artifact")
    return NativeRingDelayRuntime(build_dir / build["library"])


def binding(part, model):
    return dict(partition=asdict(part), identity=asdict(model.identity), execution_binding=model.execution_binding)
