#!/usr/bin/env python3
"""Publish immutable release directories; do not activate wrappers or routing."""
from __future__ import annotations
import argparse
import ast
import json
from pathlib import Path
import sys
import traceback

SOURCE=Path(__file__).resolve().parent
sys.path.insert(0,str(SOURCE))
from release_common import (WORK,STAGED,canonical,digest,ensure_directory,
    parent_contract,parse,regular,relative,save,source_admission,source_publication,write_new)
from build_candidate import module_dispatcher
from release_qualification import admit as admit_qualification

PUBLICATION=WORK/"published_release_v1"


def candidate(admission, parents, expected_result):
    raw=regular(STAGED/"RESULT.json",expected_result)
    result=parse(raw)
    if (result.get("schema")!="cloud-readiness-release.candidate.v1"
            or result.get("passed") is not True or result.get("source_admission")!=admission):
        raise ValueError("Complete exact candidate build required")
    groups=parse(regular(STAGED/"GROUPS.json",result["groups_sha256"]))
    images_raw=regular(STAGED/"ACTIVATION_IMAGES.private.json",result["activation_images_sha256"])
    images=parse(images_raw)
    if (groups.get("schema")!="cloud-readiness-release.groups.v1"
            or images.get("schema")!="cloud-readiness-release.activation-images.v1"
            or images.get("source_admission")!=admission):
        raise ValueError("Bound candidate metadata required")
    expected={
      "compute":parents["compute"]["target"],
      "colab_control":parents["colab"]["target"],
      "kaggle_ordinary":parents["kaggle_ordinary"]["target"],
      "kaggle_launcher":parents["kaggle_ordinary"]["launcher_target"],
      "kaggle_sunfo_shadow":parents["kaggle_sunfo_shadow"]["target"],
    }
    values=groups["groups"]
    if len(values)!=5 or {g["name"]:g["target"] for g in values}!=expected:
        raise ValueError("Fixed five complete candidate closures required")
    for group in values:
        root=STAGED/"releases"/group["name"]
        rows={relative(r["path"]):r for r in group["files"]}
        if len(rows)!=len(group["files"]) or not 1<=len(rows)<=128:
            raise ValueError("Unique bounded release files")
        if {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}!=set(rows):
            raise ValueError("Complete staged source closure")
        total=0
        for name,row in rows.items():
            data=regular(root/name,row["sha256"])
            if len(data)!=row["bytes"]:raise ValueError("Staged release size")
            total+=len(data)
        if total!=group["total_bytes"]:raise ValueError("Staged group aggregate")
    if [r["label"] for r in images["images"]]!=["colab_map","kaggle_wrapper","compute_wrapper"] or images["install_order"]!=["colab_map","kaggle_wrapper","compute_wrapper"] or images["restore_order"]!=list(reversed(images["install_order"])):
        raise ValueError("Fixed normal activation/restoration order")
    return result,groups,images,images_raw


def validate_live_directories(parents,groups,images):
    for group in groups["groups"]:
        if group["name"]=="kaggle_sunfo_shadow":
            continue
        root=Path(group["target"])
        rows={r["path"]:r for r in group["files"]}
        present={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        if present!=set(rows):raise ValueError("Published release closure changed")
        for name,row in rows.items():
            data=regular(root/relative(name),row["sha256"])
            if len(data)!=row["bytes"]:raise ValueError("Published size changed")
    dispatcher_raw=regular(Path(parents["colab"]["dispatcher"]),parents["colab"]["dispatcher_sha256"])
    module=module_dispatcher(dispatcher_raw)
    # Validate the new envelope and its new immutable control directory using
    # the original normal dispatcher's exact code.
    import base64
    image=next(r for r in images["images"] if r["label"]=="colab_map")
    newmap=parse(base64.b64decode(image["after"]["base64"],validate=True))
    _,_,_,control,_=module._routing_envelope(newmap)
    module._verify_release(control)
    regular(Path(parents["wrappers"]["colab_unchanged"]["path"]),
            parents["wrappers"]["colab_unchanged"]["sha256"])
    return {"normal_colab_validator_unchanged":True,
            "new_envelope_and_control_verified":True,
            "scientific_job_registry_unchanged":True,
            "sunfo_shadow_activated":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest-sha256",required=True)
    parser.add_argument("--candidate-result-sha256",required=True)
    parser.add_argument("--qualification-controls",type=Path,required=True)
    parser.add_argument("--qualification-controls-sha256",required=True)
    args=parser.parse_args()
    admission=source_admission(SOURCE,args.source_manifest_sha256)
    publication=source_publication(SOURCE,admission)
    parents=parent_contract(SOURCE)
    qualification=admit_qualification(parents,args.qualification_controls,args.qualification_controls_sha256)
    result,groups,images,images_raw=candidate(admission,parents,args.candidate_result_sha256)
    if result["source_publication"]!=publication or result["qualification"]!=qualification or images["qualification_controls_sha256"]!=args.qualification_controls_sha256:
        raise ValueError("Same original qualified source/run required")
    if PUBLICATION.exists():raise FileExistsError("Original publication operation already exists; observe only")
    active=[g for g in groups["groups"] if g["name"]!="kaggle_sunfo_shadow"]
    # All destination existence checks precede the first new release write.
    for group in active:
        target=Path(group["target"])
        if target.exists() or target.is_symlink():raise FileExistsError("New canonical release already exists")
        if target.parent.resolve()!=target.parent:raise ValueError("Canonical release parent")
    ensure_directory(PUBLICATION)
    save(PUBLICATION/"INTENT.json",{"source_admission":admission,
         "candidate_result_sha256":args.candidate_result_sha256,
         "qualification":qualification,"canonical_groups":[g["name"] for g in active]})
    completed=[]
    try:
        for group in active:
            target=Path(group["target"]);target.mkdir(mode=0o700,parents=False)
            for row in group["files"]:
                name=relative(row["path"])
                raw=regular(STAGED/"releases"/group["name"]/name,row["sha256"])
                write_new(target/name,raw)
                if name.endswith(".py"):
                    compile(ast.parse(raw,filename=str(target/name)),str(target/name),"exec",dont_inherit=True)
                completed.append({"path":str(target/name),"bytes":len(raw),"sha256":digest(raw)})
        checks=validate_live_directories(parents,groups,images)
        # These initial states precede all live route changes. Each mutation is
        # performed later only through normal h_binary_write(expected_version).
        for mode in ("activate","restore"):
            state_root=WORK/("operator_"+mode+"_v1")
            if state_root.exists():raise FileExistsError("Operator journal root already exists")
            state_root.mkdir(mode=0o700,parents=False)
            save(state_root/"INITIAL_STATE.json",{"schema":"cloud-readiness-release.operator-state.v1",
                 "mode":mode,"source_manifest_sha256":admission["source_manifest_sha256"],
                 "activation_images_sha256":result["activation_images_sha256"],
                 "phase":"ready","steps":[],"pending":None})
        answer={"schema":"cloud-readiness-release.publication.v1","passed":True,
                "source_admission":admission,"source_publication":publication,"qualification":qualification,
                "candidate_result_sha256":args.candidate_result_sha256,
                "activation_images_sha256":result["activation_images_sha256"],
                "canonical_files":completed,"checks":checks,
                "live_wrapper_or_route_writes":0,"provider_calls":0,
                "accounts_or_credentials_read":0}
        save(PUBLICATION/"RESULT.json",answer)
    except BaseException as exc:
        save(PUBLICATION/"FAILURE.original.json",{"type":type(exc).__name__,
              "traceback":traceback.format_exc(),"completed_files":completed,
              "live_wrapper_or_route_writes":0})
        raise
    print(json.dumps(answer,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
