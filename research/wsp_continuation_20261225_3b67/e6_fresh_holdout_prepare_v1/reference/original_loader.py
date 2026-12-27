"""Definition-only learned loader. No truth file or old load_context is used."""
import ast
import copy
import gzip
import io
import json
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from common import read, require, wire, identity

TASK_DEFS = ("validate_public", "initial", "legal", "due_request", "successor",
             "public_features", "history_features", "Oracle")
TASK_CONSTANTS = ("SCHEMA", "ACTIONS")
DEPLOY_DEFS = ("prior_mass", "NumpyPolicy")

def definitions(raw, filename, names, ns, constants=(), transform=None):
    tree = ast.parse(raw, filename=filename)
    selected = []
    found = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names:
            selected.append(node)
            found.add(node.name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in constants:
                # Only literal constants may be lifted from an execution script.
                ast.literal_eval(node.value)
                selected.append(node)
                found.add(target.id)
    require(found == set(names) | set(constants), "EXACT_DEFINITION_SET:" + filename)
    module = ast.Module(body=selected, type_ignores=[])
    if transform is not None:
        module = transform.visit(module)
    module = ast.fix_missing_locations(module)
    require(not any(isinstance(n, (ast.Import, ast.ImportFrom)) for n in module.body),
            "NO_TOP_LEVEL_IMPORTS")
    exec(compile(module, filename, "exec"), ns)
    return ns

def load_learned(np, assets, source_pins, generator_pin):
    """Loads executable definitions and public generator constants only."""
    assets = Path(assets)
    require(not any("truth" in x or "joint_law" in x for x in source_pins),
            "LEARNED_SOURCE_MANIFEST_EXCLUDES_EVALUATION_LAW")
    raw = {name: read(assets / name, pin) for name, pin in source_pins.items()}
    generator_raw = read(assets / "generator.json", generator_pin)
    generator = json.loads(generator_raw)
    require(set(generator) == {"train_domain", "ood_domain", "prior_distances"},
            "PUBLIC_GENERATOR_PROJECTION")
    checked = definitions(raw["checked_replay.py"], "checked_replay.py",
        ("checked_mm", "MM"), {"np": np, "ast": ast,
        "AUDIT": dict(count=0, max_abs_difference=0., max_input_abs=0.,
                      max_output_abs=0., nonfinite_count=0)})
    old = definitions(raw["legacy_task.py"], "legacy_task.py", ("public_features",),
                      {"np": np})["public_features"]
    task_ns = {"np": np, "copy": copy, "Path": Path, "lru_cache": lru_cache,
               "legacy_public_features": old, "checked_mm": checked["checked_mm"]}
    definitions(raw["joint_task.py"], "joint_task.py", TASK_DEFS, task_ns,
                TASK_CONSTANTS, checked["MM"]())
    # The Actor keeps the original unrewritten MatMult operations.
    pub = definitions(raw["joint_task.py"], "joint_task.py", ("public_features",),
                      {"np": np, "legacy_public_features": old})["public_features"]
    deploy = definitions(raw["joint_deploy.py"], "joint_deploy.py", DEPLOY_DEFS,
                         {"np": np, "public_features": pub}, ("SCHEMA", "THRESHOLDS"))
    pred = next(x for x in ast.walk(ast.parse(raw["joint_deploy.py"]))
                if isinstance(x, ast.FunctionDef) and x.name == "predict")
    require(sum(isinstance(x, ast.MatMult) for x in ast.walk(pred)) == 2,
            "ORIGINAL_ACTOR_HEAD_MATMULT")
    outcomes_ns = dict(task_ns)
    definitions(raw["run_head_edit.py"], "run_head_edit.py", ("outcomes",),
                outcomes_ns, transform=checked["MM"]())
    ctx = SimpleNamespace(ns=task_ns, deploy=deploy, protocol=generator,
                          checked_mm=checked["checked_mm"],
                          outcomes=outcomes_ns["outcomes"])
    for name in TASK_DEFS:
        setattr(ctx, name, task_ns[name])
    planning = definitions(raw["planning.py"], "planning.py",
        ("enumerate_states", "markov_key", "OwnTableLaw"),
        {"np": np, "canonical": lambda x: wire(x).decode().rstrip("\n")})
    graph = definitions(raw["run_audit.py"], "run_audit.py", ("law_graph",),
        {"np": np, "canonical": lambda x: wire(x).decode().rstrip("\n")})["law_graph"]
    core = definitions(raw["value_core.py"], "value_core.py",
        ("need", "bounded", "word", "parse_law", "cvar_loss"),
        {"F": __import__("fractions").Fraction, "math": __import__("math"),
         "COUNTS": __import__("collections").Counter(), "MAX_BITS": 16384})
    adapter = definitions(raw["proposal_adapter.py"], "proposal_adapter.py",
        ("original_single_proposal",), {"ast":ast,"copy":copy,"hashlib":__import__("hashlib"),"json":json},
        ("GENERATOR_SHA256",))
    draw, signature, proposal_identity = adapter["original_single_proposal"](raw["run_kaggle_holdout.py"])
    return SimpleNamespace(ctx=ctx, Actor=deploy["NumpyPolicy"], planning=planning,
        draw=draw, signature=signature, proposal_identity=proposal_identity,
        law_graph=graph, parse_law=core["parse_law"], parse_counts=core["COUNTS"],
        checked_audit=checked["AUDIT"], source_bytes=raw,
        source_pins=source_pins, generator_bytes=generator_raw,
        truth_numeric_files_opened=0)

def load_actor(np, interfaces, checkpoint_path, checkpoint_pin, decoded_pin):
    raw = read(checkpoint_path, checkpoint_pin, 1 << 20)
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        decoded = stream.read((1 << 20) + 1)
    require(len(decoded) <= 1 << 20 and identity(decoded) == decoded_pin,
            "CHECKPOINT_DECOMPRESSED_IDENTITY")
    actor = interfaces.Actor(json.loads(decoded))
    require(actor.family == "renewal" and actor.n_grid == 31, "FIXED_E6_ENCODER")
    require(actor.network["w1"].shape == (48, 85)
            and actor.network["w2"].shape == (4, 48), "FIXED_HEAD_DIMENSIONS")
    require(all(np.isfinite(v).all() for v in actor.network.values()),
            "FINITE_PARENT_NETWORK")
    return actor

def load_independent_tables(np, interfaces, actor, assets, evaluation_pins,
                            frozen_candidate_manifest, expected_candidate_pin):
    """Only TEST calls this, after checking the final candidate seal."""
    require(identity(frozen_candidate_manifest) == expected_candidate_pin,
            "FINAL_CANDIDATES_BEFORE_EVALUATION_LAW")
    sealed = json.loads(frozen_candidate_manifest)
    require(sealed["stage"] == "candidates_frozen" and sealed["selection_law"] == "learned",
            "FINAL_LEARNED_SELECTION_SEAL")
    raw = {k: read(Path(assets) / k, p) for k, p in evaluation_pins.items()}
    require(set(raw) == {"truth_transitions.npz", "joint_law.py"}, "EVALUATION_INPUT_SET")
    ns = {"np": np, "lru_cache": lru_cache,
          "checked_mm": interfaces.ctx.checked_mm}
    checked_ns = definitions(interfaces.source_bytes["checked_replay.py"],
        "checked_replay.py", ("MM",), {"ast": ast})
    original = definitions(raw["joint_law.py"], "joint_law.py", ("IndependentLaw",),
        ns, transform=checked_ns["MM"]())["IndependentLaw"]
    with np.load(io.BytesIO(raw["truth_transitions.npz"]), allow_pickle=False) as archive:
        tables = {name: np.array(archive[name], dtype="<f8", copy=True) for name in archive.files}
    required = {f"dt{float(dt)}_drive{int(drive)}"
                for key in ("train_domain", "ood_domain")
                for dt in interfaces.ctx.protocol[key]["durations"]
                for drive in interfaces.ctx.protocol[key]["drives"]}
    require(required <= set(tables), "ALL_SOURCE_TRANSITION_TABLES")
    for matrix in tables.values():
        require(matrix.shape == (33, 33) and np.isfinite(matrix).all()
                and matrix.min() >= 0 and np.max(abs(matrix.sum(1)-1)) <= 5e-11,
                "FROZEN_INDEPENDENT_STOCHASTIC_TABLE")
        matrix.setflags(write=False)
    class FrozenIndependent(original):
        def __init__(self):
            # Physical/generator parameters are not used by the table-backed oracle.
            self.n_grid, self.n_states = 31, 33
            self.u = np.r_[np.linspace(-1., 1., 33)[1:-1], -1., 1.]
            self.positive = self.u > 0.
        def transition(self, duration, drive):
            return tables[f"dt{float(duration)}_drive{int(drive)}"]
    result = FrozenIndependent()
    require(np.array_equal(result.u, np.asarray(actor.artifact["coordinates"])),
            "LEARNED_AND_EVALUATION_COORDINATE_IDENTITY")
    return result
