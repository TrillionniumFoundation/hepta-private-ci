"""Execute only fixed official decision AST and the new guard class with stubs."""
import ast
import builtins
from contextlib import contextmanager
import hashlib
import json
import sys
import time
from types import SimpleNamespace, ModuleType

SETTINGS = {"USE_TORCH": "1", "USE_TF": "0", "USE_FLAX": "0",
            "FORCE_TF_AVAILABLE": "0", "USE_TORCH_XLA": "0"}
FLAGS = {"_torch_available": True, "_tf_available": False,
         "_flax_available": False, "_torch_xla_available": False}
BACKEND_PLAN = [
    ("official_selected_flags", None), ("official_auto_counterexample", None),
    ("official_force_tf_counterexample", None), ("official_flax_auto_counterexample", None),
    ("official_both_requested_counterexample", None), ("official_xla_counterexample", None),
    ("empty_inheritance", None), ("matching_inheritance", None),
    ("conflicting_tf", "pytorch_selector_conflicting_inheritance"),
    ("conflicting_force_tf", "pytorch_selector_conflicting_inheritance"),
    ("preloaded_transformers", "pytorch_selection_before_backend_imports"),
    ("preloaded_jax", "pytorch_selection_before_backend_imports"),
    ("missing_required_transformers", "pytorch_transformers_required"),
    ("missing_optional_at_failure", None), ("exact_flags", None),
    ("tf_flag_wrong", "official_transformers_backend_flags"),
    ("non_boolean_flag", "official_transformers_backend_flags"),
    ("changed_environment", "pytorch_selector_values_unchanged"),
    ("loaded_other_backend", "pytorch_only_unexpected_loaded_backend"),
    ("official_image_import_guard", None),
]


def need(ok, code):
    if not ok:
        raise AssertionError(code)


def official_flags(source, environment):
    tree = ast.parse(source)
    ranges = ((86, 96), (220, 269), (300, 309), (321, 325))
    nodes = [node for node in tree.body if any(lo <= node.lineno <= node.end_lineno <= hi
                                               for lo, hi in ranges)]
    need(len(nodes) == 17, "fixed_official_selector_ast_shape")
    available = lambda name, return_version=False: (True, "2.20.0") if return_version else True
    scope = {"os": SimpleNamespace(environ=dict(environment)), "_is_package_available": available,
             "logger": SimpleNamespace(info=lambda *args: None),
             "version": SimpleNamespace(parse=lambda x: tuple(map(int, x.split(".")))),
             "importlib": SimpleNamespace(util=SimpleNamespace(find_spec=lambda name: object()),
                 metadata=SimpleNamespace(version=lambda name: "2.20.0",
                                          PackageNotFoundError=LookupError))}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "official_import_utils_selected", "exec"), scope)
    return {key: scope[key] for key in FLAGS}


def image_imports(source, flags):
    tree = ast.parse(source)
    nodes = [node for node in tree.body if isinstance(node, ast.If) and node.lineno in (43, 46, 49)]
    need(len(nodes) == 3 and [node.test.func.id for node in nodes] ==
         ["is_torch_available", "is_tf_available", "is_flax_available"], "official_image_guard_shape")
    called = []
    def fake_import(name, *args, **kwargs):
        need(name in ("torch", "tensorflow", "jax.numpy"), "only_named_mock_backend_import")
        called.append(name)
        return SimpleNamespace(numpy=SimpleNamespace())
    builtin_scope = dict(vars(builtins))
    builtin_scope["__import__"] = fake_import
    scope = {"__builtins__": builtin_scope,
             "is_torch_available": lambda: flags["_torch_available"],
             "is_tf_available": lambda: flags["_tf_available"],
             "is_flax_available": lambda: flags["_flax_available"]}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "official_image_guard_selected", "exec"), scope)
    return called


@contextmanager
def guard_class(source, environment, modules, rows):
    nodes = [n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and
             n.name == "PyTorchOnlyBackend"]
    need(len(nodes) == 1, "single_candidate_class")
    stub = ModuleType("full_common")
    def require(ok, code):
        if not ok:
            raise ValueError(code)
    def write_json(path, row):
        rows.append({"path": str(path), "row": json.loads(json.dumps(row, allow_nan=False))})
    stub.require, stub.write_json = require, write_json
    prior = sys.modules.get("full_common")
    sys.modules["full_common"] = stub
    try:
        scope = {"os": SimpleNamespace(environ=environment), "sys": SimpleNamespace(modules=modules),
                 "hashlib": hashlib}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), "candidate_worker_class", "exec"), scope)
        yield scope["PyTorchOnlyBackend"]
    finally:
        if prior is None:
            del sys.modules["full_common"]
        else:
            sys.modules["full_common"] = prior


def run(worker, import_utils, image_source, output, record):
    for index, (name, expected_error) in enumerate(BACKEND_PLAN):
        start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
        result = {"group": "backend", "index": index, "name": name, "passed": False,
                  "expected_error": expected_error, "actual_framework_imports": 0}
        rows, emitted = [], []
        try:
            if index < 6:
                env = dict(SETTINGS)
                if index == 1:
                    env = {}
                elif index == 2:
                    env["FORCE_TF_AVAILABLE"] = "1"
                elif index == 3:
                    env["USE_FLAX"] = "AUTO"
                elif index == 4:
                    env["USE_TF"] = "1"
                elif index == 5:
                    env["USE_TORCH_XLA"] = "1"
                actual = official_flags(import_utils, env)
                expected = dict(FLAGS)
                if index == 1:
                    expected = dict.fromkeys(FLAGS, True)
                elif index == 2:
                    expected["_tf_available"] = True
                elif index == 3:
                    expected["_flax_available"] = True
                elif index == 4:
                    expected["_torch_available"] = False
                elif index == 5:
                    expected["_torch_xla_available"] = True
                need(actual == expected, "official_source_decision")
                result.update(environment=env, flags=actual, counterexample=index != 0)
            elif index == 19:
                selected = image_imports(image_source, official_flags(import_utils, SETTINGS))
                automatic = image_imports(image_source, official_flags(import_utils, {}))
                need(selected == ["torch"] and automatic == ["torch", "tensorflow", "jax.numpy"],
                     "official_gated_import_list")
                result.update(selected_mock_imports=selected, automatic_mock_imports=automatic)
            else:
                env = dict(SETTINGS) if index == 7 else {}
                modules = {}
                if index == 8:
                    env["USE_TF"] = "1"
                elif index == 9:
                    env["FORCE_TF_AVAILABLE"] = "1"
                elif index == 10:
                    modules["transformers"] = ModuleType("transformers")
                elif index == 11:
                    modules["jax.numpy"] = ModuleType("jax.numpy")
                with guard_class(worker, env, modules, rows) as guard:
                    instance = guard(output / ("backend_%02d" % index), emitted.append)
                    need(env == SETTINGS and guard.SETTINGS == SETTINGS and guard.FLAGS == FLAGS,
                         "all_five_exact_values_set")
                    if index in (12, 13):
                        instance.check("TEST", require_transformers=index == 12)
                    elif index >= 14:
                        module = ModuleType("transformers.utils.import_utils")
                        vars(module).update(FLAGS)
                        modules[module.__name__] = module
                        if index == 15:
                            module._tf_available = True
                        elif index == 16:
                            module._torch_available = 1
                        elif index == 17:
                            env["USE_TF"] = "AUTO"
                        elif index == 18:
                            modules["keras.backend"] = ModuleType("keras.backend")
                        instance.check("TEST")
            need(expected_error is None, "expected_rejection_missing")
            result["passed"] = True
        except BaseException as error:
            result.update(error_type=type(error).__name__, error=str(error))
            result["passed"] = type(error) is ValueError and str(error) == expected_error
        finally:
            result.update(elapsed_wall_ns=time.monotonic_ns() - start_wall,
                          elapsed_cpu_ns=time.process_time_ns() - start_cpu,
                          observations=rows, emitted_events=emitted)
            record(result)
