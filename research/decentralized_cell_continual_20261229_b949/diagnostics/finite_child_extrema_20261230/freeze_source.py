"""Build the exact source roster without importing or invoking the candidate."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--repository", type=Path, required=True)
OLD_REPOSITORY = parser.parse_args().repository
OLD_PREFIX = "research/decentralized_cell_continual_20261229_b949/diagnostics/finite_child_moment_gate_20261230"
PREFIX = "research/decentralized_cell_continual_20261229_b949/diagnostics/finite_child_extrema_20261230"
prior = json.loads((OLD_REPOSITORY / OLD_PREFIX / "SOURCE_IDENTITY.json").read_text())


def identity(data, path=None):
    result = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
              "git_blob": hashlib.sha1(("blob " + str(len(data)) + "\0").encode() + data).hexdigest()}
    if path is not None:
        result["repository_path"] = path
    return result


continuum = {}
for entry in prior["base"]:
    path = prior["base_directory"] + "/" + entry["path"]
    data = (OLD_REPOSITORY / path).read_bytes()
    row = identity(data, path)
    assert row["sha256"] == entry["sha256"] and row["git_blob"] == entry["git_blob"]
    ast.parse(data)
    continuum[entry["path"]] = row
finite = dict(continuum)
for entry in prior["overlay"]:
    path = OLD_PREFIX + "/overlay/" + entry["path"]
    data = (OLD_REPOSITORY / path).read_bytes()
    row = identity(data, path)
    assert row["sha256"] == entry["sha256"]
    finite[entry["path"]] = row
for path in sorted((HERE / "overlay").rglob("*.py")):
    data = path.read_bytes()
    ast.parse(data)
    finite[str(path.relative_to(HERE / "overlay"))] = identity(data, PREFIX + "/" + str(path.relative_to(HERE)))
files = {}
for name in ["freeze_inputs.py", "INPUTS.json", "PROTOCOL_AND_THEOREM_ZH.md", "capture.py", "reference.py", "run.py", "freeze_source.py"]:
    data = (HERE / name).read_bytes()
    if name.endswith(".py"):
        ast.parse(data)
    files[name] = identity(data)
manifest = {"schema": "hepta.finite-child-extrema-source.v1",
    "plan_commit": "10794f7617fe35105792213f06d749e7580c4dee",
    "base_commit": prior["base_commit"], "finite_gate_commit": "ecf578d76bc847dbf97a0cf0b561ad3b944b6499",
    "input_sha256": files["INPUTS.json"]["sha256"], "runtimes": {"continuum": continuum, "finite": finite},
    "qualification_files": files, "candidate_calls_before_freeze": 0, "native_runs": 0,
    "training_runs": 0, "model_forwards": 0}
with (HERE / "SOURCE_MANIFEST.json").open("x") as stream:
    json.dump(manifest, stream, sort_keys=True, indent=2)
    stream.write("\n")
print(json.dumps({"runtime_files": {k: len(v) for k, v in manifest["runtimes"].items()},
                  "qualification_files": len(files), "candidate_calls": 0,
                  "source_manifest_sha256": hashlib.sha256((HERE / "SOURCE_MANIFEST.json").read_bytes()).hexdigest()}))
