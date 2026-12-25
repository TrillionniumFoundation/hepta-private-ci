"""SOURCE ONLY: bounded virtual-module guard tests; no Torch or native imports."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import tempfile
import traceback
import types

PLAN = {"cases": 18, "torch_imports": 0, "native_calls": 0, "model_forwards": 0}
CASES = (
    "ops_valid", "classes_valid", "same_object_repeat",
    "sys_modules_collision", "parent_attribute_collision", "owner_attribute_collision",
    "wrong_alias_type", "wrong_class_module", "wrong_instance_name",
    "wrong_class_sentinel", "wrong_observed_filename", "relative_owner_file",
    "owner_file_tampered", "owner_not_official", "replacement_between_observations",
    "parent_file_tampered", "owner_module_missing", "unknown_missing_file",
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def extract(raw, fake_sys):
    tree = ast.parse(raw)
    constants = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in {
                        "TORCH_ENTRY_IDENTITY", "TORCH_VIRTUAL_MODULES"}:
                    constants[target.id] = ast.literal_eval(node.value)
    owner = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "LoadedClosure")
    methods = [n for n in owner.body if isinstance(n, ast.FunctionDef) and
               n.name in {"_virtual_torch_source", "_loaded"}]
    require(len(methods) == 2, "exact_two_methods")
    namespace = {"Path": Path, "types": types, "sys": fake_sys, "require": require, **constants}
    exec(compile(ast.Module(body=methods, type_ignores=[]), "<frozen-guard-only>", "exec"), namespace)
    return namespace


def run_case(case, raw, reference):
    fake_sys = types.SimpleNamespace(modules={})
    ns = extract(raw, fake_sys)
    with tempfile.TemporaryDirectory(prefix="ndu-virtual-guard-") as tmp:
        root = Path(tmp)
        for name in ("__init__.py", "_ops.py", "_classes.py"):
            source = reference / name
            expected = (ns["TORCH_ENTRY_IDENTITY"] if name == "__init__.py" else
                        ns["TORCH_VIRTUAL_MODULES"]["torch.ops" if name == "_ops.py" else "torch.classes"][4])
            require(digest(source) == expected, "fixed_official_reference")
            (root / name).write_bytes(source.read_bytes())
        selected = "torch.classes" if case == "classes_valid" else "torch.ops"
        owner_name, attr, class_name, sentinel, expected = ns["TORCH_VIRTUAL_MODULES"][selected]
        parent = types.ModuleType("torch")
        owner = types.ModuleType(owner_name)
        parent.__file__, owner.__file__ = str(root / "__init__.py"), str(root / sentinel)
        kind = type(class_name, (types.ModuleType,), {
            "__module__": owner_name, "__qualname__": class_name, "__file__": sentinel})
        alias = kind(selected)
        setattr(owner, class_name, kind)
        setattr(owner, attr, alias)
        setattr(parent, attr, alias)
        fake_sys.modules.update({"torch": parent, owner_name: owner, selected: alias})
        subject = types.SimpleNamespace(known={}, virtual_modules={}, virtual_module_objects={})
        for path, value in ((root / "__init__.py", ns["TORCH_ENTRY_IDENTITY"]),
                            (root / sentinel, expected)):
            subject.known[str(path)] = {"identity": value, "owner": "torch"}
        loads = []
        def loaded(filename, fetch, context=None):
            path = Path(filename).resolve(strict=True)
            require(digest(path) == subject.known[str(path)]["identity"], "fixture_actual_file_identity")
            loads.append(str(path))
            if context is not None:
                context["resolved_path"] = str(path)
        subject._loaded = loaded
        call = lambda: ns["_virtual_torch_source"](
            subject, selected, alias, filename, False, {"module_name": selected})
        filename = sentinel
        expected_error = None
        if case == "sys_modules_collision":
            fake_sys.modules[selected] = types.ModuleType(selected)
        elif case == "parent_attribute_collision":
            setattr(parent, attr, types.ModuleType(selected))
        elif case == "owner_attribute_collision":
            setattr(owner, attr, types.ModuleType(selected))
        elif case == "wrong_alias_type":
            alias = types.ModuleType(selected)
            setattr(parent, attr, alias); setattr(owner, attr, alias); fake_sys.modules[selected] = alias
        elif case == "wrong_class_module":
            kind.__module__ = "not_official_owner"
        elif case == "wrong_instance_name":
            alias.__name__ = "torch.ops.unbound"
        elif case == "wrong_class_sentinel":
            kind.__file__ = "other.py"
        elif case == "wrong_observed_filename":
            filename = "other.py"
        elif case == "relative_owner_file":
            owner.__file__ = sentinel
        elif case == "owner_file_tampered":
            (root / sentinel).write_bytes(b"unverified\n")
        elif case == "owner_not_official":
            subject.known[str(root / sentinel)]["owner"] = "unowned"
        elif case == "parent_file_tampered":
            (root / "__init__.py").write_bytes(b"unverified\n")
        elif case == "owner_module_missing":
            del fake_sys.modules[owner_name]
        elif case == "replacement_between_observations":
            call()
            alias = kind(selected)
            setattr(parent, attr, alias); setattr(owner, attr, alias); fake_sys.modules[selected] = alias
        elif case == "unknown_missing_file":
            # The unmodified generic resolver still refuses an unknown absent file.
            call = lambda: ns["_loaded"](subject, str(root / "unknown.py"), False, {})
            expected_error = "FileNotFoundError"
        error = None
        try:
            call()
            if case == "same_object_repeat":
                call()
        except (ValueError, FileNotFoundError) as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
        positive = case in {"ops_valid", "classes_valid", "same_object_repeat"}
        require((error is None) == positive, "expected_accept_or_reject:" + case)
        if expected_error:
            require(error["type"] == expected_error, "original_missing_file_error_preserved")
        if positive:
            require(set(subject.virtual_modules) == {selected} and
                    len(loads) == (4 if case == "same_object_repeat" else 2), "both_sources_checked")
        return {"case": case, "expected_accept": positive, "error": error,
                "checked_sources": loads, "scope": "synthetic object wiring with real pinned source bytes"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--official-torch-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    before = digest(args.candidate)
    raw = args.candidate.read_text()
    args.output.mkdir(exist_ok=False)
    rows = []
    with (args.output / "records.jsonl").open("x") as stream:
        for case in CASES:
            try:
                row = run_case(case, raw, args.official_torch_source)
            except BaseException:
                failure = {"case": case, "traceback": traceback.format_exc(), "completed_records": len(rows),
                           "source_before": before, "source_after": digest(args.candidate)}
                (args.output / "FIRST_FAILURE.json").write_text(json.dumps(failure, sort_keys=True) + "\n")
                raise
            rows.append(row)
            stream.write(json.dumps(row, sort_keys=True) + "\n")
            stream.flush()
    require(len(rows) == PLAN["cases"] and digest(args.candidate) == before, "count_and_source_identity")
    result = {"passed": True, "plan": PLAN, "source_before": before, "source_after": digest(args.candidate),
              "accepts": sum(row["expected_accept"] for row in rows),
              "refusals": sum(not row["expected_accept"] for row in rows),
              "scope": "guard unit tests only; not full LoadedClosure or real Torch readiness"}
    (args.output / "RESULT.json").write_text(json.dumps(result, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
