"""Independent exact combined source-admission candidate."""
from pathlib import Path
from . import external_migration_source_history as external
from . import windows_fleet_source_history as fleet
from .dependencies import ROOT_FILES, _identity, _pair_identity, _read
COMBINED = {"codex-rs/Cargo.toml":{"bytes":22696,"sha256":"dc1d21f3cdd15cda7b7e8ddd00669d93db62b9a872d1f92e20e868613984fcaf"},"codex-rs/Cargo.lock":{"bytes":423243,"sha256":"f7750bb38356aa0fcc50e270d9bf18e542ff25f9f57d9528bfad6a898f237158"}}
def _inverse(actual, history, expected):
    blocks=actual[ROOT_FILES[1]].split(b"\n[[package]]\n")
    change=history["lock_inverse"]
    after=change["after"].encode()
    if blocks.count(after)!=1:
        raise RuntimeError("combined inverse requires exactly one complete package")
    blocks[blocks.index(after)]=change["before"].encode()
    restored=dict(actual)
    restored[ROOT_FILES[1]]=b"\n[[package]]\n".join(blocks)
    if _pair_identity(restored)!=expected:
        raise RuntimeError("combined inverse failed exact parent identity")
    return restored
def _project(actual,e,f,predecessor):
    if _pair_identity(actual)!=COMBINED:
        raise RuntimeError("not the exact combined source pair")
    if e["predecessor_files"]!=predecessor or f["predecessor_files"]!=predecessor:
        raise RuntimeError("different exact predecessor")
    a=_inverse(_inverse(actual,f,e["current_files"]),e,predecessor)
    b=_inverse(_inverse(actual,e,f["current_files"]),f,predecessor)
    if a!=b:
        raise RuntimeError("combined inverse order mismatch")
    return a
def restore_predecessor(repo,actual,predecessor_identity):
    repo=Path(repo).absolute()
    e,eh=external._history()
    f,fh=fleet._history()
    physical={p:_read(repo/p) for p in ROOT_FILES}
    if {p:v[0] for p,v in physical.items()}!=actual:
        raise RuntimeError("combined source input differs from physical pair")
    projection=None
    from . import dalek5_source_history as dalek
    if dalek.matches_pair(actual):
        successor=dalek.capture(repo)
        projection=successor["report"]
        if any(projection["actual"][p]!=physical[p][1] for p in ROOT_FILES):
            raise RuntimeError("combined source changed during Dalek capture")
        projected={p:successor["restored"][p] for p in ROOT_FILES}
    else:
        projected=actual
    restored=_project(projected,e,f,predecessor_identity)
    bazel,bb=_read(repo/"MODULE.bazel.lock")
    if not dalek.bazel_matches(bazel,bb,e["bazel_lock"],projection) or not dalek.bazel_matches(bazel,bb,f["bazel_lock"],projection):
        raise RuntimeError("combined Bazel lock differs")
    report={"schema":"codex.hia.combined-dependency-source-admission.v1","repo":str(repo),
        "actual_files":{p:v[1] for p,v in physical.items()},"predecessor_files":predecessor_identity,
        "bazel_lock":bb,"histories":[eh,fh],"helpers":[_read(p)[1] for p in (__file__,external.__file__,fleet.__file__)],
        "external_crate":external._crate(repo,e),"fleet_crates":fleet._crates(repo,f),
        "dependency_graph_equivalence_claimed":False,"windows_execution_qualified":False}
    if projection is not None:
        report["dalek5_source_history"]=projection
        report["projected_combined_files"]=COMBINED
    result={"restored":restored,"report":report}
    verify_predecessor(result)
    return result
def verify_predecessor(admission):
    report=admission["report"]
    for binding in [*report["actual_files"].values(),report["bazel_lock"],*report["histories"],*report["helpers"]]:
        if _read(binding["path"])[1]!=binding:
            raise RuntimeError("combined captured identity changed: "+binding["path"])
    if "dalek5_source_history" in report:
        from .dalek5_source_history import verify as verify_dalek
        verify_dalek({"report":report["dalek5_source_history"]})
    e,_=external._history()
    f,_=fleet._history()
    if external._crate(report["repo"],e)!=report["external_crate"] or fleet._crates(report["repo"],f)!=report["fleet_crates"]:
        raise RuntimeError("combined captured crate identity changed")
