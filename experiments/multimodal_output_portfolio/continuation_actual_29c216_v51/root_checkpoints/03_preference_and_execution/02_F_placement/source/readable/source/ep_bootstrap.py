"""Fixed local source admission for the separate CPU projection interface."""
from hashlib import sha256
import importlib
import json
import os
from pathlib import Path
import stat
import sys
import re

MODULES = ("n4_fraction", "n4_return_pack", "n4_retention", "n4_return_reader", "erp_words", "fresh_tensor_words",
           "fresh_model_admission", "neural_media_codecs", "prior_encode_epic64")
OWN_MODULES = ("ep_bootstrap", "ep_boundary", "ep_recording", "ep_projection",
               "ep_readback", "ep_replay", "ep_replay_readback", "ep_entry", "ep_environment")

def parse(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError("Duplicate metadata key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def checked_file(path, expected=None, cap=4 << 20):
    if expected is not None and (type(expected) is not dict or set(expected) != {'bytes', 'sha256'}
            or type(expected['bytes']) is not int or expected['bytes'] < 0
            or type(expected['sha256']) is not str
            or re.fullmatch('[0-9a-f]{64}', expected['sha256']) is None):
        raise ValueError('Exact typed original file pin')
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path or path.is_symlink():
        raise ValueError("Canonical local source/file path")
    with path.open("rb") as handle:
        first = os.fstat(handle.fileno())
        if not stat.S_ISREG(first.st_mode) or first.st_nlink != 1 or first.st_size > cap:
            raise ValueError("Bounded single-link source file")
        raw = handle.read(cap + 1)
        last = os.fstat(handle.fileno())
    token = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    if token(first) != token(last) or len(raw) != first.st_size:
        raise ValueError("Source changed while reading")
    if expected is not None and {"bytes": len(raw), "sha256": sha256(raw).hexdigest()} != expected:
        raise ValueError("Exact source/file identity")
    return raw

def admit(package_root, manifest_sha256):
    root = Path(package_root)
    if root.resolve() != root or root != Path(__file__).resolve().parents[1]:
        raise ValueError("This exact independently frozen package")
    raw = checked_file(root / "SOURCE_MANIFEST.json", cap=2 << 20)
    if type(manifest_sha256) is not str or sha256(raw).hexdigest() != manifest_sha256:
        raise ValueError("External complete source manifest SHA required")
    doc = parse(raw)
    if doc["schema"] != "ndu.encoder-projection-port.portable.sources.v1":
        raise ValueError("New explicit encoder projection source profile")
    total = 0
    for name, record in doc["files"].items():
        parts = Path(name).parts
        if not parts or Path(name).is_absolute() or any(x in (".", "..") for x in parts):
            raise ValueError("Safe complete source member")
        total += len(checked_file(root / name, record))
        if total > 16 << 20:
            raise ValueError("Source package byte cap")
    own_names = {"source/" + name + ".py" for name in OWN_MODULES}
    if {p.relative_to(root).as_posix() for p in (root / "source").glob("*.py")} != own_names:
        raise ValueError("Exactly the frozen nine own implementation modules")
    for name in OWN_MODULES:
        module = sys.modules.get(name)
        if module is not None:
            actual = Path(module.__file__).resolve()
            if actual != root / "source" / (name + ".py"):
                raise ValueError("Same-process encoder module namespace conflict")
            checked_file(actual, doc["files"]["source/" + name + ".py"])
    dependency_root = root / "dependencies" / "encoder"
    for name in MODULES:
        previous = sys.modules.get(name)
        if previous is not None:
            checked_file(Path(previous.__file__).resolve(),
                         doc["files"]["dependencies/encoder/" + name + ".py"])
    sys.path.insert(0, str(dependency_root))
    try:
        loaded = {name: importlib.import_module(name) for name in MODULES}
    finally:
        sys.path.remove(str(dependency_root))
    for name, module in loaded.items():
        checked_file(Path(module.__file__).resolve(),
                     doc["files"]["dependencies/encoder/" + name + ".py"])
    return root, loaded, {"bytes": len(raw), "sha256": manifest_sha256}

def make_store(package_root, manifest_sha256, output):
    """Caller owns unique output and an enclosing absolute OS process deadline."""
    root, loaded, source = admit(package_root, manifest_sha256)
    module = loaded["n4_retention"]
    store = module.Store(output, pure_profile=module.PURE_PROFILE,
                         seconds=1200, raw_cap=72 << 20)
    return root, loaded, source, store

def source_after(root, manifest_sha256):
    raw = checked_file(root / "SOURCE_MANIFEST.json", cap=2 << 20)
    if sha256(raw).hexdigest() != manifest_sha256:
        raise ValueError("Source manifest changed")
    doc = parse(raw)
    result = {}
    for name, pin in doc["files"].items():
        body = checked_file(root / name, pin)
        result[name] = {"bytes": len(body), "sha256": sha256(body).hexdigest()}
    return result
