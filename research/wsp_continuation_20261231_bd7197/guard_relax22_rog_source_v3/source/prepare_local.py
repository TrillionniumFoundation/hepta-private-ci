"""Byte-only Root-local configuration preparation; no target imports or calls.
Requires Root-authored true admission and reviewed actual runtime descriptors.
"""
import argparse
import hashlib
import os
from pathlib import Path
import sys
import types

def load_control(path, sha):
    raw = Path(path).read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("CONTROL_SOURCE_PIN")
    module = types.ModuleType("guard_relax22_control"); module.__file__ = str(path)
    sys.modules[module.__name__] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

def main():
    p = argparse.ArgumentParser()
    for key in ("package","control-sha","freeze-sha","original-archive","source-package",
                "runtime-expected","review","admission","external-request","input-root","artifact-root"):
        p.add_argument("--"+key, required=True)
    args = p.parse_args()
    package = Path(args.package)
    C = load_control(package/"source/control.py", args.control_sha)
    C.safe_path(package)
    freeze_raw = C.read(package/"SOURCE_FREEZE.json")
    C.need(C.digest(freeze_raw)["sha256"] == args.freeze_sha, "FROZEN_PACKAGE")
    freeze = C.loads(freeze_raw)
    C.source_check(package, freeze)
    C.read(__file__, freeze["files"]["source/prepare_local.py"])
    paths = {"ORIGINAL_STAGE_A.zip":args.original_archive,
             "SOURCE_PACKAGE.zip":args.source_package,
             "RUNTIME_EXPECTED.json":args.runtime_expected,
             "FINAL_SOURCE_REVIEW.json":args.review, "ROOT_ADMISSION.json":args.admission}
    raw = {name:C.read(path) for name,path in paths.items()}
    C.need(C.digest(raw["ORIGINAL_STAGE_A.zip"]) == C.ORIGINAL_ARCHIVE, "EXACT_OLD_TRAIN_INPUT")
    C.verify_source_package(package, freeze_raw, freeze, raw["SOURCE_PACKAGE.zip"])
    review, admission = C.loads(raw["FINAL_SOURCE_REVIEW.json"]), C.loads(raw["ROOT_ADMISSION.json"])
    C.need(review["review_pass"] is True and admission["scientific_execution_admitted"] is True,
           "ROOT_ALREADY_ADMITTED_PREPARATION_ONLY")
    external_raw = C.read(args.external_request)
    external = C.loads(external_raw)
    C.need(external["execution_id"] == C.KEY
           and external["external_owner"]["kind"] == "ROOT_REVIEWED_LOCAL_TIMEOUT",
           "EXACT_EXTERNAL_REQUEST")
    external_binding = dict(external["external_owner"])
    external_binding["request_sha256"] = C.digest(external_raw)["sha256"]
    C.need(C.same_type_value(admission["external_owner"], external_binding),
           "ROOT_ADMISSION_EXTERNAL_REQUEST")
    root = C.safe_path(args.input_root)
    C.need(not root.exists() and root.parent.is_dir(), "CREATE_ONLY_FIVE_INPUT_ROOT")
    C.need(not (package/"EXECUTION_CONFIG.json").exists()
           and not (package/"ROOT_EXTERNAL_REQUEST.json").exists(), "UNPREPARED_PACKAGE")
    root.mkdir(mode=0o700); C.fsync_dir(root.parent)
    descriptors = {}
    for name in C.INPUT_NAMES:
        descriptors[name] = C.create(root/name, raw[name])
    entry = freeze["files"]["source/entry.py"]
    config = {"schema":"hepta.guard-relax22.execution-config.v2", "execution_id":C.KEY,
              "automatic_retry":False, "resources":C.RESOURCE,
              "private_input_root":str(root), "inputs":descriptors,
              "source_freeze_sha256":args.freeze_sha, "entry_path":str(package/"source/entry.py"),
              "entry_source_bytes":entry["bytes"], "entry_source_sha256":entry["sha256"],
              "artifact_root":str(C.safe_path(args.artifact_root)),
              "external_owner":external_binding}
    C.create(package/"ROOT_EXTERNAL_REQUEST.json", external_raw)
    cfg_raw = C.json_bytes(config)
    desc = C.create(package/"EXECUTION_CONFIG.json", cfg_raw)
    C.bind(package, desc["sha256"])
    C.fsync_dir(package)
    print(C.json_bytes({"schema":"hepta.guard-relax22.preparation.v2",
        "execution_id":C.KEY, "config":desc, "inputs":descriptors,
        "target_imports":0, "target_calls":0, "science_launched":False,
        "root_execution_required":True}).decode("ascii"),end="",flush=True)

if __name__ == "__main__":
    raise SystemExit(main())
