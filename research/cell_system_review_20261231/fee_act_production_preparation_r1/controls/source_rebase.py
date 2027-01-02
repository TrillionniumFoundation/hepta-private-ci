"""Read-only three-way identity audit before any production overlay write."""
import hashlib
from pathlib import Path
import custody as C
import qualification_common as Q

CANONICAL_SHA="29dedbf5ae6dda0900e2b29a1fb88ecdb0f5971f340ac382671a97fd6e695d78"

def image_pin(row):
    return None if row is None else {k:row[k] for k in ("mode","bytes","sha256","git_blob")}

def audit(source,capsule,binding,overlay,inventory,evidence):
    canonical_raw=C.read(capsule/"reference/CANONICAL_SOURCE_CAPSULE_R0.json",4*C.MiB)
    C.need(C.pin(canonical_raw)["sha256"]==CANONICAL_SHA,"exact canonical23 ancestor")
    canonical=C.strict(canonical_raw);old=Q.unique_source_rows(canonical["files"],23)
    proposed=Q.unique_source_rows(overlay["files"],23)
    old_by={r["path"]:r for r in old};new_by={r["path"]:r for r in proposed}
    C.need(set(old_by)==set(new_by),"same explicit23 source paths; no replacement by a dictionary")
    ancestors=C.strict(C.read(capsule/"reference/SOURCE_PARENT_IMAGES_R0.json",4*C.MiB))
    C.need(len(ancestors["files"])==15 and len({r["path"] for r in ancestors["files"]})==15,
           "all15 unique historical parent images")
    for row in ancestors["files"]:
        raw=row["content"].encode()
        C.need(C.encode(image_pin(row))==C.encode(image_pin(old_by[row["path"]]["before"])) and
               C.pin(raw)=={k:row[k] for k in ("bytes","sha256")} and
               hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"],
               "full historical ancestor bytes")
    review_raw=C.read(capsule/"inputs/SOURCE_REBASE_REVIEW.json",2*C.MiB)
    C.need(C.pin(review_raw)["sha256"]==binding["source_merge_review_sha256"],
           "exact separately root-reviewed merge record")
    review=C.strict(review_raw)
    C.need(review["status"]=="root-reviewed" and
        review["method"]=="explicit-three-way-with-full-parents" and
        review["production_parent_commit"]==binding["production_parent_commit"] and
        review["production_parent_tree"]==binding["production_parent_tree"] and
        review["source_overlay_sha256"]==binding["source_overlay_inventory_sha256"],
        "actual selected production parent, never only a substituted base SHA")
    base={r["path"]:r for r in inventory["files"]};observed=[];images=[]
    for name in sorted(old_by):
        historical=old_by[name];row=new_by[name];present=base.get(name)
        C.need(C.encode(image_pin(row["before"]))==C.encode(image_pin(present)),"proposed exact actual parent")
        if present is not None:
            raw=C.read(source/C.relative(name),16*C.MiB)
            C.need(C.pin(raw)=={k:present[k] for k in ("bytes","sha256")},"actual before bytes")
            images.append({**present,"content":raw.decode()})
        else:C.need(not (source/name).exists(),"new source path genuinely absent")
        previous=image_pin(historical["before"]);actual=image_pin(present)
        if previous is None and actual is None:resolution="new-path-reviewed"
        elif previous==actual:resolution="same-parent-reviewed"
        elif previous is None:resolution="new-path-collision-reviewed"
        else:resolution="three-way-reviewed"
        observed.append({"path":name,"historical_before":previous,
            "historical_candidate":image_pin(historical),"production_before":actual,
            "proposed_after":image_pin(row),"resolution":resolution,"reviewed":True})
    C.need(C.encode(review["rows"])==C.encode(observed),"all23 explicit reviewed three-way identities")
    C.save(evidence/"ACTUAL_PRODUCTION_PARENT_IMAGES.json",{
        "schema":"fee-act.production.actual-parent-images.r1","base_commit":inventory["revision"],
        "files":images,"new_paths":sorted(set(new_by)-set(base))},16*C.MiB)
    C.save(evidence/"SOURCE_REBASE_AUDIT.json",{
        "schema":"fee-act.production.source-rebase-audit.r1","review":C.pin(review_raw),
        "canonical":C.pin(canonical_raw),"actual_parent":binding["production_parent_commit"],
        "historical_parents":15,"paths":23,"rows":observed,"candidate_calls":0},2*C.MiB)
