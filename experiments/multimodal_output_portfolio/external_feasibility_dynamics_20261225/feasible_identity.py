"""Pure-stdlib source/phase admission before scientific imports."""
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys
from feasible_config import (PROFILE,PARENT_MANIFEST,CONTINUATION_MANIFEST,FIT_FILE_SHA256,
                             QUALIFICATION_INPUT_SHA256)
CONTINUATION_COMMIT="2552ae17837f4bed220e63d180e86c56d2c9bd08"

def identity(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""):h.update(block)
    return {"bytes":Path(path).stat().st_size,"sha256":h.hexdigest()}

def admit_source(root,expected):
    root=Path(root).resolve();manifest=root/"SOURCE_MANIFEST.json"
    if not re.fullmatch("[0-9a-f]{64}",expected) or identity(manifest)["sha256"]!=expected:
        raise ValueError("Complete expected source manifest differs")
    rows=json.loads(manifest.read_bytes())["files"]
    if {p.name for p in root.iterdir() if p.is_file()}!=set(rows)|{"SOURCE_MANIFEST.json"}:
        raise ValueError("Complete source file set differs")
    for name,row in rows.items():
        p=root/name
        if Path(name).name!=name or p.is_symlink() or identity(p)!=row:
            raise ValueError("Frozen source member differs: "+name)
    return rows

def continuation(root):
    root=Path(root).resolve();admit_source(root,CONTINUATION_MANIFEST)
    loaded=sys.modules.get("continuation_identity")
    if loaded is not None and Path(loaded.__file__).resolve()!=root/"continuation_identity.py":
        raise ValueError("A different continuation identity module is already loaded")
    sys.path.insert(0,str(root))
    return importlib.import_module("continuation_identity")

def preflight(plan):
    if plan["mode"] not in ("qualification_continuation","segment","assemble","selection","evaluation"):
        raise ValueError("Unknown explicit phase")
    admit_source(Path(__file__).resolve().parent,plan["source_manifest_sha256"])
    admit_source(plan["parent_source"],PARENT_MANIFEST)
    old=continuation(plan["continuation_source"])
    old.check_environment()
    if not re.fullmatch("[0-9a-f]{40}",plan["source_commit"]):
        raise ValueError("The complete published source pin is required")
    parent=old.parent_qualification(plan["parent_qualification"])
    for label in ("qualification","previous","training","selection"):
        if label in plan:old.verify_phase(plan[label],plan[label+"_sha256"])
    for item in plan.get("segments",[]):old.verify_phase(item["path"],item["sha256"])
    reuse=None
    if plan["mode"]=="qualification_continuation":
        from qualification_reuse import admit
        reuse=admit(plan["first_failed_phase"],plan["first_failed_source"],
                    Path(__file__).resolve().parent,plan["source_manifest_sha256"],old)
        if identity(plan["qualification_input"])["sha256"]!=QUALIFICATION_INPUT_SHA256:
            raise ValueError("The exact old qualification NPY differs")
    if plan["mode"]=="segment":
        if type(plan.get("segment_index")) is not int or not 1<=plan["segment_index"]<=16:
            raise ValueError("Segment index must be 1..16")
        if identity(plan["fit_file"])["sha256"]!=FIT_FILE_SHA256:
            raise ValueError("The exact original fit NPY differs")
    return old,parent,reuse

def load(plan,old):
    reference,anchor=old.load_originals(plan["parent_source"],plan["reference"],plan["anchor"])
    sys.path.insert(0,str(Path(plan["continuation_source"]).resolve()))
    sys.path.insert(0,str(Path(plan["parent_source"]).resolve()))
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    bound=old.binding(plan["source_manifest_sha256"],plan["source_commit"],anchor)
    bound.update(method_profile=PROFILE,continuation_source_manifest_sha256=CONTINUATION_MANIFEST,
        continuation_source_commit=CONTINUATION_COMMIT,original_fit_npy_sha256=FIT_FILE_SHA256,
        original_qualification_input_npy_sha256=QUALIFICATION_INPUT_SHA256)
    return reference,anchor,bound

