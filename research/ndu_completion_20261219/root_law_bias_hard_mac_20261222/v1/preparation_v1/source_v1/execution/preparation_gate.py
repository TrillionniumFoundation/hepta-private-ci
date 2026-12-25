"""Source only: frozen source/publication/runtime/phase-input identity before any preparation import."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys

SCHEMA="hepta.hard-mac.preparation-freeze.v1"


def need(ok,name):
    if not ok:
        raise ValueError(name)


def identity(path):
    path=Path(path)
    need(path.is_absolute() and path.resolve(strict=True)==path,"canonical_identity_file")
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"ordinary_identity_file")
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1<<20),b""):
            h.update(block)
    after=path.lstat()
    fields=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
    need(all(getattr(before,k)==getattr(after,k) for k in fields),"stable_identity_file")
    return dict(bytes=after.st_size,sha256=h.hexdigest())


def inventory(root):
    root=Path(root)
    need(root.is_absolute() and root.resolve(strict=True)==root,"canonical_inventory_root")
    result={}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink() and (path.is_file() or path.is_dir()),"ordinary_closed_inventory")
        if path.is_file():
            result[str(path.relative_to(root))]=identity(path)
    return result


def read_json(path,expected=None,cap=1<<24):
    observed=identity(path)
    need(observed["bytes"]<=cap and (expected is None or observed==expected),"bounded_pinned_JSON")
    raw=Path(path).read_bytes()
    need(identity(path)==observed and len(raw)==observed["bytes"]
         and hashlib.sha256(raw).hexdigest()==observed["sha256"],"complete_JSON_bytes")
    def pairs(items):
        result={}
        for key,value in items:
            need(type(key) is str and key not in result,"unique_JSON_members")
            result[key]=value
        return result
    def invalid(value):
        raise ValueError("nonfinite_JSON:"+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


def save(path,value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(raw)<=1<<24,"bounded_terminal_JSON")
    with Path(path).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())


def load(name,path):
    need(name not in sys.modules,"first_named_frozen_import")
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module


def cache(path):
    path=Path(path)
    need(__debug__ and sys.flags.optimize==0 and sys.flags.isolated==sys.flags.no_site==1
         and sys.flags.dont_write_bytecode==1 and sys.byteorder=="little","fixed_interpreter_flags")
    need(path.is_absolute() and path.parent.resolve(strict=True)==path.parent
         and not path.exists() and not path.is_symlink() and sys.pycache_prefix==str(path),
         "fresh_declared_pycache")
    path.mkdir()


def source(root,freeze_sha,publication,receipt_path,receipt_sha):
    observed=identity(root/"SOURCE_FREEZE.json")
    need(observed["sha256"]==freeze_sha,"fixed_source_freeze")
    frozen=read_json(root/"SOURCE_FREEZE.json",observed)
    need(frozen["schema"]==SCHEMA and frozen["root"]==str(root),"fixed_preparation_root")
    actual=inventory(root)
    need(actual==frozen["files"]|{"SOURCE_FREEZE.json":observed},"complete_source_inventory")
    receipt_identity=identity(receipt_path)
    need(receipt_identity["sha256"]==receipt_sha,"source_publication_receipt_pin")
    receipt=read_json(receipt_path,receipt_identity)
    need(receipt["schema"]=="hepta.hard-mac.preparation-publication.v1"
         and receipt["publication"]==publication==receipt["actual_ref_commit"]
         and type(receipt["actual_ref_exit_code"]) is int and receipt["actual_ref_exit_code"]==0
         and len(publication)==40 and all(c in "0123456789abcdef" for c in publication)
         and receipt["all_content_and_blob_equal"] is True and receipt["files"]==actual,
         "actual_source_full_content_blob_and_normal_ref")
    return frozen,dict(files=actual,publication=publication,receipt=receipt_identity)


def snapshot(root,freeze_sha,publication,receipt_path,receipt_sha,phase,input_receipt,input_sha,
             qualification_receipt=None,qualification_sha=None):
    frozen,source_snapshot=source(root,freeze_sha,publication,receipt_path,receipt_sha)
    need(phase in ("costs","directions","qualification"),"fixed_preparation_phase")
    runtime=read_json(root/"RUNTIME_BINDINGS.json",frozen["files"]["RUNTIME_BINDINGS.json"])
    need(runtime["schema"]=="hepta.hard-mac.stdlib-runtime.v1"
         and runtime["interpreter"]==str(Path(sys.executable).resolve(strict=True)),
         "fixed_preparation_interpreter")
    runtime_seen={path:identity(path) for path in runtime["files"]}
    need(runtime_seen==runtime["files"] and runtime["interpreter"] in runtime_seen,
         "complete_declared_runtime_identity")
    need(not any(os.environ.get(k) for k in ("LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH")),
         "no_unregistered_loader_environment")
    chosen=frozen["phases"][phase]
    need(chosen["child_seconds"]<chosen["owner_seconds"]<chosen["final_seconds"]<chosen["outer_seconds"]
         and all(type(chosen[k]) is int and chosen[k]>0 for k in
                 ("child_seconds","owner_seconds","final_seconds","outer_seconds","memory_bytes",
                  "output_bytes","start_free_bytes","keep_free_bytes")),"ordered_phase_caps")
    config=read_json(root/chosen["config"],frozen["files"][chosen["config"]])
    pins=read_json(root/"INPUT_BINDINGS.json",frozen["files"]["INPUT_BINDINGS.json"])
    expected_inputs={}
    if phase=="costs":
        take=lambda item:{key:item[key] for key in ("bytes","sha256")}
        expected_inputs[str(Path(config["data_path"]))]=take(pins["data"])
        expected_inputs.update({str(Path(config["baseline_root"])/name):pin
                                for name,pin in pins["baseline_files"].items()})
        for seed in (7103,8207,9301):
            label=str(seed)
            expected_inputs[str(Path(config["old_frozen_root"])/"fixed_directions"/
                ("CERTIFICATE_"+label+".json"))]=pins["fixed_gradient_certificates"][label]
            for role in ("actor","generator","checkpoint"):
                expected_inputs[config["models"][label][role]]=take(pins["original_models"][label][role])
    need(chosen["fixed_inputs"]==expected_inputs,"closed_exact_phase_input_inventory")
    actual_inputs={path:identity(path) for path in chosen["fixed_inputs"]}
    need(actual_inputs==chosen["fixed_inputs"],"all_fixed_phase_inputs")
    extra=None
    if phase=="directions":
        observed=identity(input_receipt)
        need(observed["sha256"]==input_sha,"fixed_cost_result_publication_receipt")
        extra=read_json(input_receipt,observed)
        cost_root=Path(config["cost_result_root"])
        need(extra["schema"]=="hepta.hard-mac.cost-publication-receipt.v1","cost_result_receipt_schema")
        for seed in (7103,8207,9301):
            name="COST_"+str(seed)+".json"
            actual_inputs[str(cost_root/name)]=identity(cost_root/name)
            need(actual_inputs[str(cost_root/name)]==extra["files"][name],"all_frozen_cost_vectors")
        actual_inputs[str(input_receipt)]=observed
    else:
        need(input_receipt is None and input_sha is None,"no_unregistered_extra_phase_input")
    if phase!="qualification":
        qualified_pin=identity(qualification_receipt)
        need(qualified_pin["sha256"]==qualification_sha,"qualification_receipt_pin")
        qualified=read_json(qualification_receipt,qualified_pin)
        need(qualified["schema"]=="hepta.hard-mac.qualification-publication.v1"
             and qualified["source_freeze_sha256"]==freeze_sha
             and qualified["source_publication"]==publication
             and qualified["passed"] is True and qualified["all_content_and_blob_equal"] is True
             and qualified["actual_ref_commit"]==qualified["publication"]
             and all(type(qualified[k]) is int and qualified[k]==0 for k in
                 ("child_exit_code","parent_exit_code","actual_H_exit_code","actual_ref_exit_code"))
             and all(qualified[k] is True for k in ("output_complete","output_durable",
                 "terminal_publication_confirmed","stdout_eof","stderr_eof")),
             "actual_qualification_and_normal_ref")
        parent=qualified["parent_result"]
        saved=read_json(Path(parent["path"]),parent["identity"])
        need(saved["passed"] is True and saved["first_error"] is None
             and saved["phase"]=="qualification" and saved["child_exit_code"]==0
             and saved["adopted"]["complete"] is True and saved["adopted"]["final_waitid"]=="ECHILD"
             and saved["source_and_runtime_unchanged"] is True
             and saved["before"]["source"]["publication"]==publication,
             "full_actual_qualification_parent")
        actual_inputs[str(qualification_receipt)]=qualified_pin
        actual_inputs[parent["path"]]=parent["identity"]
    else:
        need(qualification_receipt is None and qualification_sha is None,"no_circular_qualification_receipt")
    return frozen,config,pins,extra,dict(source=source_snapshot,runtime=runtime_seen,inputs=actual_inputs)


def modules(root,runtime_files):
    seen={}
    for name,module in sorted(sys.modules.items()):
        location=getattr(module,"__file__",None)
        if location is None:
            continue
        path=Path(location).resolve(strict=True)
        need(path.is_relative_to(root) or str(path) in runtime_files,"imported_module_in_frozen_closure:"+name)
        seen[name]=str(path)
    need(not any(name=="torch" or name.startswith("torch.") or name=="numpy"
                 or name.startswith("numpy.") for name in seen),"no_scientific_package_import")
    return seen
