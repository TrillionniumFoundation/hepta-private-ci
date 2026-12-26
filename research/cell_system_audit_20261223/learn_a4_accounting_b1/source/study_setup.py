"""One shared T1 profile and original data-independent schedules."""
import importlib.util
import pathlib
import sys
from bindings import require,pin,pinned,decode,put_json,read,sha,SEEDS
from profile_artifacts import create
from curator_inputs import CuratorInputs
from head_artifacts import initial_from_frozen_schedule

SCHEDULE_SHA="077641050f2b1ac69f8d686302b2f62aa2544cbd30445699f8560db77087c2e0"

def fixed_schedule(root):
    path=pathlib.Path(root)/"references/core/fixed_schedule.py"
    require(sha(read(path,65536))==SCHEDULE_SHA,"original qualified schedule source")
    require("fixed_schedule" not in sys.modules,"single original schedule module")
    spec=importlib.util.spec_from_file_location("fixed_schedule",path)
    require(spec is not None and spec.loader is not None,"fixed schedule loader")
    module=importlib.util.module_from_spec(spec)
    sys.modules["fixed_schedule"]=module
    spec.loader.exec_module(module)
    return module

def prepare(root,source_root,config,modules,*,config_pin,go_pin):
    root=pathlib.Path(root)
    dependency_pin=config["baseline_dependencies"]
    pinned(dependency_pin,65536)
    dependencies=modules["dependency_guard"].activate(dependency_pin["path"],dependency_pin["sha256"])
    dependency_receipt=put_json(root/"ACTUAL_DEPENDENCIES.json",dependencies.provenance,4*1048576)
    schedule=fixed_schedule(source_root)  # Only after the actual frozen NumPy admission.
    schedules={}
    heads={}
    folder=root/"shared"
    folder.mkdir()
    from catalog_setup import prepare as prepare_catalog
    catalog_pin=prepare_catalog(folder,source_root,config,config_pin,go_pin)
    profile_pin=create(folder/"PROFILE.json",study_id=config["study_id"],
        logical_cell_id=config["logical_cell_id"],curator_result_pin=config["curator_result"],
        encoding_files=config["encoding_files"],
        parameter_producer_pin=pin(pathlib.Path(source_root)/"source/head_artifacts.py",65536),
        a2_source_manifest_pin=config["a2_source_manifest"],
        valid_from_ms=config["owner_valid_from_ms"],expires_ms=config["owner_expires_ms"])
    curator=CuratorInputs(config["curator_result"],profile_pin)
    # Catalog contains fixed IDs and hashes, never E labels or feature values.
    catalog=decode(pinned(catalog_pin,1048576))
    require(catalog["original_curator_result"]==config["curator_result"]
            and catalog["labels_in_this_catalog"] is False,"original independent curator catalog")
    for seed in SEEDS:
        schedules[seed]=put_json(folder/f"SCHEDULE_{seed}.json",schedule.schedule(seed),65536)
        heads[seed]=initial_from_frozen_schedule(folder/f"INITIAL_{seed}.head.json",
                                               profile_pin,schedules[seed],seed)
    put_json(root/"SHARED_INPUTS.json",{
        "schema":"hepta.learn.har.a4-shared-inputs.v3","profile":profile_pin,
        "schedules":schedules,"initial_head_files":heads,"baseline_dependency_admission":dependency_receipt,
        "original_catalog":catalog_pin,"normalizers_fitted_here":0,
        "data_independent_schedules":True,"learner_feature_or_label_reads_during_setup":False,
        "independent_curator_label_roles":["V1","V2","E"],
        "curator_Reader_native_calls":0},1048576)
    return {"profile":profile_pin,"curator":curator,"catalog":catalog_pin,"schedules":schedules,"heads":heads,
            "dependencies":dependencies,"dependency_pin":dependency_pin}
