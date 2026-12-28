"""Conservative static project closure, preserving the exact forbidden lazy imports."""
import ast
import hashlib
from pathlib import Path
import sys

OPTIONAL_SOURCE = "tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py"
OPTIONAL_SOURCE_SHA = "43355c46a635dce0973c44000d853f2c19cd19ac0340e17600bb2866aade3963"
KNOWN_DYNAMIC = {}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def closure(repository, roots):
    pending, found, dynamic, optional = list(roots), {}, [], []
    standard = set(sys.stdlib_module_names)|{"__future__", "__main__"}
    def include(module):
        if not module:
            return
        first = module.split(".")[0]
        if first in {"risk_budget_ledger", "sequential_utility"}:
            return
        if first in standard:
            return
        require(first in ("research", "tools"), "unregistered_external_import:"+module)
        parts = module.split(".")
        options = [repository/("/".join(parts)+".py"), repository/("/".join(parts)+"/__init__.py")]
        selected = [path for path in options if path.is_file()]
        require(len(selected) <= 1, "ambiguous_project_module:"+module)
        pending.extend(selected)
        for count in range(1, len(parts)):
            init = repository/("/".join(parts[:count])+"/__init__.py")
            if init.is_file():
                pending.append(init)
    while pending:
        path = pending.pop()
        relative = path.relative_to(repository).as_posix()
        if relative in found:
            continue
        require(len(found) < 256 and path.is_file() and not path.is_symlink(), "bounded_source_closure")
        raw = path.read_bytes()
        require(len(raw) <= 262144, "bounded_project_python_source")
        tree = ast.parse(raw, filename=str(path))
        found[relative] = raw
        module = relative[:-3].replace("/", ".")
        package = module.rsplit(".", 1)[0]
        excluded = set()
        if relative == OPTIONAL_SOURCE:
            require(sha(raw) == OPTIONAL_SOURCE_SHA, "exact_optional_native_source")
            functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                         and node.name == "compare_upstream"]
            require(len(functions) == 1, "exact_optional_comparison_function")
            imports = [node for node in ast.walk(functions[0])
                       if isinstance(node, (ast.Import, ast.ImportFrom))]
            require(len(imports) == 2
                and isinstance(imports[0], ast.Import) and imports[0].lineno == 556
                and [(row.name, row.asname) for row in imports[0].names] == [("torch", None)]
                and isinstance(imports[1], ast.ImportFrom) and imports[1].lineno == 557
                and imports[1].level == 0
                and imports[1].module == "tools.hcsn.direct_stem_20261227.upstream.model"
                and [(row.name, row.asname) for row in imports[1].names]
                    == [("affine_coefficients", None), ("renewal_scan", None)],
                "exact_two_forbidden_optional_imports")
            for node in imports:
                excluded.add(id(node))
                optional.append(dict(path=relative, source_sha256=sha(raw),
                    function="compare_upstream", line=node.lineno,
                    module="torch" if isinstance(node, ast.Import) else node.module,
                    runtime_policy="import rejected by first meta-path finder"))
        for node in ast.walk(tree):
            if id(node) in excluded:
                continue
            if isinstance(node, ast.Import):
                for alias in node.names:
                    include(alias.name)
            elif isinstance(node, ast.ImportFrom):
                parent = package.split(".")
                base = (".".join(parent[:len(parent)-node.level+1])
                        if node.level else "")
                if node.module:
                    base = base+"."+node.module if base else node.module
                include(base)
                for alias in node.names:
                    if alias.name != "*" and base:
                        child = base+"."+alias.name
                        child_path = repository/(child.replace(".", "/")+".py")
                        child_init = repository/(child.replace(".", "/")+"/__init__.py")
                        if child_path.is_file() or child_init.is_file():
                            include(child)
            elif isinstance(node, ast.Call):
                name = getattr(node.func, "attr", getattr(node.func, "id", ""))
                if name == "__import__":
                    require(node.args and isinstance(node.args[0], ast.Constant)
                            and node.args[0].value in standard, "unknown_dynamic_import")
                elif name in ("import_module", "spec_from_file_location"):
                    require(relative in KNOWN_DYNAMIC and name == "spec_from_file_location",
                            "unknown_dynamic_loader:"+relative)
                    dynamic.append(dict(path=relative, line=node.lineno,
                        files=KNOWN_DYNAMIC[relative]))
        if relative in KNOWN_DYNAMIC:
            pending.extend(path.parent/name for name in KNOWN_DYNAMIC[relative])
    return found, dynamic, optional
