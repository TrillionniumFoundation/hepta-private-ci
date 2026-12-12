"""Read one original preparation archive; execute no archived code."""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

EXPECTED = {"bytes": 4409266, "sha256": "980e35cee77b0d96641be30931c70e235971affa4d22989aafe30319ee8a2f9e"}
SOURCE_HEAD = "3895484ca2847dffb847930262195177def8f476"
SOURCE_TREE = "66ddb83a0aa73357150d53711bd249582e0c0d18"
PREFIX = "qualification/official-testspec-generation-20261201-fadf/"
A_PREFIX = "qualification/frozen-task-patch-adapter-20261201-fadf/"
ROOT = Path(__file__).resolve().parent
INPUT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(exist_ok=False)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def save(name, value):
    with (OUT / name).open("x") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


original = INPUT.read_bytes()
require(identity(original) == EXPECTED, "original ZIP identity")
source_pins = json.loads((ROOT / "SOURCE_PINS.json").read_bytes())
with zipfile.ZipFile(io.BytesIO(original)) as archive:
    entries = archive.infolist()
    names = [entry.filename for entry in entries]
    require(len(names) == len(set(names)) == 239 and all(not entry.is_dir() for entry in entries), "239 original members")
    require(sum(entry.file_size for entry in entries) <= 100_000_000, "bounded original payload")
    data = {name: archive.read(name) for name in names}
manifest = json.loads(data["MANIFEST.json"])
require(len(manifest) == 238 and set(manifest) == set(data) - {"MANIFEST.json"}, "238-entry complete manifest")
for name, pin in manifest.items():
    require(identity(data[name]) == pin, "manifest: " + name)
before = json.loads(data["SOURCE_BEFORE.json"])
after = json.loads(data["SOURCE_AFTER.json"])
require(before == after and before["head"] == SOURCE_HEAD and before["tree"] == SOURCE_TREE
        and before["status"] == "", "unchanged actual source")
require(set(before["selected_files"]) == set(source_pins) and len(source_pins) == 29, "29 selected source files")
for path, pin in source_pins.items():
    raw = data["SOURCE/" + path]
    require(len(raw) == pin["bytes"] and blob(raw) == pin["git_blob"], "actual Git source: " + path)
    require(identity(raw) == before["selected_files"][path], "source snapshot identity: " + path)
pins = json.loads(data["SOURCE/" + PREFIX + "preparation/EPOCH2.json"])
read_pins = json.loads(data["SOURCE/" + A_PREFIX + "READ_PINS.json"])
bound = json.loads(data["BOUND_PREPARATION_SOURCE.json"])
require(bound["commit"] == pins["source_preparation_commit"] and bound["tree"] == pins["source_preparation_tree"]
        and len(bound["files"]) == 9, "fixed original A/E source binding")
for path, pin in bound["files"].items():
    require(identity(data["SOURCE/" + path]) == pin, "original source binding bytes")
v8 = json.loads(data["SOURCE/" + PREFIX + "preparation/PREVIOUS_V8_FAILURE.json"])
v8_raw = gzip.decompress(data["SOURCE/" + PREFIX + "preparation/PREVIOUS_V8_FAILURE.log.gz"])
require(identity(v8_raw) == v8["raw"], "original V8 failure raw bytes")
result = json.loads(data["RESULT.json"])
require(result["status"] == "PREPARATION_COMPLETE_NOT_GENERATOR_QUALIFICATION", "actual preparation status")
for key in ["wheel_downloads", "official_generator_calls", "task_executions", "model_executions",
            "docker_executions", "admitted_tasks"]:
    require(result[key] == 0, "execution scope: " + key)
requests = [json.loads(value) for name, value in data.items() if name.startswith("requests/")]
require(len(requests) == result["request_count"] == 65, "65 actual preparation requests")
require(sum(item["bytes"] for item in requests) == result["downloaded_bytes"]
        == result["body_budget_charged_bytes"] <= 60_000_000, "actual body byte accounting")
for item in requests:
    require(item["network_started"] and "error" not in item, "completed request")
    if item["name"] != "gym.parquet":
        require(identity(data["responses/" + item["name"]]) == {key: item[key] for key in ["bytes", "sha256"]},
                "actual retained response: " + item["name"])
gym = next(item for item in requests if item["name"] == "gym.parquet")
require({key: gym[key] for key in ["bytes", "sha256"]} ==
        {key: read_pins["source"][key] for key in ["bytes", "sha256"]}, "public input request identity")
selected = json.loads(data["NEW_SELECTED_TASKS.json"])
require(selected["original_rows"] == len(selected["row_metadata"]) == 2438
        and selected["original_schema_valid_rows"] == 2228 and selected["original_schema_invalid_rows"] == 210,
        "full original row report denominator")
require(selected["columns_decoded"] == ["instance_id", "repo", "base_commit", "version", "problem_statement",
        "hints_text", "test_patch", "FAIL_TO_PASS", "PASS_TO_PASS"], "original decoded columns")
require(not any(field["name"] == "environment_setup_commit" for field in selected["input_schema"]),
        "physical absent environment column")
panel_raw = data["REGENERATED_FIXED_PANEL.json"]
require(identity(panel_raw) == pins["original_preparation"]["fixed_panel"], "fixed regenerated panel bytes")
panel = json.loads(panel_raw)
require(panel["repositories"] == selected["repositories"] and len(panel["repositories"]) == 11
        and panel["environment_setup_commit_column_present"] is False, "eleven fixed representative rows")
for group in panel["repositories"]:
    item = group["selected"]
    instance = item["instance"]
    require(item["environment"]["effective_commit"] == instance["base_commit"]
            and not item["environment"]["value_present"], "actual absent-key fallback")
    columns = selected["columns_decoded"]
    row_digest = hashlib.sha256(b"hepta.task-row-projection.v1\n" +
                               canonical([[key, instance[key]] for key in columns])).hexdigest()
    input_digest = hashlib.sha256(b"hepta.official-testspec-input.v1\n" +
                    canonical([[key, key in instance, instance.get(key)] for key in columns + ["environment_setup_commit"]])).hexdigest()
    require(row_digest == item["task_row_sha256"] and input_digest == item["generator_input_sha256"],
            "actual selected row/input identities")
    require(selected["row_metadata"][item["physical_row"]]["instance_id"] == item["instance_id"],
            "actual selected physical row binding")
for index, pin in enumerate(pins["resources"]):
    raw = data[f"responses/resource-{index:02d}.body"]
    record = json.loads(data[f"requests/resource-{index:02d}.body.json"])
    require(identity(raw) == {key: pin[key] for key in ["bytes", "sha256"]}
            and all(record[key] == pin[key] for key in ["url", "status", "content_type"]), "fixed resource")
dependency = json.loads(data["DEPENDENCIES.json"])
packages = dependency["packages"]
versions = {re.sub(r"[-_.]+", "-", name).lower(): value for name, value in pins["versions"].items()}
require(len(packages) == len(versions) == 53 and dependency["issues"] == [], "53 metadata closure")
require(all(state == "RESOLVED_METADATA" for state in dependency["package_attempts"].values())
        and len(dependency["package_attempts"]) == 53, "all planned package attempts")
for name, item in packages.items():
    metadata = json.loads(data["responses/pypi-" + name + ".json"])
    require(item["version"] == metadata["info"]["version"] == versions[name]
            and item["requires_dist"] == (metadata["info"]["requires_dist"] or []), "actual release metadata")
    matches = [wheel for wheel in metadata["urls"] if wheel["filename"] == item["filename"]]
    require(len(matches) == 1 and matches[0]["url"] == item["url"]
            and matches[0]["size"] == item["bytes"] and matches[0]["digests"]["sha256"] == item["sha256"],
            "actual selected wheel record")
official = pins["official"]
raw_official = data["responses/official-source.zip"]
require(identity(raw_official) == {"bytes": official["archive_bytes"], "sha256": official["archive_sha256"]},
        "original official archive")
with zipfile.ZipFile(io.BytesIO(raw_official)) as archive:
    prefix = "SWE-Bench-Fork-" + official["commit"] + "/"
    require(len([entry for entry in archive.infolist() if not entry.is_dir()]) == len(official["files"]) == 97,
            "97 official source files")
    for path, pin in official["files"].items():
        raw = archive.read(prefix + path)
        require(len(raw) == pin["bytes"] and blob(raw) == pin["git_blob"], "actual official source: " + path)
for command in result["commands"]:
    require(command["returncode"] == 0 and identity(data[command["name"] + ".log"]) == command["log"],
            "actual command result/log")
    intent = json.loads(data[command["name"] + ".intent.json"])
    require(intent["argv"] == command["argv"] and intent["started_unix_ns"] == command["started_unix_ns"],
            "pre-command intent")
commands = [item["name"] for item in result["commands"]]
require(commands.index("new-input-read") < commands.index("repository-format") < commands.index("blob-policy")
        and all(name.startswith("SOURCE_AFTER-") for name in commands[commands.index("blob-policy") + 1:]),
        "actual format and subsequent source-only ordering")
save("GENERATION_CANDIDATE_INPUTS.json", {"prepared_artifact_id": 15489694767, "prepared_artifact": EXPECTED,
    "prepared_run": 46652107639, "prepared_source": SOURCE_HEAD, "official": official,
    "fixed_panel": identity(panel_raw), "packages": packages, "resources": pins["resources"],
    "status": "READBACK_INPUTS_FOR_REVIEW_NOT_EXECUTION_AUTHORITY"})
save("READBACK.json", {"status": "VERIFIED_ORIGINAL_PREPARATION_ARTIFACT", "original": EXPECTED,
    "members": 239, "manifest_entries": 238, "actual_selected_source_files": 29, "official_source_files": 97,
    "physical_row_report": {"rows": 2438, "schema_valid": 2228, "empty_pass_to_pass": 210},
    "fixed_panel": identity(panel_raw), "selected_repositories": 11, "package_metadata": 53, "resources": 8,
    "requests": 65, "downloaded_bytes": result["downloaded_bytes"], "host_parser": json.loads(data["HOST_METADATA_PARSER.json"]),
    "actual_commands": commands, "official_generator_calls": 0, "task_executions": 0, "model_executions": 0,
    "docker_executions": 0, "reader": identity(Path(__file__).read_bytes()),
    "scope": "Read and hash original evidence only; no archived code executes. Public Parquet bytes are not archived, so this independently verifies its retained request identity and report, not a new raw-data decode."})
print(json.dumps({"status": "VERIFIED_ORIGINAL_PREPARATION_ARTIFACT", "members": 239, "packages": 53,
                  "selected_repositories": 11, "downloaded_bytes": result["downloaded_bytes"]}))
