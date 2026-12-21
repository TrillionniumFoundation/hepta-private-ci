"""Original research owner fixture and bounded evidence helpers for pair MEM."""

from dataclasses import asdict
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[3]
sys.path.insert(0, str(REPOSITORY))
sys.path.insert(0, str(REPOSITORY / "scripts"))

from scripts.hepta_cells.component_types import Budget, OwnerLimits, Partition, digest
from scripts.hepta_cells.deterministic import NumericAlgorithm
from scripts.hepta_cells.native_persistent_pair import COMMAND_SCHEMA, KERNEL, NativePersistentPairComponent, pair_digest
from scripts.hepta_cells.native_persistent_runtime import NativePersistentRuntime, decode_checkpoint
from scripts.hepta_cells.population import LINEAGES, CellSpec, PopulationPlan

BUDGET = Budget(max_work_units=16, max_elapsed_ms=60000)
TOTAL_WORK = 100000
LIBRARY_SHA = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8"
COMPILER_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
NUMERIC_SOURCES = ("CONTRACT_ZH.md", "EMITTER_ORIGIN.json", "build.py", "cases.py",
                   "cell_persistent_register_q24.hepta", "emitter.py", "generate_source.py",
                   "reference.py", "verify_native.py")
PRINCIPAL, AGENT = "persistent-pair:principal", "persistent-pair:agent"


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
    return NativePersistentPairComponent(native, "mem", run, (7, 7))


def create_population(owner_type, database, native):
    models = {lineage.lower(): NumericAlgorithm("dot", digest(["unused-placeholder", lineage])) for lineage in LINEAGES}
    models["mem"] = component(native)
    plan = PopulationPlan(PRINCIPAL, AGENT, tuple(
        CellSpec(name, name.upper(), "persistent_memory" if name == "mem" else "deterministic",
                 KERNEL if name == "mem" else "numerical", model.identity.digest,
                 "objective:functional-pair-only", budget=BUDGET, total_work_units=TOTAL_WORK)
        for name, model in models.items()), max_plastic_cells=0)
    owner = owner_type(database, population=plan, limits=OwnerLimits(max_intents=8192, max_checkpoints=4096))
    for name, model in models.items():
        owner.create(Partition(PRINCIPAL, AGENT, name, "main"), model, budget=BUDGET, total_work_units=TOTAL_WORK)
    return owner


def payload(state, owner_epoch=0, *, global_reset=False, write_cue=False, value_q24=0,
            read_first=True, read_latest=True):
    return dict(schema=COMMAND_SCHEMA, owner_epoch=owner_epoch, source_pair_digest=pair_digest(state),
                macro_sequence=state["macro_sequence"] + 1, global_reset=global_reset, write=write_cue,
                value_q24=value_q24, read_first=read_first, read_latest=read_latest)


def inspect_state(database, part):
    # Observation only: does not become a readout feature or a free native READ.
    with closing(sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute("SELECT state,generation,sequence,remaining FROM cells WHERE partition=?", (part.digest,)).fetchone()
        require(row is not None, "original owner partition exists")
        return dict(state=json.loads(row[0]), owner_epoch=row[1], owner_sequence=row[2], remaining=row[3])


def decoded_pair(state):
    return {slot: decode_checkpoint(bytes.fromhex(state[slot + "_checkpoint_hex"])) for slot in ("first", "latest")}


def source_manifest():
    paths = [*sorted((REPOSITORY / "scripts/hepta_cells").glob("*.py")),
             *sorted((REPOSITORY / "scripts/hepta_pred1").glob("*.py")), *sorted(HERE.glob("*.py")),
             HERE / "CONTRACT_ZH.md", HERE.parent / "fair_budget_study/PROTOCOL.json"]
    return {str(path.relative_to(REPOSITORY)): dict(bytes=path.stat().st_size, sha256=sha(path)) for path in paths}


def validate_source_freeze():
    freeze = read(HERE / "SOURCE_FREEZE.json")
    require(freeze["files"] == source_manifest() and freeze["library_sha256"] == LIBRARY_SHA
            and freeze["numeric_sources"] == {name: sha(HERE.parent / "persistent_memory" / name) for name in NUMERIC_SOURCES},
            "frozen pair source inputs differ from the retained definition")
    return freeze


def load_native(build_dir, numeric_dir):
    build, numeric = read(build_dir / "BUILD_RESULT.json"), read(numeric_dir / "QUALIFICATION.json")
    original = HERE.parent / "persistent_memory"
    require(build["status"] == numeric["status"] == "PASS" and build["compiler_sha256"] == COMPILER_SHA
            and build["library_sha256"] == numeric["library_sha256"] == LIBRARY_SHA
            and build["library"] == "libcell_persistent_register_q24.so"
            and numeric["native_calls"] == 173 and numeric["zero_write_rejections"] == 34
            and set(build["source_files"]) == set(NUMERIC_SOURCES)
            and all(sha(original / name) == expected for name, expected in build["source_files"].items()),
            "reuse the unchanged separately qualified HIA numerical artifact")
    return NativePersistentRuntime(build_dir / build["library"], LIBRARY_SHA)


def binding(part, model):
    return dict(partition=asdict(part), identity=asdict(model.identity), execution_binding=model.execution_binding)
