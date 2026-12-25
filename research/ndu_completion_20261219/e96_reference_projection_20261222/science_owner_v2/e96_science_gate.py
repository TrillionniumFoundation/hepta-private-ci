"""Fixed science admission; reuses the published byte-reader and finite-owner gate."""
import hashlib
import json
import os
from pathlib import Path
import sys
import types
from e96_qual_owner_io import inventory,need,save
import e96_qual_owner_gate as prior

BASE = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1")
SOURCE,HELPERS = BASE/"science_owner_review_v2",BASE/"qualification_owner_review_v2"
OUTPUT = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-result-282018167c22-v1")
QUALIFIED = Path("/home/qian-qi/.cache/ndu-e96-qualification-result-282018167c22-v1")
AUTH = BASE/"science_owner_authorization_v1/AUTHORIZATION.json"
KEY = "ndu-e96-reference-projection-282018167c22-v1"
TORCH_VIRTUAL_SOURCES = (
    ("classes","_Classes",1786,"0db3dc302e28fd085065ea2883ce33fa4af406b9fd1439f2a431f053e9a764b9"),
    ("ops","_Ops",67363,"55e4d9a86949d4960649283a43d2a09e20340f7d5fd8e83621646be5806cd72a"))
COMMITS = dict(core="dcdbfe219e814d54764bbdeb46e783eecafddba5",
    driver="c2aef8cc4bd5e3f87258fdf5a912a8292b54710e",
    qualification="a1f87e3b82ac7da1ac27660ea88b95fa79669613",
    qualification_owner="18c340f40bdcfb242d551d877fec7113ba9a0feb")


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def load(name,path,raw):
    need(name not in sys.modules,"first_science_helper:"+name)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw,str(path),"exec"),vars(module))
    return module


class Metadata:
    def __init__(self,cap):
        self.cap,self.reserved,self.completed,self.files = cap,0,0,{}
    def write(self,path,value):
        size = len(encoded(value))
        need(str(path) not in self.files and size <= 2 << 20
             and self.reserved+size <= self.cap,"science_metadata_write_cap")
        self.reserved += size
        self.files[str(path)] = dict(reserved=size,complete=False)
        pin = save(path,value)
        need(pin["bytes"] == size,"canonical_metadata_size")
        self.files[str(path)].update(complete=True,**pin)
        self.completed += size
        return pin
    def report(self):
        return dict(reserved_bytes=self.reserved,completed_bytes=self.completed,
            cap=self.cap,files=self.files,scope="Reservations include failed writes; partial bytes remain in final inventory.")


def source(book,own_pin,closure):
    manifest,pin = book.json(SOURCE/"SOURCE_MANIFEST.json",own_pin)
    need(manifest["schema"] == "hepta.e96.science-owner-source.v1","science_owner_schema")
    expected = {n:{k:v[k] for k in ("bytes","sha256")} for n,v in manifest["files"].items()}
    expected["SOURCE_MANIFEST.json"] = pin
    observed = inventory(SOURCE,book.checkpoint,1 << 20,64)
    need(set(observed["files"]) == set(expected),"complete_science_owner_source")
    own = {}
    for name,wanted in sorted(expected.items()):
        need("/" not in name and name not in (".",".."),"flat_science_owner_source")
        own[name] = book.read(SOURCE/name,wanted)
    bundles = {k:prior.bundle(book,v) for k,v in closure["bundles"].items()}
    old = {name:book.read(Path(row["path"]),row) for name,row in closure["legacy"].items()}
    return dict(owner=own,bundles=bundles,legacy=old)


def runtime(book,retained,extra,restoration):
    expected = next(v for v in retained["packages"]["torch"]["files"] if v["path"]
        == str(prior.SITE/"torch/lib/libc10.so"))
    need(restoration["schema"] == "hepta.e96.runtime-single-file-restoration.v1"
         and restoration["path"] == expected["path"]
         and type(restoration["original_nlink"]) is type(restoration["current_nlink"]) is int
         and restoration["original_nlink"] == 3 and restoration["current_nlink"] == 1
         and restoration["identity"] == {k:expected[k] for k in ("bytes","sha256")},
         "explicit_single_file_runtime_revision")
    terminal(restoration["actual_H"])
    numpy_stdlib = prior.runtime(book,retained,extra)
    need(retained["packages"]["torch"]["version"] == "2.14.0+cpu","fixed_CPU_Torch_version")
    observed = {}
    for row in retained["packages"]["torch"]["files"]:
        for link in row.get("links",[]):
            need(os.readlink(link["path"]) == link["target"],"fixed_Torch_link")
        path = Path(row["path"])
        need(str(path.resolve(strict=True)) == row["resolved"],"fixed_Torch_resolution")
        links = 1  # Explicit restored libc10 file; original nlink=3 is retained only as history.
        observed[row["path"]] = book.read(Path(row["resolved"]),row,512 << 20,nlink=links)
        for link in row.get("links",[]):
            need(os.readlink(link["path"]) == link["target"],"unchanged_Torch_link")
        need(str(path.resolve(strict=True)) == row["resolved"],"unchanged_Torch_resolution")
    virtual_sources = {}
    for attr,kind,size,digest in TORCH_VIRTUAL_SOURCES:
        path = prior.SITE/"torch"/("_"+attr+".py")
        virtual_sources[str(path)] = book.read(path,dict(bytes=size,sha256=digest))
    return dict(numpy_stdlib=numpy_stdlib,torch=observed,virtual_sources=virtual_sources,
        libc10_restoration=restoration,
        scope="Same fourteen byte pins and 703 stdlib/RNG files, plus two exact Torch alias-owner sources; restored libc10 has explicit nlink=1. Not every loaded dependency.")


def terminal(value):
    need(type(value) is dict and type(value["job_id"]) is str and value["job_id"]
         and type(value["exit_code"]) is int and value["exit_code"] == 0
         and value["state"] == "succeeded" and value["timed_out"] is False
         and all(value[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed")),
         "root_observed_actual_prerequisite_terminal")
    for name in ("stdout","stderr"):
        stream = value[name]
        need(stream["eof"] is True and type(stream["bytes"]) is int and stream["bytes"] >= 0,
             "root_observed_prerequisite_both_EOF")


def authorize(book,auth,closure,own_pin):
    need(auth["schema"] == "hepta.e96.science-owner-authorization.v1"
         and auth["stage"] == "same_STEP600_96_reference_columns"
         and auth["idempotency_key"] == KEY and auth["run_root"] == str(OUTPUT)
         and auth["scientific_stage_authorized"] is True,"explicit_single_science_authorization")
    need(set(auth["publications"]) == {"science_owner","qualification_actual",*COMMITS},"all_source_publications")
    prior.publication(auth["publications"]["science_owner"],own_pin["sha256"])
    for name,commit in COMMITS.items():
        prior.publication(auth["publications"][name],closure["bundles"][name]["manifest"]["sha256"],commit)
    qualified = auth["qualification"]
    fixed = closure["qualification_actual"]
    need(all(qualified[k] == fixed[k] for k in ("owner_result","result","manifest"))
         and qualified["actual_H"]["job_id"] == fixed["job_id"]
         and qualified["actual_H"]["request_digest"] == fixed["request_digest"],
         "same_actual_qualification_instance")
    prior.publication(auth["publications"]["qualification_actual"],fixed["manifest"]["sha256"],
                      "a9e12eb9de6a667a3f5a2633236d7d6837b7c056")
    need(qualified["root"] == str(QUALIFIED),"same_fixed_qualification_root")
    terminal(qualified["actual_H"])
    actual,pin = book.json(QUALIFIED/"OWNER_RESULT.json",qualified["owner_result"],2 << 20)
    result,result_pin = book.json(QUALIFIED/"RESULT.json",qualified["result"],4 << 20)
    manifest,manifest_pin = book.json(QUALIFIED/"MANIFEST.json",qualified["manifest"])
    need(manifest["files"]["OWNER_RESULT.json"] == pin and manifest["files"]["RESULT.json"] == result_pin
         and actual["schema"] == "hepta.e96.qualification-owner-result.v1" and actual["passed"] is True
         and actual["qualification_called"] is True and actual["failure"] is None
         and actual["saved_verification"]["passed"] is True
         and result["passed"] is True and result["failure"] is None,"actual_saved_60_case_prerequisite")
    need(actual["source_before"]["owner"]["SOURCE_MANIFEST.json"]
         == closure["bundles"]["qualification_owner"]["manifest"]
         and actual["source_before"] == actual["source_after"]
         and actual["runtime_before"] == actual["runtime_after"],"same_qualified_sources_and_runtime")
    return dict(owner_result=pin,result=result_pin,manifest=manifest_pin,
        actual_H=qualified["actual_H"],scope="Actual terminal was read by Root; this process checks its pinned projection and saved results.")


def import_paths(closure,original):
    old = Path(closure["legacy"]["model.py"]["path"]).parent
    return [closure["bundles"][k]["root"] for k in ("driver","core")]+[
        str(old.parent),str(old),*original,str(prior.SITE)]


def virtual_modules():
    observed = {}
    torch = sys.modules["torch"]
    need(type(torch) is types.ModuleType,"ordinary_Torch_owner_module")
    for attr,kind,size,digest in TORCH_VIRTUAL_SOURCES:
        name,owner_name,sentinel = "torch."+attr,"torch._"+attr,"_"+attr+".py"
        module,owner = sys.modules[name],sys.modules[owner_name]
        need(type(owner) is types.ModuleType and vars(owner).get("__name__") == owner_name,
             "ordinary_Torch_alias_source_module:"+name)
        cls = vars(owner).get(kind)
        need(type(cls) is type and type(module) is cls
             and cls.__module__ == owner_name and cls.__name__ == cls.__qualname__ == kind,
             "exact_Torch_virtual_type:"+name)
        need(vars(module).get("__name__") == name
             and vars(cls).get("__file__") == sentinel and module.__file__ == sentinel,
             "exact_Torch_virtual_name_and_sentinel:"+name)
        need(vars(torch).get(attr) is module and vars(owner).get(attr) is module,
             "same_Torch_virtual_sysmodules_torch_and_owner:"+name)
        path = Path(vars(owner)["__file__"]).resolve(strict=True)
        need(path == prior.SITE/"torch"/sentinel,"actual_Torch_virtual_owner_path:"+name)
        observed[name] = dict(kind="fixed_Torch_virtual_alias",owner_module=owner_name,
            owner_source=str(path),type_name=kind,name=name,file_sentinel=sentinel,
            three_object_identities_equal=True)
    return observed


def modules(closure,expected_paths,science):
    need(sys.path == expected_paths and "sitecustomize" not in sys.modules
         and "usercustomize" not in sys.modules,"fixed_science_module_search_path")
    allowed = {str(Path(v["path"])) for v in closure["legacy"].values()}
    roots = [SOURCE,*[Path(v["root"]) for v in closure["bundles"].values()]]
    virtual = virtual_modules() if science else {}
    observed = {}
    for name,module in sorted(sys.modules.items()):
        need(not (name == "qualify_e96" or name.startswith("e96_qualification_")),
             "qualification_not_reexecuted")
        if name in virtual:
            observed[name] = virtual[name]
            continue
        value = getattr(module,"__file__",None)
        if value is None:
            continue
        path = Path(value).resolve(strict=True)
        need(path.is_relative_to(prior.STDLIB) or path.is_relative_to(prior.SITE)
             or str(path) in allowed or any(path.is_relative_to(root) for root in roots),
             "declared_science_module_origin:"+name)
        observed[name] = str(path)
    if science:
        for name,version in (("numpy","2.3.5"),("torch","2.14.0+cpu")):
            module = sys.modules[name]
            need(module.__version__ == version and Path(module.__file__).resolve(strict=True)
                 == prior.SITE/name/"__init__.py","actual_numerical_entry:"+name)
        for name in ("model","pinned_inputs","reference_graph","forward_ledger","exact_law"):
            need(observed[name] == closure["legacy"][name+".py"]["path"],"actual_legacy_import:"+name)
        for name in ("e96_driver","e96_fit","e96_arrays","e96_input_io","e96_io","e96_model_inputs","e96_work"):
            need(observed[name] == str(Path(closure["bundles"]["driver"]["root"])/(name+".py")),
                 "actual_driver_import:"+name)
        for name in ("e96_arithmetic","e96_cost","e96_projection","e96_reference"):
            need(observed[name] == str(Path(closure["bundles"]["core"]["root"])/(name+".py")),
                 "actual_core_import:"+name)
    else:
        need("numpy" not in sys.modules and "torch" not in sys.modules,"metadata_owner_has_no_model_import")
    return observed


def scientific_files():
    names = {"E96_RESERVATION.json","INPUT_ORDER.json","RESULT.json"}
    for seed in (7103,8207,9301):
        names |= {str(seed)+"/"+name for name in ("E96_RESERVATION.json",
            "E96_REFERENCE_VALUES.npz","E96_COST_EXTENSION.json","E96_PROJECTION.json",
            "E96_REFERENCE_TRACE.jsonl.gz")}
    need(len(names) == 18,"fixed_science_file_set")
    return names


def initial(book,own_pin):
    manifest,_ = book.json(SOURCE/"SOURCE_MANIFEST.json",own_pin)
    closure,_ = book.json(SOURCE/"SOURCE_CLOSURE.json",manifest["files"]["SOURCE_CLOSURE.json"])
    retained,_ = book.json(HELPERS/"RETAINED_RUNTIME.json",
        closure["bundles"]["qualification_owner"]["files"]["RETAINED_RUNTIME.json"])
    extra,_ = book.json(HELPERS/"RETAINED_RUNTIME_EXTRA.json",
        closure["bundles"]["qualification_owner"]["files"]["RETAINED_RUNTIME_EXTRA.json"])
    need(list(sys.path) == extra["startup_sys_path"],"fixed_initial_science_owner_path")
    return manifest,closure,retained,extra
