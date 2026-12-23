"""Source-only admission before the single-instance a16/generic LP type universe."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT.parent
A16 = RESEARCH / "ndu_natural_proposal_portfolio_20261223"
GENERIC = RESEARCH / "ndu_natural_portfolio_lp_20261223"
PORT = RESEARCH / "ndu_a16_constrained_portfolio_20261223"
A16_MANIFEST = "bb557c6ff97394998647c44324e3f22f744a858cfcba8a8869d33d46ba778b6a"
A16_LOADER = "bd615491d983cf0bae28012f6543952c7ce5f446429c79e34302fa0bfdd7f2bf"
GENERIC_MANIFEST = "535294e87ee814252c3c6ad76074cb521de6e68a20dac0b017beef31d8b3e0c0"
PORT_MANIFEST = "da008411f2c5c41e954a8566be897cc1186d096d6c219878d833850b04613a0c"
OWN = {"lp_policy.py", "lp_flow.py", "lp_witness.py", "lp_runtime.py", "lp_sources.py",
       "lp_evidence.py", "lp_fixtures.py", "lp_cases.py", "qualify_constrained_lp.py",
       "PROTOCOL.json", "README_ZH.md", "SOURCE_BINDINGS.json"}
FORBIDDEN = {"torch", "numpy", "scipy", "mpmath", "transformers", "proposal_worker",
             "proposal_training", "neural_media_tree", "neural_media_model"}
_ACTIVE = None
FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")

def need(condition, message):
    if not condition:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def parse(raw):
    def pairs(rows):
        out = {}
        for key, value in rows:
            need(key not in out, "Duplicate source metadata field")
            out[key] = value
        return out
    def invalid(_value):
        raise ValueError("Source metadata has no floating/nonfinite numbers")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=invalid, parse_constant=invalid)

def relative(name):
    need(type(name) is str and name.isascii() and not name.startswith("/")
         and "\\" not in name and all(p not in ("", ".", "..") for p in name.split("/")),
         "Canonical bounded relative name")
    return name

def read(path, cap=262144):
    path = Path(path).absolute()
    need(path.resolve() == path, "No source symlink components")
    before = path.lstat()
    stamp = lambda info: tuple(getattr(info, key) for key in FIELDS)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
         "Bounded ordinary single-link file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "Opened source inode")
        raw = stream.read(cap + 1)
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "Complete unchanged descriptor")
    need(len(raw) == before.st_size and stamp(path.lstat()) == stamp(before),
         "Complete unchanged source path")
    return raw, dict(identity(raw), stat=list(stamp(before)))

def module_once(name, path, raw):
    existing = sys.modules.get(name)
    if existing is not None:
        need(getattr(existing, "_clp_sha256", None) == sha(raw)
             and getattr(existing, "__file__", None) == str(path), "One exact module instance")
        return existing
    result = types.ModuleType(name)
    result.__file__ = str(path)
    result._clp_sha256 = sha(raw)
    sys.modules[name] = result
    try:
        exec(compile(raw, str(path), "exec"), result.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return result

def admit(expected_sha):
    global _ACTIVE
    need(_ACTIVE is None and not any(k.split(".")[0] in FORBIDDEN for k in sys.modules),
         "Fresh source-only process without ML/producer imports")
    raw, observed = read(ROOT / "SOURCE_MANIFEST.json")
    need(observed["sha256"] == expected_sha, "External complete runtime source identity")
    manifest = parse(raw)
    need(manifest["schema"] == "a16-constrained-LP-runtime-source-v1"
         and set(manifest["files"]) == OWN, "Closed runtime source namespace")
    words, identities, paths = {}, {}, {}
    def add(key, path, expected=None):
        need(key not in words, "Unique retained source key")
        data, item = read(path)
        need(expected is None or identity(data) == expected, "Full source identity")
        words[key], identities[key], paths[key] = data, item, Path(path)
        return data
    add("runtime/SOURCE_MANIFEST.json", ROOT / "SOURCE_MANIFEST.json", identity(raw))
    for name, item in sorted(manifest["files"].items()):
        add("runtime/" + name, ROOT / relative(name), item)
    need(read(__file__)[0] == words["runtime/lp_sources.py"], "Actual current loader words")
    sys.modules[__name__]._clp_sha256 = sha(words["runtime/lp_sources.py"])
    bindings = parse(words["runtime/SOURCE_BINDINGS.json"])
    need(bindings["schema"] == "a16-constrained-LP-inherited-bindings-v1"
         and bindings["a16_manifest_sha256"] == A16_MANIFEST
         and bindings["generic_manifest_sha256"] == GENERIC_MANIFEST
         and bindings["typed_port_manifest_sha256"] == PORT_MANIFEST,
         "Explicit original closure identities; no new profile impersonation")
    need(type(bindings["files"]) is dict and 20 <= len(bindings["files"]) <= 24,
         "Finite complete inherited extra-source set")
    for name, item in sorted(bindings["files"].items()):
        add("dependency/" + name, RESEARCH / relative(name), item)
    generic_raw = read(GENERIC / "SIMPLEX_SOURCE_MANIFEST.json")[0]
    port_raw = read(PORT / "SOURCE_MANIFEST.json")[0]
    need(sha(generic_raw) == GENERIC_MANIFEST and sha(port_raw) == PORT_MANIFEST,
         "Exact unchanged generic and typed-port manifests")
    generic, port = parse(generic_raw), parse(port_raw)
    need(generic["schema"] == "exact-positive-floor-LP-source-v1"
         and port["schema"] == "a16-constrained-portfolio-source-v1"
         and read(PORT / "parent_manifests/SIMPLEX_SOURCE_MANIFEST.json")[0] == generic_raw
         and sha(read(PORT / "parent_manifests/a16_SOURCE_MANIFEST.json")[0]) == A16_MANIFEST,
         "Complete parent manifest cross-binding")
    wanted = {}
    for prefix, entries in (
        ("ndu_natural_portfolio_lp_20261223", generic["new_files"]),
        ("ndu_natural_portfolio_solver_20261223", generic["inherited_files"]),
        ("ndu_a16_constrained_portfolio_20261223", port["files"])):
        for name, item in entries.items():
            key = prefix + "/" + name
            need(key not in wanted or wanted[key] == item, "Consistent duplicate source provenance")
            wanted[key] = item
    wanted["ndu_natural_portfolio_lp_20261223/SIMPLEX_SOURCE_MANIFEST.json"] = identity(generic_raw)
    wanted["ndu_a16_constrained_portfolio_20261223/SOURCE_MANIFEST.json"] = identity(port_raw)
    need(bindings["files"] == wanted, "All frozen generic and typed-port source files retained")
    loader_raw, _ = read(A16 / "a16_sources.py")
    need(sha(loader_raw) == A16_LOADER, "Frozen loader before any a16 import")
    loader = module_once("a16_sources", A16 / "a16_sources.py", loader_raw)
    inherited = loader.admit(A16_MANIFEST)
    for key in inherited["words"]:
        name = "a16/" + key
        words[name] = inherited["words"][key]
        identities[name] = inherited["identities"][key]
        paths[name] = inherited["paths"][key]
    need(len(words) <= 128 and sum(map(len, words.values())) <= 4 * 1024**2,
         "Full old and new source retention budget")
    _ACTIVE = {"words": words, "identities": identities, "paths": paths, "loader": loader,
               "inherited": inherited, "modules": None, "manifest_sha256": expected_sha}
    return _ACTIVE

def activate(context):
    need(context is _ACTIVE and context["modules"] is None, "One source-admitted activation")
    modules = context["loader"].activate(context["inherited"])
    modules["lp_sources"] = sys.modules[__name__]
    for name, root in (("exact_simplex", GENERIC), ("verify_standard", GENERIC),
                       ("floor_elimination", GENERIC), ("a16_occupation_lp", PORT)):
        path = root / (name + ".py")
        modules[name] = module_once(name, path, context["words"]["dependency/" + path.relative_to(RESEARCH).as_posix()])
    for name in ("lp_policy", "lp_flow", "lp_witness", "lp_runtime", "lp_evidence",
                 "lp_fixtures", "lp_cases"):
        modules[name] = module_once(name, ROOT / (name + ".py"), context["words"]["runtime/" + name + ".py"])
    context["modules"] = modules
    postcheck(modules)
    return modules

def postcheck(modules=None):
    need(_ACTIVE is not None and (modules is None or modules is _ACTIVE["modules"]),
         "Same complete source and type universe")
    _ACTIVE["loader"].postcheck_current()
    checked = {}
    for key, path in _ACTIVE["paths"].items():
        raw, observed = read(path)
        need(raw == _ACTIVE["words"][key] and observed == _ACTIVE["identities"][key],
             "Every added and inherited source byte/stat unchanged")
        checked[key] = observed
    need(not any(k.split(".")[0] in FORBIDDEN for k in sys.modules), "No model or ML import")
    return checked
