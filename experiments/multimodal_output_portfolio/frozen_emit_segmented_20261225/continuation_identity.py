"""Exact parent, qualification, execution environment and phase admission."""
import hashlib
import importlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys

PARENT_COMMIT = "c718d1cb9052cc2c08ff9c3a0ac72dfecd32dd80"
PARENT_MANIFEST = "e2d5475c24fe6f99f9b4ebb7374c0fd5d94ca06c5b83c88477c682d47476ca0e"
PARENT_QUALIFICATION = "33d99c7451829a046631fead9da163f17f971337939bed3b8613838377b7c32f"
PARENT_RESULT = "eb8bfa9c8beb404afc96320e1dbdb02903f362fd045c72d584354c9560399abb"
EXPECTED_ENVIRONMENT = {
    "python":"3.12.16","numpy":"2.3.5","host":"e531bac72a8d",
    "machine":"x86_64","platform":"Linux-6.18.64-x86_64-with-glibc2.41",
    "executable":"/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python"}
SEGMENT_ITERATIONS = 4

def identity(path):
    raw=Path(path).read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def environment():
    return {"python":platform.python_version(),"numpy":importlib.metadata.version("numpy"),
            "host":platform.node(),"machine":platform.machine(),"platform":platform.platform(),
            "executable":sys.executable}

def check_environment():
    value=environment()
    if value!=EXPECTED_ENVIRONMENT:
        raise ValueError("The qualified exact host/Python/NumPy environment changed")
    return value

def admit_source(root,expected):
    root=Path(root).resolve()
    path=root/"SOURCE_MANIFEST.json"
    if identity(path)["sha256"]!=expected:
        raise ValueError("Complete frozen source manifest differs")
    rows=json.loads(path.read_bytes())["files"]
    for name,row in rows.items():
        p=root/name
        if (Path(name).is_absolute() or ".." in Path(name).parts or p.is_symlink()
                or not p.resolve().is_relative_to(root) or identity(p)!=row):
            raise ValueError("Frozen source member differs: "+name)
    return rows

def verify_phase(root,expected):
    root=Path(root).resolve()
    p=root/"FILE_MANIFEST.json"
    if identity(p)["sha256"]!=expected:
        raise ValueError("Complete prior phase manifest differs")
    rows=json.loads(p.read_bytes())["files"]
    actual={str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual!=set(rows)|{"FILE_MANIFEST.json"}:
        raise ValueError("Prior phase has undeclared or missing originals")
    for name,row in rows.items():
        p=root/name
        if (Path(name).is_absolute() or ".." in Path(name).parts or p.is_symlink()
                or not p.resolve().is_relative_to(root) or identity(p)!=row):
            raise ValueError("Prior phase original differs: "+name)
    return rows

def parent_qualification(root):
    verify_phase(root,PARENT_QUALIFICATION)
    root=Path(root)
    phase=json.loads((root/"PHASE_RECEIPT.json").read_bytes())
    result=json.loads((root/"QUALIFICATION.json").read_bytes())
    if (identity(root/"QUALIFICATION.json")["sha256"]!=PARENT_RESULT
            or phase["status"]!="passed" or phase["complete_source_commit"]!=PARENT_COMMIT
            or phase["source_manifest_sha256"]!=PARENT_MANIFEST or result["status"]!="passed"):
        raise ValueError("The first parent qualification is not the admitted original")
    return {"phase_manifest_sha256":PARENT_QUALIFICATION,
            "qualification":identity(root/"QUALIFICATION.json")}

def load_originals(parent,reference,anchor_path):
    parent=Path(parent).resolve()
    admit_source(parent,PARENT_MANIFEST)
    for name in ("settings","anchor","assessment","recording","projected_search","training"):
        loaded=sys.modules.get(name)
        if loaded is not None and Path(loaded.__file__).resolve()!=parent/(name+".py"):
            raise ValueError("Another scientific module already occupies a parent name")
    sys.path.insert(0,str(parent))
    frozen=importlib.import_module("frozen_reference")
    ref=frozen.load(reference)
    sys.path.insert(0,str(parent))
    anchor=importlib.import_module("anchor").load_anchor(anchor_path,ref)
    return ref,anchor

def binding(source_sha,source_commit,anchor):
    return {"execution_source_manifest_sha256":source_sha,"execution_source_commit":source_commit,
            "parent_source_manifest_sha256":PARENT_MANIFEST,"parent_source_commit":PARENT_COMMIT,
            "anchor_parameter_id":anchor.parameter_id,"anchor_npz_sha256":anchor.input_npz_sha256,
            "parent_qualification_manifest_sha256":PARENT_QUALIFICATION,
            "environment":check_environment()}
