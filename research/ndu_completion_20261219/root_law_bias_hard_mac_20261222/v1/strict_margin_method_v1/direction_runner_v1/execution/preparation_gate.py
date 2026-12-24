"""Source only: frozen source/publication/runtime/phase-input identity before any preparation import."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys

SCHEMA="hepta.strict-margin.direction-freeze.v1"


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
         and sys.flags.dont_write_bytecode==1 and sys.byteorder=="little"
         and sys.float_info.radix==2 and sys.float_info.mant_dig==53 and sys.float_info.max_exp==1024,
         "fixed_interpreter_flags_and_binary64")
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


def terminal(receipt,name):
    need(all(type(receipt[k]) is int and receipt[k]==0 for k in
             ("child_exit_code","parent_exit_code","actual_H_exit_code","actual_ref_exit_code"))
         and all(receipt[k] is True for k in ("output_complete","output_durable",
             "terminal_publication_confirmed","stdout_eof","stderr_eof"))
         and receipt["all_content_and_blob_equal"] is True
         and receipt["actual_ref_commit"]==receipt["publication"]
         and type(receipt["publication"]) is str and len(receipt["publication"])==40
         and all(c in "0123456789abcdef" for c in receipt["publication"]),name)


def snapshot(root,freeze_sha,publication,receipt_path,receipt_sha,phase,input_receipt,input_sha,
             qualification_receipt=None,qualification_sha=None):
    frozen,source_snapshot=source(root,freeze_sha,publication,receipt_path,receipt_sha)
    need(phase=="directions","fixed_three_seed_direction_phase")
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
    take=lambda item:{key:item[key] for key in ("bytes","sha256")}
    need(config["schema"]=="hepta.strict-margin.direction-inputs.v1"
         and config["seeds"]==[7103,8207,9301] and config["steps"]==list(range(8))
         and set(config["references"])=={"7103","8207","9301"}
         and pins["schema"]=="hepta.strict-margin.direction-bindings.v1","fixed_seed_and_slot_protocol")
    previous=pins["original_direction_receipt"];parent_pin=pins["original_parent_result"]
    qualifier=pins["qualifier"];qpin=qualifier["source_freeze"]
    expected_inputs={item["path"]:take(item) for item in config["references"].values()}
    expected_inputs.update({item["path"]:take(item) for item in (previous,parent_pin,qpin)})
    need(chosen["fixed_inputs"]==expected_inputs,"closed_exact_phase_input_inventory")
    actual_inputs={path:identity(path) for path in chosen["fixed_inputs"]}
    need(actual_inputs==chosen["fixed_inputs"],"all_fixed_phase_inputs")
    need(str(input_receipt)==previous["path"] and input_sha==previous["sha256"],
         "fixed_original_direction_receipt_argument")
    old=read_json(input_receipt,take(previous))
    terminal(old,"actual_saved_reference_preparation_and_publication")
    need(old["schema"]=="hepta.hard-mac.direction-publication-receipt.v1"
         and old["publication"]==config["direction_publication"]==pins["original_result_publication"]
         and old["complete_direction_preparation"] is True and old["source_and_runtime_unchanged"] is True
         and old["kernel_final_waitid"]=="ECHILD" and old["parent_result"]==take(parent_pin)
         and old["parent_result_path"]==parent_pin["path"],"saved_reference_provenance")
    parent=read_json(Path(parent_pin["path"]),take(parent_pin))
    need(parent["passed"] is True and parent["first_error"] is None and parent["phase"]=="directions"
         and type(parent["child_exit_code"]) is int and parent["child_exit_code"]==0
         and parent["adopted"]["complete"] is True and parent["adopted"]["final_waitid"]=="ECHILD"
         and parent["source_and_runtime_unchanged"] is True and parent["before"]==parent["after"]
         and parent["before"]["source"]["publication"]==old["source_publication"],
         "complete_saved_reference_parent")
    for seed in (7103,8207,9301):
        need(old["files"]["CERTIFICATE_"+str(seed)+".json"]==take(config["references"][str(seed)]),
             "original_complete_reference_identity")
    qfreeze=read_json(Path(qpin["path"]),take(qpin))
    need(qfreeze["schema"]=="hepta.strict-margin.qualification-freeze.v1"
         and qfreeze["root"]==qualifier["source_root"],"fixed_qualification_source_identity")
    qactual=qfreeze["files"]|{"SOURCE_FREEZE.json":take(qpin)}
    for name,pin in qualifier["shared_files"].items():
        need(frozen["files"][name]==pin==qactual[name],"same_qualified_kernel_or_runtime_bytes")
    qreceipt_pin=identity(qualification_receipt)
    need(qreceipt_pin["sha256"]==qualification_sha,"actual_qualification_receipt_pin")
    qualified=read_json(qualification_receipt,qreceipt_pin)
    terminal(qualified,"actual_qualification_terminal_and_publication")
    need(qualified["schema"]=="hepta.strict-margin.qualification-publication.v1"
         and qualified["passed"] is True and qualified["source_freeze_sha256"]==qpin["sha256"],
         "successful_fixed_qualification_source")
    qp=qualified["parent_result"]
    need(qp["path"]==qualifier["parent_result_path"],"fixed_actual_qualification_parent_path")
    saved=read_json(Path(qp["path"]),qp["identity"])
    need(saved["schema"]=="hepta.strict-margin.qualification-parent.v1"
         and saved["passed"] is True and saved["first_error"] is None and saved["phase"]=="qualification"
         and type(saved["child_exit_code"]) is int and saved["child_exit_code"]==0
         and saved["adopted"]["complete"] is True and saved["adopted"]["final_waitid"]=="ECHILD"
         and saved["source_and_runtime_unchanged"] is True and saved["before"]==saved["after"]
         and saved["before"]["source"]["publication"]==qualified["source_publication"]
         and saved["before"]["source"]["files"]==qactual and saved["before"]["runtime"]==runtime_seen
         and saved["verification"]["cases"]==qualifier["required_cases"]==34
         and saved["verification"]["new_LP_solves"]==0 and saved["verification"]["new_models"]==0
         and saved["verification"]["real_seed_inputs_read"]==0,"full_actual_34_case_qualification")
    actual_inputs[str(qualification_receipt)]=qreceipt_pin
    actual_inputs[qp["path"]]=qp["identity"]
    return frozen,config,pins,old,dict(source=source_snapshot,runtime=runtime_seen,inputs=actual_inputs)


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
