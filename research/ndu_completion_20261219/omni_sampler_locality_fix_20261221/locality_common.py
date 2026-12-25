"""Stdlib identities, retained evidence and create-only I/O; no scientific imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = ("CASES.json", "DESIGN_ZH.md", "LOCALITY.patch", "QUALIFICATION_PROTOCOL.md",
    "SOURCE_BINDINGS.json", "completion_contract.py", "prepare_candidate.py",
    "locality_functions.py", "locality_spy.py", "locality_checks.py", "locality_cases.py",
    "locality_common.py", "qualify_locality.py", "outer_locality.py",
    "ENVIRONMENT_BINDING.json", "PRIOR_BINDING.json", "EXECUTION_PROTOCOL.md")
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
OPTIONS = ("freeze-sha256", "publication", "publication-receipt", "publication-receipt-sha256")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Regular unlinked file: " + str(path))
    size, digest = 0, hashlib.sha256()
    with path.open("rb") as source:
        for part in iter(lambda: source.read(1 << 20), b""):
            size += len(part)
            digest.update(part)
    return dict(bytes=size, sha256=digest.hexdigest())


def read_json(path):
    return json.loads(Path(path).read_bytes())


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())


def members(directory):
    root, files = Path(directory), {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "No linked evidence member")
        if path.is_file() and path != root / "MANIFEST.json":
            files[path.relative_to(root).as_posix()] = identity(path)
        else:
            require(path.is_file() or path.is_dir(), "Only ordinary evidence entries")
    return files


def save_manifest(directory, complete):
    path = Path(directory) / "MANIFEST.json"
    require(not path.exists(), "Create-only evidence manifest")
    write_json(path, dict(output_complete=complete, files=members(directory)))
    return identity(path)


def manifest_gate(directory):
    path = Path(directory) / "MANIFEST.json"
    value = read_json(path)
    require(value["output_complete"] is True and "MANIFEST.json" not in value["files"]
            and value["files"] == members(directory), "Closed complete evidence bytes and member set")
    return identity(path)


def source_inventory():
    names = set(SOURCES) | ({"SOURCE_FREEZE.json"} if (HERE / "SOURCE_FREEZE.json").exists() else set())
    actual = list(HERE.iterdir())
    require({p.name for p in actual} == names and all(p.is_file() and not p.is_symlink() for p in actual),
            "Dedicated execution source contains exactly the declared files, no extra module or directory")
    return {"source/" + name: identity(HERE / name) for name in SOURCES}


def collect():
    files = source_inventory()
    environment, prior = read_json(HERE / "ENVIRONMENT_BINDING.json"), read_json(HERE / "PRIOR_BINDING.json")
    require(environment["schema"] == "hepta.omni.sampler.environment.v1" and len(environment["files"]) == 14,
            "Original fourteen explicit environment dependencies")
    require(prior["schema"] == "hepta.omni.sampler.locality-prior.v1" and len(prior["files"]) == 8,
            "Eight retained byte-bound evidence files")
    for scope, binding in (("external", environment), ("prior", prior)):
        for name, entry in binding["files"].items():
            require(Path(entry["path"]).is_absolute(), "Absolute pinned dependency")
            observed = identity(entry["path"])
            require(observed == {k: entry[k] for k in ("bytes", "sha256")}, "Unchanged dependency: " + scope + "/" + name)
            files[scope + "/" + name] = observed
    require(len(files) == 39, "Seventeen sources + fourteen environment + eight saved evidence files")
    return dict(schema="hepta.omni.sampler.locality-freeze.v1", files=files, plan=read_json(HERE / "CASES.json"),
        identity_scope="Only named bytes and metadata; not an entire OS dependency closure; no cases, tensors, or models executed")


def verify(freeze_sha256):
    require(identity(HERE / "SOURCE_FREEZE.json")["sha256"] == freeze_sha256, "Published freeze identity")
    fixed, actual = read_json(HERE / "SOURCE_FREEZE.json"), collect()
    require(actual == fixed, "All explicit identities and the fixed plan match")
    return actual


def publication_gate(publication, receipt_path, receipt_sha256, freeze_sha256):
    require(identity(receipt_path)["sha256"] == receipt_sha256, "Exact actual root publication receipt")
    receipt = read_json(receipt_path)
    require(len(publication) == 40 and all(c in "0123456789abcdef" for c in publication)
            and receipt["schema"] == "hepta.omni.sampler.locality-publication.v1"
            and receipt["publication"] == publication and receipt["source_freeze_sha256"] == freeze_sha256
            and receipt["remote_content_and_git_blobs_verified"] is True, "Real published content and Git-object readback")
    expected = {name: identity(HERE / name) for name in (*SOURCES, "SOURCE_FREEZE.json")}
    require(receipt["files"] == expected, "Exact eighteen published members")
    return dict(publication=publication, receipt=identity(receipt_path), files=expected)


def prior_gate():
    binding, source = read_json(HERE / "PRIOR_BINDING.json"), read_json(HERE / "SOURCE_BINDINGS.json")
    files = binding["files"]
    data = {key: read_json(files[key]["path"]) for key in
            ("outer_manifest", "outer_result", "inner_manifest", "inner_result", "tool_terminal")}
    ids = {key: {k: entry[k] for k in ("bytes", "sha256")} for key, entry in files.items()}
    outer, inner = data["outer_result"], data["inner_result"]
    require(ids["outer_manifest"] == source["original_manifest"], "Previously published original manifest pin")
    for scope in ("outer", "inner"):
        manifest, result = data[scope + "_manifest"], data[scope + "_result"]
        require(manifest["output_complete"] is True and manifest["files"]["RESULT.json"] == ids[scope + "_result"], "Saved manifest-result binding")
        require(result["passed"] is True and result["exit_code"] == 0 and result["output_complete"] is True
                and result["source_publication"] == source["original_publication"]
                and result["source_freeze_sha256"] == source["original_freeze_sha256"], "Closed actual original qualification")
        require(result["identity_before"] == result["identity_after"], "Original explicit identities were unchanged")
    require(outer["actual_popen_wait_return"] == outer["kernel_expected_returncode"] == 0
            and outer["wait_confirmed"] is True and outer["process_outputs_closed"] is True and not outer["timed_out"], "Actual original wait")
    cleanup = outer["descendant_cleanup"]
    require(cleanup["complete"] is True and cleanup["final_waitid"] == "ECHILD" and cleanup["observed"] == [], "Original owned process closure")
    for name in ("MANIFEST.json", "RESULT.json"):
        require(data["outer_manifest"]["files"]["inner/" + name] == ids["inner_" + ("manifest" if name == "MANIFEST.json" else "result")], "Nested original evidence identity")
    require(outer["child_manifest"] == ids["inner_manifest"] and outer["child_result"] == ids["inner_result"], "Actual consumed original child")
    for i in (1, 2, 3):
        relative, key = "torch/case_%03d.json" % i, "case_%03d" % i
        require(data["inner_manifest"]["files"][relative] == ids[key]
                and data["outer_manifest"]["files"]["inner/" + relative] == ids[key], "Original saved case is bound by both manifests")
    tool = data["tool_terminal"]
    texts = [item["text"] for item in tool["content"] if item["type"] == "text"]
    require(not tool["isError"] and len(texts) == 1, "Original raw H terminal envelope")
    terminal = json.loads(texts[0])
    require(terminal["job_id"] == binding["original_job_id"] and terminal["state"] == "succeeded"
            and terminal["exit_code"] == 0 and not terminal["timed_out"] and not terminal["cancelled"]
            and all(terminal[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed")),
            "Real original H terminal; no new status query or replay")
    return dict(original_job_id=terminal["job_id"], files=ids, old_cases_rerun=0,
        scope="Eight retained original files and manifest membership; the other original artifacts remain archived, not reread here")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Identity-only collect; never imports candidate science")
    parser.add_argument("--collect", action="store_true", required=True)
    parser.parse_args()
    target = HERE / "SOURCE_FREEZE.json"
    require(not target.exists(), "Unique identity freeze")
    result = collect()
    write_json(target, result)
    require(collect() == result, "Byte identities unchanged across the unique freeze write")
    print(json.dumps(dict(identities=len(result["files"]), freeze=identity(target), scientific_execution=False)), flush=True)
