"""Metadata-only source compile and actual stdlib/startup inventory. No local science import."""
import argparse
import ast
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys

def publish(path,value):
    data=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    descriptor=os.open(Path(path).parent,os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True)
    parser.add_argument("--report",required=True)
    args=parser.parse_args()
    root=Path(args.source)
    local={p.stem for p in root.glob("*.py")}
    imported=set()
    rows=[]
    for path in sorted(root.glob("*.py")):
        raw=path.read_bytes()
        tree=ast.parse(raw.decode("utf-8"),filename=path.name)
        compile(tree,path.name,"exec",dont_inherit=True,optimize=0)
        rows.append({"path":path.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                     "lines":len(raw.splitlines()),"ast_and_compile_only":True})
        for node in ast.walk(tree):
            names=([v.name for v in node.names] if isinstance(node,ast.Import)
                   else [node.module] if isinstance(node,ast.ImportFrom) and node.module else [])
            for name in names:
                top=name.split(".")[0]
                if top not in local:
                    if top not in sys.stdlib_module_names:
                        raise ValueError("undeclared nonstandard import: "+name)
                    imported.add(name)
    prefix=publish(str(args.report)+".AST_PREFIX.json",{
        "status":"source_ast_compile_completed_before_dependency_inventory",
        "source_files":rows,"local_scientific_modules_imported":0,
        "new_numerical_qualification_runs":0})
    environment_lock=json.loads((root/"ENVIRONMENT_LOCK.json").read_bytes())
    startup={row["module"]:row for row in environment_lock["startup_modules"]}
    if len(startup)!=len(environment_lock["startup_modules"]):
        raise ValueError("duplicate startup module identity")
    for name,row in startup.items():
        module=sys.modules.get(name)
        path=getattr(module,"__file__",None)
        if not path:
            raise ValueError("expected normal startup module was not loaded: "+name)
        path=Path(path).resolve()
        data=path.read_bytes()
        actual={"module":name,"path":str(path),"bytes":len(data),
                "sha256":hashlib.sha256(data).hexdigest()}
        if actual!=row:
            raise ValueError("normal startup module identity mismatch: "+name)
    for name in sorted(imported):
        importlib.import_module(name)
    dependencies={}
    builtins=[]
    for name,module in sorted(sys.modules.items()):
        path=getattr(module,"__file__",None)
        if not path:
            builtins.append(name)
            continue
        path=Path(path).resolve()
        if name=="__main__" and path==Path(__file__).resolve():
            continue
        if not path.is_relative_to(Path(sys.base_prefix).resolve()):
            if name not in startup or str(path)!=startup[name]["path"]:
                raise ValueError("loaded dependency outside stdlib prefix without exact startup binding: "+name)
        if path.is_file():
            key=str(path)
            if key not in dependencies:
                data=path.read_bytes()
                dependencies[key]={"path":key,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
                                   "module_names":[]}
            dependencies[key]["module_names"].append(name)
    dependency_lock={"schema":"hepta-frozen-first-passage-dependency-lock-v1",
                     "scope":"Actually imported standard-library and normal distribution-startup Python/native-extension files; no local scientific module imported",
                     "startup_modules":list(startup.values()),
                     "python_executable_sha256":hashlib.sha256(Path(sys.executable).resolve().read_bytes()).hexdigest(),
                     "files":list(dependencies.values()),"builtins_bound_to_python_executable":builtins,
                     "all_transitive_native_dynamic_libraries_hashed":False}
    lock=publish(root/"DEPENDENCY_LOCK.json",dependency_lock)
    result={"status":"source_ast_compile_passed","source_files":rows,"standard_library_imports":sorted(imported),
            "dependency_lock":lock,"ast_prefix_receipt":prefix,"local_scientific_modules_imported":0,
            "new_scientific_matrix_or_model_or_HIA_calls":0,"new_numerical_qualification_runs":0}
    receipt=publish(args.report,result)
    print(json.dumps({"status":result["status"],"python_files":len(rows),"dependency_files":len(dependencies),
                      "report":receipt,"dependency_lock":lock,"scientific_runs":0},sort_keys=True))
if __name__=="__main__":
    main()
