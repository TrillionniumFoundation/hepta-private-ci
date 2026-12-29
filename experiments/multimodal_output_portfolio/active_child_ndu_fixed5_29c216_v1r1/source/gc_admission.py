"""Actual source, root authorization and fixed original environment admission."""
from pathlib import Path
import json
import gc_runtime_contract as R
import gc_bootstrap
import gc_io as io

def admit(root,source_sha,binding_path,binding_sha):
    root=Path(root).resolve(strict=True)
    if str(root)!=R.SOURCE_ROOT:raise ValueError("New isolated fixed source namespace")
    sources=gc_bootstrap.configure(root,source_sha)
    raw=io.read_file(binding_path,R.META_CAP)
    if io.sha(raw)!=io.digest(binding_sha):raise ValueError("Full root binding original")
    b=io.read_json(binding_path,R.META_CAP)
    keys={"schema","profile","source_manifest_sha256","normal_key","output_root",
          "resources","publication_commit","root_review","no_retry","automatic_adoption","study_scope"}
    if (set(b)!=keys or b["schema"]!="ndu.active-child-C0.root-binding.v1"
        or b["profile"]!=R.PROFILE or b["source_manifest_sha256"]!=source_sha
        or b["normal_key"]!=R.KEY or b["output_root"]!=R.OUTPUT_ROOT
        or b["resources"]!=R.resources() or b["no_retry"] is not True or b["automatic_adoption"] is not False
        or b["study_scope"]!="exposed-development-target-free-connected-graph-qualification"
        or type(b["publication_commit"]) is not str or len(b["publication_commit"])!=40
        or any(c not in "0123456789abcdef" for c in b["publication_commit"])):
        raise ValueError("Root-authorized finite new profile; no global-first/holdout claim")
    review=io.read_json(b["root_review"]["path"],R.META_CAP,b["root_review"])
    if (review.get("schema")!="ndu.active-child-C0.root-review.v1"
        or review.get("source_manifest_sha256")!=source_sha or review.get("publication_commit")!=b["publication_commit"]
        or review.get("source_review_passed") is not True
        or review.get("fixed_five_N2_qualification_authorized") is not True
        or review.get("exact_ROG_environment_and_resources_admitted") is not True
        or review.get("same_saved_development_only") is not True
        or review.get("new_target_release_authorized") is not False):
        raise ValueError("Actual separate root review, not a template or prior-profile approval")
    pf=review["preflight"];preflight=io.read_json(pf["path"],R.META_CAP,pf)
    inputs=io.read_json(root/"metadata/INPUT_FILES.json",R.META_CAP)["files"]
    if (preflight.get("schema")!="ndu.active-child-C0.readonly-preflight.v1"
        or preflight.get("passed") is not True or preflight.get("error") is not None
        or preflight.get("source_manifest_sha256")!=source_sha
        or len(preflight.get("files",()))!=24 or len(inputs)!=24
        or preflight.get("model_codec_native_calls")!=0
        or preflight.get("new_target_payload_reads")!=0
        or preflight.get("selected_NPY_member_bytes",R.SELECTED_NPY_CAP+1)>R.SELECTED_NPY_CAP):
        raise ValueError("Same actual twenty-four-file preflight")
    for i,(actual,declared) in enumerate(zip(preflight["files"],inputs)):
        if (actual.get("index")!=i or actual.get("role")!=declared["role"] or actual.get("file")!=declared["file"]
            or actual.get("actual")!={k:declared["file"][k] for k in ("bytes","sha256")}
            or actual.get("passed") is not True):
            raise ValueError("Every original input/native identity")
    import hl_admission
    paired=root/"dependencies/active/dependencies/joint/dependencies/paired"
    historical=hl_admission.prerequisites(paired)
    env=hl_admission.environment(paired)
    return {"run_identity":io.sha(raw),"binding":b,"sources":sources,"root_review":review,
        "preflight":preflight,"historical":historical,"environment":env,
        "root_binding_pin":io.pin(raw),"prior_profiles_are_not_this_run":True}

def imported_numpy(report):
    import numpy as np
    lock=report["environment"]["lock"]
    if np.__version__!=lock["numpy_version"] or Path(np.__file__).resolve()!=Path(lock["numpy_origin"]).resolve():
        raise ValueError("Actual original NumPy origin/version")
    return {"version":np.__version__,"origin":str(Path(np.__file__).resolve())}

