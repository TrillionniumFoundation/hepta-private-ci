"""Python reference only. Source-bound parent factory and exact residual wrapper."""
import ast
import importlib
import hashlib
import json
from pathlib import Path
import re
import sys
import symtable
import types
from fractions import Fraction
from artifact_binding import ParentBundle, Sidecar, PARENT_MODEL, Pin, one_gzip, read_current_source
from exact_words import Counts, decode_word, float_word, need, round_binary64, word_float
from semantic_taps import parse_json, prepare_public, evaluate

EDITABLE = (0, 1, 2, 3, 4, 5, 6, 9)

def _function_code(raw, name, filename, allowed_globals):
    tree = ast.parse(raw, filename=filename)
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    need(len(nodes) == 1, "unique original function")
    tables = [c for c in symtable.symtable(raw, filename, "exec").get_children() if c.get_name() == name]
    need(len(tables) == 1 and {s.get_name() for s in tables[0].get_symbols()
         if s.is_global() and s.is_referenced()} == set(allowed_globals),
         "complete extracted function global dependencies")
    return compile(ast.Module(body=nodes, type_ignores=[]), filename, "exec")

def parent_reference_code(bundle):
    """Compile exact pinned AST subsets; do not import NumPy or execute the model."""
    need(type(bundle) is ParentBundle, "verified complete parent inputs")
    sources = dict(bundle.sources)
    legacy = _function_code(sources["legacy_task.py"], "public_features", "<pinned-legacy-task>", ("np", "float", "range"))
    joint = _function_code(sources["joint_task.py"], "public_features", "<pinned-joint-task>", ("np", "legacy_public_features"))
    tree = ast.parse(sources["joint_deploy.py"], filename="<pinned-joint-deploy>")
    imports, body, declared = [], [], []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports.append(ast.dump(node, include_attributes=False))
        else:
            body.append(node)
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                declared.append(node.name)
            elif isinstance(node, ast.Assign):
                need(len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                     and node.targets[0].id in ("SCHEMA", "THRESHOLDS"), "original constants only")
            else:
                need(isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                     and type(node.value.value) is str, "original module docstring only")
    expected = ast.parse("import numpy as np\nfrom .joint_task import public_features\n")
    need(imports == [ast.dump(n, include_attributes=False) for n in expected.body]
         and declared == ["prior_mass", "NumpyPolicy"], "exact original dependency surface")
    deploy = compile(ast.Module(body=body, type_ignores=[]), "<pinned-joint-deploy>", "exec")
    return legacy, joint, deploy

REFERENCE_MODULES = ("artifact_binding", "exact_words", "semantic_policy", "semantic_taps")

def verify_loaded_program(expected_sha256):
    """Check all four actual source files and their live original code objects.

    This is a controlled Python reference-process check, not a hostile-interpreter
    or native-owner proof. Generated dataclass methods and stdlib remain in the
    independently qualified Python runtime boundary.
    """
    Pin(0, expected_sha256)
    records, code_checks, import_checks, literal_checks = [], 0, 0, 0
    root = Path(__file__).resolve().parent
    for name in REFERENCE_MODULES:
        module = sys.modules.get(name)
        need(type(module) is types.ModuleType and Path(module.__file__).resolve() == root/(name+".py"),
             "actual reference module origin")
        path = root/(name+".py")
        raw = read_current_source(str(path))
        identity = Pin(len(raw), hashlib.sha256(raw).hexdigest())
        tree, compiled = ast.parse(raw, filename=str(path)), compile(raw, str(path), "exec")
        expected_codes = {c.co_name: c for c in compiled.co_consts if type(c) is types.CodeType}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                live = getattr(module, node.name)
                need(type(live) is types.FunctionType and live.__code__ == expected_codes[node.name],
                     "actual loaded reference function bytes")
                code_checks += 1
            elif isinstance(node, ast.ClassDef):
                cls = getattr(module, node.name)
                methods = {c.co_name: c for c in expected_codes[node.name].co_consts if type(c) is types.CodeType}
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        live = cls.__dict__[item.name]
                        live = live.fget if isinstance(live, property) else live.__func__ if isinstance(live, (staticmethod, classmethod)) else live
                        need(type(live) is types.FunctionType and live.__code__ == methods[item.name],
                             "actual loaded reference method bytes")
                        code_checks += 1
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    key = alias.asname or alias.name.split(".")[0]
                    need(getattr(module, key) is sys.modules[alias.name.split(".")[0]], "actual import module identity")
                    import_checks += 1
            elif isinstance(node, ast.ImportFrom):
                dependency = sys.modules[node.module]
                for alias in node.names:
                    need(getattr(module, alias.asname or alias.name) is getattr(dependency, alias.name),
                         "actual imported object identity")
                    import_checks += 1
            elif isinstance(node, ast.Assign):
                need(len(node.targets) == 1 and isinstance(node.targets[0], ast.Name), "simple reference constant")
                key = node.targets[0].id
                if key == "_DECIMAL":
                    need(isinstance(getattr(module, key), re.Pattern)
                         and getattr(module, key).pattern == ast.literal_eval(node.value.args[0])
                         and getattr(module, key).flags == re.UNICODE, "actual decimal grammar")
                else:
                    need(getattr(module, key) == ast.literal_eval(node.value), "actual reference literal")
                literal_checks += 1
        records.append({"name": name+".py", "bytes": len(raw), "sha256": identity.sha256})
    canonical = json.dumps(records, sort_keys=True, separators=(",", ":")).encode()
    actual = hashlib.sha256(canonical).hexdigest()
    need(actual == expected_sha256, "sidecar actual loaded reference program closure")
    return {"sha256": actual, "files": records, "live_original_code_checks": code_checks,
            "import_identity_checks": import_checks, "literal_checks": literal_checks,
            "native_owner_verified": False}

def build_parent_reference(bundle):
    """Only an explicitly authorized later model run may call this constructor.

    The exact original function/class AST is retained; its public-feature imports
    are wired to the two exact pinned functions. NumPy runtime qualification is
    a separate outer experiment gate. This is not a native-owner attestation.
    """
    code = parent_reference_code(bundle)
    np = importlib.import_module("numpy")
    legacy = {"np": np, "__name__": "q147_reference_legacy"}
    exec(code[0], legacy)
    joint = {"np": np, "legacy_public_features": legacy["public_features"],
             "__name__": "q147_reference_joint"}
    exec(code[1], joint)
    deploy = {"np": np, "public_features": joint["public_features"],
              "__name__": "q147_reference_deploy"}
    exec(code[2], deploy)
    model = parse_json(one_gzip(bundle.model_gzip, 1 << 20))
    return deploy["NumpyPolicy"](model)

def snapshot_plain(value, nodes=None, depth=0):
    if nodes is None:
        nodes = [0]
    nodes[0] += 1
    need(nodes[0] <= 4096 and depth <= 16, "finite producer snapshot")
    if type(value) in (str, int, float, bool) or value is None:
        if type(value) is str:
            need(len(value) <= 1024, "bounded producer string")
        if type(value) is int:
            need(abs(value).bit_length() <= 1075, "bounded producer integer")
        if type(value) is float:
            float_word(value)
        return value
    if type(value) is list:
        return [snapshot_plain(x, nodes, depth+1) for x in value]
    need(type(value) is dict and all(type(k) is str and len(k) <= 128 for k in value),
         "plain producer mapping")
    return {k: snapshot_plain(v, nodes, depth+1) for k, v in value.items()}

def apply_residual(parent_result, sidecar, public, state, count):
    """Pure post-predict transform. No parent forward, file read or publication."""
    need(type(parent_result) is dict and type(sidecar) is Sidecar and type(count) is Counts,
         "typed residual inputs")
    need(type(parent_result.get("q")) is list and len(parent_result["q"]) == 6,
         "complete original six-action result")
    parent_words = tuple(float_word(q) for q in parent_result["q"])
    taps = evaluate(prepare_public(public, count), state, count)
    coefficient = sidecar.coefficients()
    deltas = [Fraction(0), Fraction(0)]
    for flat in EDITABLE:
        row, feature = divmod(flat, 5)
        term = count.multiply(coefficient[flat], taps[feature], "residual_products")
        deltas[row] = count.add(deltas[row], term, "residual_additions")
    output = dict(parent_result)
    output["q"] = list(parent_result["q"])
    result_words = list(parent_words)
    for row, delta in enumerate(deltas):
        action = row+1
        if delta == 0:
            count.event("zero_residual_preserved")
            continue
        exact = count.add(decode_word(parent_words[action], 64), delta, "parent_residual_additions")
        result_words[action] = round_binary64(exact)
        count.event("result_roundings")
        output["q"][action] = word_float(result_words[action])
    need(all(result_words[i] == parent_words[i] for i in (0, 3, 4, 5)), "fixed action bytes")
    need(all(output[k] is parent_result[k] for k in parent_result if k != "q"), "fixed parent fields")
    trace = {"parent_q_words": [format(w, "016x") for w in parent_words],
             "result_q_words": [format(w, "016x") for w in result_words],
             "residual_exact": [str(x) for x in deltas],
             "native_owner_verified": False, "production_qualified": False,
             "original_global_budget_evaluated": False}
    return output, trace

class SemanticPolicy:
    """Actual reference factory binds the complete parent before construction.

    No arbitrary predictor callback is accepted by this constructor. Synthetic
    qualification tests the pure post-predict component and source shape only;
    it does not call this constructor or claim an actual old-body evaluation.
    """
    def __init__(self, bundle, sidecar):
        need(type(bundle) is ParentBundle and type(sidecar) is Sidecar, "bound inputs")
        need(sidecar.binding.parent_sha256 == PARENT_MODEL[1]
             and sidecar.binding.parent_source_sha256 == bundle.source_sha256,
             "same complete parent and actual source bytes")
        self._program_receipt = verify_loaded_program(sidecar.binding.reference_program_sha256)
        self._bundle, self._sidecar = bundle, sidecar
        self._parent = build_parent_reference(bundle)

    def predict_with_trace(self, public, state):
        p, s = snapshot_plain(public), snapshot_plain(state)
        original = self._parent.predict(p, s)
        count = Counts(128)
        result, trace = apply_residual(original, self._sidecar, p, s, count)
        trace["counts"] = dict(count.values)
        trace["parent_calls"] = 1
        trace["parent_model_sha256"] = PARENT_MODEL[1]
        trace["parent_source_sha256"] = self._bundle.source_sha256
        trace["sidecar_sha256"] = self._sidecar.artifact_pin.sha256
        trace["source_execution_mode"] = "exact pinned AST subset Python reference"
        trace["reference_program_sha256"] = self._program_receipt["sha256"]
        return result, trace

    def predict(self, public, state):
        return self.predict_with_trace(public, state)[0]
