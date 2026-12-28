"""Standard-library source bootstrap; no numerical imports in verification."""
from pathlib import Path
import hashlib,json,sys
import gc_runtime_contract as R

def inventory(root,expected_sha):
    root=Path(root).resolve(strict=True)
    raw=(root/"SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha:raise ValueError("Complete manifest identity")
    mf=json.loads(raw)
    for name,pin in mf["files"].items():
        p=Path(name)
        if p.is_absolute() or ".." in p.parts or (root/p).is_symlink():
            raise ValueError("Immutable regular relative source")
        data=(root/p).read_bytes()
        if len(data)!=pin["bytes"] or hashlib.sha256(data).hexdigest()!=pin["sha256"]:
            raise ValueError("Source differs: "+name)
    actual={p.relative_to(root).as_posix() for p in root.rglob("*.py")}
    if actual!={p for p in mf["files"] if p.endswith(".py")}:
        raise ValueError("No unmanifested Python source in the complete dependency closure")
    return {"source_manifest_sha256":expected_sha,"members":len(mf["files"]),"candidate_imports":0}

def configure(root,expected_sha):
    root=Path(root).resolve(strict=True)
    new=inventory(root,expected_sha)
    active=root/"dependencies/active";joint=active/"dependencies/joint"
    old=inventory(active,R.ACTIVE_SOURCE);j=inventory(joint,R.JOINT_SOURCE)
    paired=inventory(joint/"dependencies/paired",R.PAIRED_SOURCE)
    paths=[root/"source",active/"source",joint/"source",joint/"dependencies/h2",
        joint/"dependencies/paired/source",joint/"dependencies/paired/dependencies/lower/source",
        joint/"dependencies/paired/dependencies/shared",joint/"dependencies/paired/dependencies/direct",
        joint/"dependencies/paired/dependencies/base/runner",joint/"dependencies/paired/dependencies/base/research",
        joint/"dependencies/paired/dependencies/base/core",joint/"dependencies/paired/dependencies/base/vendor"]
    expected={}
    for directory in paths:
        for p in sorted(directory.glob("*.py")):expected.setdefault(p.stem,p)
    for name,p in expected.items():
        loaded=sys.modules.get(name)
        if loaded is not None and Path(getattr(loaded,"__file__","")).resolve()!=p.resolve():
            raise ValueError("Already imported incompatible module "+name)
    for p in reversed(paths):sys.path.insert(0,str(p))
    sys.dont_write_bytecode=True
    return {"new":new,"active":old,"joint":j,"paired":paired,
        "no_candidate_import_by_bootstrap":True}

