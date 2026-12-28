"""Metadata-only preparation: no target import, checkpoint decoding or execution."""
import ast
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).absolute().parent
WORKSPACE = ROOT.parents[1]
WORKER = WORKSPACE / "hia_wsp_runtime/continuation_20261226/candidate/workers/weight/weight_runtime"
CODEC_ROOT = WORKSPACE / "continuation_20261226/registered_e6_profile_v1"


def descriptor(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def main():
    paths = {name: WORKER / (name + ".py") for name in
             ("native_p641_transaction", "native_quality", "p641_words", "artifacts", "errors", "native_lifecycle")}
    paths.update({"package_init": WORKER / "__init__.py",
        "registered_e6": CODEC_ROOT / "registered_e6.py",
        "registered_p641_transaction": ROOT / "weight_runtime/registered_p641_transaction.py",
        "qualifier": ROOT / "qualify_registered_p641.py", "runner": ROOT / "run_fake_qualification_once.py",
        "design": ROOT / "DESIGN.zh.md", "metadata_preparer": Path(__file__).absolute()})
    source_files = {name: descriptor(path) for name, path in paths.items()}
    for path in paths.values():
        if path.suffix == ".py":
            ast.parse(path.read_bytes())
    tree = ast.parse(paths["qualifier"].read_bytes())
    node = next(n for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "CASES" for t in n.targets))
    cases = list(ast.literal_eval(node.value))
    previous = json.loads((CODEC_ROOT / "QUALIFICATION_PROTOCOL.json").read_bytes())
    fixtures = {}
    for target, name in (("original_complete", "original_complete_e6"),
                         ("fit_container", "v6_direct_wait_fit_container")):
        fixture = previous["fixtures"][name]
        fixtures[target] = {"checkpoint": {"path": fixture["path"], **fixture["identity"]},
                            "model_revision": fixture["model_revision"]}
    protocol = {"schema": "hepta.registered-p641-explicit-fake-protocol.v1", "attempts": 1,
        "state": "frozen_source_pending_review_publication_and_first_execution",
        "case_names": cases, "case_count": len(cases), "source_files": source_files,
        "fixtures": fixtures, "radius": previous["radius"],
        "kernel_source": descriptor(WORKSPACE / "hia_wsp_runtime/continuation_20261226/qualification/p641_rust/payload/patch_head147_f64.hia"),
        "limits": {"cpu_soft": 20, "cpu_hard": 21, "wall_seconds": 30, "outer_wall_seconds": 35,
            "address_space_bytes": 256 * 1024**2, "cores": 1, "nice": 19,
            "single_file_bytes": 2 * 1024**2, "completed_artifact_bytes": 16 * 1024**2},
        "expected_fake_invocations": 17, "actual_native_calls": 0, "actual_Core_calls": 0,
        "Actor_calls": 0, "fits": 0, "worlds": 0,
        "scope": "explicit fake service applies unchanged P641 reference byte specification; no native/quality/live-CAS claim",
        "no_automatic_retry": True, "completed_artifact_limit_is_not_directory_failure_quota": True}
    save(ROOT / "QUALIFICATION_PROTOCOL.json", protocol)
    source_manifest = {"schema": "hepta.registered-p641-source-manifest.v1", "source_files": source_files,
        "kernel_source": protocol["kernel_source"], "old_source_mutations": 0,
        "qualifier_or_adapter_imports_during_preparation": 0, "qualification_executions": 0,
        "preparation_checks": "AST parse and file identities only; fixtures copied from prior protocol identities"}
    save(ROOT / "SOURCE_MANIFEST.json", source_manifest)
    prefix = "research/wsp_continuation_20261226_e044/registered_p641_runtime_v1/"
    files = []
    for name, path in paths.items():
        if name in ("registered_e6",):
            relative = "dependencies/registered_e6.py"
        elif path.parent == WORKER:
            relative = "dependencies/weight_runtime/" + path.name
        else:
            relative = str(path.relative_to(ROOT))
        desc = descriptor(path)
        files.append({"local_path": desc.pop("path"), "repo_path": prefix + relative,
                      "mode": "100644", **desc})
    for path in (Path(protocol["kernel_source"]["path"]), ROOT / "QUALIFICATION_PROTOCOL.json", ROOT / "SOURCE_MANIFEST.json"):
        desc = descriptor(path)
        files.append({"local_path": desc.pop("path"), "repo_path": prefix + path.name,
                      "mode": "100644", **desc})
    save(ROOT / "PUBLISH_MAP.json", {"files": files})
    print(json.dumps({"protocol": descriptor(ROOT / "QUALIFICATION_PROTOCOL.json"),
                      "case_count": len(cases), "publication_files": len(files),
                      "qualification_executions": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
