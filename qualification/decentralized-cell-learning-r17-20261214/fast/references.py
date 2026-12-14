"""Pinned R16 references and explicit one-LF recovery; never edit upstream files."""
import ast
import hashlib
import importlib.util
from pathlib import Path
import sys
import tempfile

DATA_SHA = "118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9"
CANONICAL_SHA = "24dd3989f6f67377e3b040e1ff2ef7e4cd87a13efaa626df4ba8d41d71690d3e"
LEGACY_SHA = "2495548fe70a6cc28c7754b9ee94f9d252e18ad247867f861862f636d374d36b"
GIT_BLOB = "1549e6b2db31fa0f18d9d9dcde4d0543ede4f829"
PINNED = {
    "residual_guard.py": "03c2efcd0eb7a7a34401e04247aa2b93a450b564ac05b8a68008322beacd8227",
    "r16_replay.py": "a7b454f62499e5692f79cb34fa920aa6fceb25f16297d6454087faa76138094d",
    "test_residual_guard.py": "c3f1c4cace84386e08ee1d108ed12d15db3dd19bab10ba44aa33eaf32fb73faf",
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def import_checked(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_references(directory, data_path, canonical_source):
    directory, data_path, canonical_source = map(Path, (directory, data_path, canonical_source))
    paths = {name: directory / name for name in PINNED}
    if not paths["r16_replay.py"].exists():
        paths["r16_replay.py"] = directory / "replay.py"
    for name, expected in PINNED.items():
        if digest(paths[name]) != expected:
            raise ValueError(f"R16 reference digest mismatch: {name}")
    if digest(data_path) != DATA_SHA:
        raise ValueError("pinned data digest mismatch")
    original = canonical_source.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(original)).encode() + b"\0" + original).hexdigest()
    if len(original) != 9033 or blob != GIT_BLOB or digest(canonical_source) != CANONICAL_SHA:
        raise ValueError("canonical R15 Git blob mismatch")
    restored = original + b"\n"
    if len(restored) != 9034 or hashlib.sha256(restored).hexdigest() != LEGACY_SHA:
        raise ValueError("single-LF restoration mismatch")
    if ast.dump(ast.parse(original)) != ast.dump(ast.parse(restored)):
        raise ValueError("restoration changed Python AST")
    guard = import_checked("residual_guard", paths["residual_guard.py"])
    replay = import_checked("r17_reference_replay", paths["r16_replay.py"])
    with tempfile.TemporaryDirectory(prefix="hepta-r17-r16-source-") as view:
        legacy = Path(view) / "r15_replay.py"
        legacy.write_bytes(restored)
        xi, labels, baseline = replay.load_inputs(data_path, legacy)
    provenance = dict(canonical_bytes=len(original), canonical_git_blob=blob,
                      canonical_sha256=CANONICAL_SHA, restored_bytes=len(restored),
                      restored_sha256=LEGACY_SHA, transformation="append exactly one LF at EOF",
                      ast_unchanged=True, original_repository_bytes_unchanged=True)
    return guard, replay, xi, labels, baseline, provenance
