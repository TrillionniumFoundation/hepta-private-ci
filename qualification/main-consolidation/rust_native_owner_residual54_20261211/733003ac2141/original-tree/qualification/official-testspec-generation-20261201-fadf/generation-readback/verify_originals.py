"""Independently read fixed e1/e2 archives; never execute archived programs."""
import configparser
import hashlib
import io
import json
from pathlib import Path
import stat
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
PREFIX = "qualification/official-testspec-generation-20261201-fadf/"
HEADS = {
    "E1": ("01e2443c7c5cc826c26dac862640ebbe3aac9d76", "1f6431d3ece9adb02f54e15b018bb214ff5c6aa2"),
    "E2": ("5c090077e2226d3da92eae2d91ee97da7c7cf725", "f68bc34d84f4533a50a61dff20bf7fcd347f2e31"),
}
ORIGINALS = {
    "E1_EVIDENCE.zip": (16686041, "9777c378c5428251256e81aebaca83abdd5db770b674229754ed5293e9fc50bd"),
    "E1_WHEELS.zip": (86671097, "82e232aa055d0710e57d57a5bd8aff793540d4bbfe10837143d1ea68aba0178c"),
    "E2_EVIDENCE.zip": (24015852, "ade9a81b6ddf1dc124dc07ef0ca86bbf54b9b08fe9ac4a1cb1354e769a75573b"),
    "E2_WHEELS.zip": (86671097, "d9116b06ca51baf01e1cd426a5fa76e384d16e92159788779ac705239d4a9e47"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    def invalid(value):
        raise ValueError("nonfinite JSON: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def open_original(name):
    path = ROOT / name
    with path.open("rb") as stream:
        before = path.stat()
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    require((before.st_size, digest) == ORIGINALS[name], "original ZIP bytes: " + name)
    archive = zipfile.ZipFile(path)
    entries = archive.infolist()
    names = [item.filename for item in entries]
    require(len(names) == len(set(names)), "unique original members")
    require(sum(item.file_size for item in entries) <= 512 * 1024**2, "expanded bound")
    for item in entries:
        require(not item.is_dir() and not item.filename.startswith("/") and "\\" not in item.filename
                and all(part not in {"", ".", ".."} for part in item.filename.split("/"))
                and stat.S_IFMT(item.external_attr >> 16) in {0, stat.S_IFREG}, "regular original member")
    # A successful read may change atime; the byte/version identity excludes it.
    after = path.stat()
    fields = ["st_dev", "st_ino", "st_size", "st_mode", "st_nlink", "st_uid", "st_gid",
              "st_mtime_ns", "st_ctime_ns"]
    require(all(getattr(after, key) == getattr(before, key) for key in fields),
            "original changed during identity read")
    return archive


def evidence(epoch):
    archive = open_original(epoch + "_EVIDENCE.zip")
    manifest = parse(archive.read("MANIFEST.json"))
    count = 189 if epoch == "E1" else 659
    require(len(manifest) == count and set(archive.namelist()) == set(manifest) | {"MANIFEST.json"},
            "complete original manifest: " + epoch)
    for name, pin in manifest.items():
        require(identity(archive.read(name)) == pin, "original member: " + name)
    before = parse(archive.read("SOURCE_BEFORE.json"))
    pins = parse((ROOT / (epoch + "_SOURCE_PINS.json")).read_bytes())
    require((before["head"], before["tree"]) == HEADS[epoch] and before["status"] == "", "source epoch")
    require(len(pins) == (32 if epoch == "E1" else 34)
            and set(pins) == set(before["selected_files"])
            and {"SOURCE/" + key for key in pins} ==
            {key for key in archive.namelist() if key.startswith("SOURCE/")}, "source set")
    for name, pin in pins.items():
        raw = archive.read("SOURCE/" + name)
        require(len(raw) == pin["bytes"] and git_blob(raw) == pin["git_blob"], "actual Git source: " + name)
        require(identity(raw) == before["selected_files"][name], "recorded source identity")
    if epoch == "E2":
        require(parse(archive.read("SOURCE_AFTER.json")) == before, "source after format")
    else:
        require("SOURCE_AFTER.json" not in archive.namelist()
                and not any(name.startswith("generation/") for name in archive.namelist()), "e1 unfinished scope")
    return archive, {"manifest": count, "members": count + 1, "actual_git_sources": len(pins)}


pins_raw = (ROOT / "GENERATION_INPUTS.json").read_bytes()
require(identity(pins_raw) == {"bytes": 73010, "sha256": "6552af5df1a58bebd80578ae52316176c0db8d9dc08de89447e99bc173d1da2d"},
        "fixed preparation input bytes")
PINS = parse(pins_raw)
e1, e1_identity = evidence("E1")
e2, e2_identity = evidence("E2")
outer1, outer2 = (parse(archive.read("RESULT.json")) for archive in [e1, e2])
for value in [outer1, outer2]:
    require(all(value[key] == 0 for key in ["task_executions", "model_executions", "docker_executions"])
            and all(value[key] is False for key in ["execution_permitted", "training_permitted",
                                                   "adoption_permitted", "payment_permitted"]), "no authority/execution")
    require(set(value["wheel_states"]) == set(PINS["packages"])
            and set(value["wheel_states"].values()) == {"VERIFIED_BYTES"}
            and len(value["wheel_downloads"]) == 53 and value["wheel_budget_charged_bytes"] == 87765809,
            "all original wheel requests")
require(outer1["status"] == "FAILED" and outer2["status"] == "OFFICIAL_GENERATION_QUALIFIED_NO_TASK_EXECUTION",
        "original outcomes")
dep1 = parse(e1.read("dependency-verification/RESULT.json"))
dep2 = parse(e2.read("dependency-verification/RESULT.json"))
require(dep1["status"] == "FAILED" and dep1["packages_verified"] == 10
        and dep1["payload_files_verified"] == 444 and dep1["official_generator_calls"] == 0
        and dep1["issues"] == [{"error_type": "ValueError", "error":
                               "unsupported wheel installation transform: dill-0.3.8.data/scripts/get_gprof"}],
        "actual e1 refusal retained")
require(dep2["status"] == "FIXED_WHEEL_AND_INSTALLED_PAYLOADS_VERIFIED"
        and dep2["planned_packages"] == dep2["packages_verified"] == 53
        and dep2["completed_packages"] == sorted(PINS["packages"]) and not dep2["issues"]
        and dep2["script_payloads_verified"] == dep2["script_shebang_rewrites_verified"] == 4,
        "actual e2 dependency gate")
before_commands = ["SOURCE_BEFORE-head", "SOURCE_BEFORE-tree", "SOURCE_BEFORE-status", "SOURCE_BEFORE-files",
                   "source-ancestor", "source-change-scope", "prettier-check"]
expected1 = before_commands + ["create-venv", "install-fixed-wheels", "verify-installed-payloads"]
expected2 = before_commands + ["wheel-payload-controls", "create-venv", "install-fixed-wheels",
                              "verify-installed-payloads", "pip-check", "official-generator", "final-format",
                              "blob-policy", "SOURCE_AFTER-head", "SOURCE_AFTER-tree",
                              "SOURCE_AFTER-status", "SOURCE_AFTER-files"]
for archive, result, expected in [(e1, outer1, expected1), (e2, outer2, expected2)]:
    require([row["name"] for row in result["commands"]] == expected, "command order/denominator")
    for index, row in enumerate(result["commands"]):
        require(row == parse(archive.read("commands/" + row["name"] + ".result.json"))
                and row["state"] == "COMPLETED", "original command receipt")
        intent = parse(archive.read("commands/" + row["name"] + ".intent.json"))
        require(all(intent[key] == row[key] for key in ["name", "argv", "cwd", "started_unix_ns"]),
                "original command intent")
        require(row["log"] == identity(archive.read("commands/" + row["name"] + ".log")), "complete original log")
        require(row["returncode"] == (1 if archive is e1 and index == len(expected) - 1 else 0), "actual command exit")
    for row in result["wheel_downloads"]:
        pin = PINS["packages"][row["name"]]
        require(row == parse(archive.read("downloads/" + row["name"] + ".json"))
                and row["status"] == 200 and row["network_started"] is True and row["attempt"] == 1
                and row["url"] == pin["url"] and row["bytes"] == pin["bytes"] and row["sha256"] == pin["sha256"],
                "actual fixed download receipt")
        intent = parse(archive.read("downloads/" + row["name"] + ".intent.json"))
        require(intent["expected_bytes"] == pin["bytes"] and intent["expected_sha256"] == pin["sha256"]
                and intent["retries"] == 0 and intent["network_started"] is False, "pre-request wheel intent")
require(e2.read("commands/final-format.log").decode().strip() ==
        "No changed files need formatting. Use --all for a full repository check.", "actual final formatter scope")
controls = parse(e2.read("commands/wheel-payload-controls.log"))
require(controls["status"] == "WHEEL_PAYLOAD_CONTROLS_PASS" and controls["controls_passed"] == 12
        and len({row["name"] for row in controls["controls"]}) == 12
        and all(row["status"] == "PASS" for row in controls["controls"])
        and controls["fixture_script_executions"] == 0, "physical-file controls")

payloads = parse(e2.read("dependency-verification/INSTALLED_PAYLOADS.json"))
records = {(row["package"], row["member"]): row for row in payloads.values()}
require(len(records) == len(payloads) == dep2["payload_files_verified"] == 6682, "actual payload denominator")
scripts = parse(e2.read("dependency-verification/INSTALLED_SCRIPTS.json"))
python = next(row["argv"][0] for row in outer2["commands"] if row["name"] == "verify-installed-payloads")
wheel_reports = {}
entrypoints = {}
for epoch in ["E1", "E2"]:
    archive = open_original(epoch + "_WHEELS.zip")
    require(len(archive.namelist()) == 53 and set(archive.namelist()) ==
            {pin["filename"] for pin in PINS["packages"].values()}, "53 original wheel artifacts")
    seen = set()
    for package, pin in sorted(PINS["packages"].items()):
        raw = archive.read(pin["filename"])
        require(identity(raw) == {key: pin[key] for key in ["bytes", "sha256"]}, "original fixed wheel")
        if epoch == "E1":
            continue
        with zipfile.ZipFile(io.BytesIO(raw)) as wheel:
            names = [item.filename for item in wheel.infolist() if not item.is_dir()]
            require(len(names) == len(set(names)), "unique wheel payload")
            entry_names = [name for name in names if name.endswith(".dist-info/entry_points.txt")]
            config = configparser.ConfigParser(interpolation=None, strict=True)
            config.optionxform = str
            for entry in entry_names:
                config.read_string(wheel.read(entry).decode())
            wrapper_names = set()
            for section in ["console_scripts", "gui_scripts"]:
                if config.has_section(section):
                    wrapper_names.update(config[section])
            for name in names:
                if name.endswith(".dist-info/RECORD"):
                    continue
                original = wheel.read(name)
                expected = original
                if name in scripts:
                    require(name.rsplit("/", 1)[1] not in wrapper_names, "fixed script is not an entrypoint wrapper")
                    expected = b"#!" + python.encode() + b"\n" + original.partition(b"\n")[2]
                    record = scripts[name]
                    actual = e2.read("dependency-verification/" + record["retained_as"])
                    require(actual == expected and record["original_wheel_member"] == identity(original)
                            and record["actual_installed_bytes"] == identity(actual)
                            and record["shebang_rewritten"] is True and record["scheme"] == "scripts",
                            "actual installed script body/interpreter")
                    entrypoints[name] = {"entry_point_members": {entry: identity(wheel.read(entry)) for entry in entry_names},
                                         "console_gui_names": sorted(wrapper_names), "overlap": False,
                                         "actual_installed_bytes": identity(actual)}
                require((package, name) in records and
                        {key: records[(package, name)][key] for key in ["bytes", "sha256"]} == identity(expected),
                        "original wheel vs observed installed payload")
                seen.add((package, name))
    if epoch == "E2":
        require(seen == set(records) and set(entrypoints) == set(scripts) and len(scripts) == 4, "full payload coverage")
    wheel_reports[epoch] = {"original_wheels": 53, "original_bytes": sum(pin["bytes"] for pin in PINS["packages"].values())}
    archive.close()

prepared_raw = e2.read("SOURCE/" + PREFIX + "evidence-epoch2/ORIGINAL.zip")
require(identity(prepared_raw) == PINS["prepared_artifact"], "original preparation input")
with zipfile.ZipFile(io.BytesIO(prepared_raw)) as prepared:
    panel_raw = prepared.read("REGENERATED_FIXED_PANEL.json")
    official_raw = prepared.read("responses/official-source.zip")
require(identity(panel_raw) == PINS["fixed_panel"], "same fixed panel")
panel = parse(panel_raw)
official = {}
with zipfile.ZipFile(io.BytesIO(official_raw)) as source:
    prefix = "SWE-Bench-Fork-" + PINS["official"]["commit"] + "/"
    for name, pin in PINS["official"]["files"].items():
        raw = source.read(prefix + name)
        require(len(raw) == pin["bytes"] and git_blob(raw) == pin["git_blob"], "unmodified official source")
        official[name] = identity(raw)
require(len(official) == 97 and parse(e2.read("generation/OFFICIAL_SOURCE_BEFORE.json")) ==
        parse(e2.read("generation/OFFICIAL_SOURCE_AFTER.json")) == official, "official source before/after")
generated = parse(e2.read("generation/RESULT.json"))
require(generated["status"] == "OFFICIAL_GENERATION_VERIFIED_NO_TASK_EXECUTION"
        and generated["official_function_calls_started"] == len(generated["outcomes"]) == 11, "eleven actual calls")
rows = []
for group, outcome in zip(panel["repositories"], generated["outcomes"], strict=True):
    selected, instance = group["selected"], group["selected"]["instance"]
    directory = "generation/row-" + str(selected["physical_row"]).zfill(4)
    require(outcome == parse(e2.read(directory + "/RESULT.json"))
            and outcome["repository"] == group["repository"] and outcome["physical_row"] == selected["physical_row"]
            and outcome["original_instance_id"] == instance["instance_id"]
            and outcome["status"] == "GENERATED" and outcome["invocation_started"] is True
            and outcome["function_returned"] is True, "fixed row execution identity")
    spec = parse(e2.read(directory + "/TEST_SPEC.json"))
    require(spec["instance_id"] == instance["instance_id"].lower() and spec["repo"] == instance["repo"].lower()
            and spec["version"] == instance["version"] and spec["arch"] == "x86_64", "official normalized identity")
    binding = parse(e2.read(directory + "/TEST_LIST_BINDING.json"))
    for key in ["FAIL_TO_PASS", "PASS_TO_PASS"]:
        decoded = parse(instance[key]) if isinstance(instance[key], str) else instance[key]
        require(spec[key] == decoded and binding[key] ==
                {"raw_type": type(instance[key]).__name__, "raw_json": identity(canonical(instance[key])),
                 "decoded_json": identity(canonical(decoded))}, "original raw/decoded test list binding")
    require(set(outcome["artifacts"]) == {"test_spec", "setup_env.sh", "setup_repo.sh", "eval.sh",
                                         "base.Dockerfile", "env.Dockerfile", "instance.Dockerfile"}, "seven row artifacts")
    for name, pin in outcome["artifacts"].items():
        require(identity(e2.read(directory + "/" + ("TEST_SPEC.json" if name == "test_spec" else name))) == pin,
                "actual generated artifact")
    require(all(outcome[key] is False for key in ["image_digest_verified", "producer_patch_bound", "physical_meter_verified"])
            and all(value.endswith(":latest") for value in outcome["mutable_image_tags"]), "missing execution authority")
    require(0 <= outcome["function_wall_ns"] <= outcome["row_wall_ns"]
            and 0 <= outcome["function_cpu_ns"] <= outcome["row_cpu_ns"], "nested row/function costs")
    rows.append({key: outcome[key] for key in ["physical_row", "original_instance_id", "official_instance_id",
                 "original_identity_equal", "function_wall_ns", "function_cpu_ns", "row_wall_ns", "row_cpu_ns",
                 "actual_http_calls", "mutable_image_tags"]})

calls = generated["http_calls"]
resources = {pin["url"]: pin for pin in PINS["resources"]}
events = [parse(line) for line in e2.read("generation/http/calls.jsonl").splitlines()]
require(len(calls) == 5 and len(events) == 10 and sum(row["actual_http_calls"] for row in rows) == 5, "five live HTTP spans")
for index, call in enumerate(calls):
    require(call["index"] == index and call["verified"] is True and call["final_url"] == call["url"]
            and call["url"] in resources and call["decoded_entity_bytes_observed"] == call["bytes"]
            and call["bytes"] <= 65536, "actual original resource response")
    require({key: call[key] for key in ["status", "content_type", "bytes", "sha256"]} ==
            {key: resources[call["url"]][key] for key in ["status", "content_type", "bytes", "sha256"]},
            "frozen resource bytes")
    require(identity(e2.read(f"generation/http/body-{index:02d}.bin")) ==
            {key: call[key] for key in ["bytes", "sha256"]}
            and events[index * 2]["phase"] == "start"
            and events[index * 2 + 1] == {"phase": "finish", **call}, "original HTTP intent/body/result")

loaded = parse(e2.read("generation/LOADED_MODULES.json"))
custody = parse(e2.read("LOADED_MODULE_CUSTODY.json"))
require(set(loaded) == set(custody), "loaded module coverage")
kinds = {}
for name, item in custody.items():
    require({key: item[key] for key in ["path", "bytes", "sha256"]} == loaded[name], "loaded module identity")
    retained = item["retained_as"]
    expected = {key: item[key] for key in ["bytes", "sha256"]}
    if retained == "original fixed wheel payload":
        require(item["path"] in payloads and expected ==
                {key: payloads[item["path"]][key] for key in ["bytes", "sha256"]}, "loaded wheel bytes")
    elif retained == "original official source archive":
        relative = item["path"].split("/official-source/", 1)[1]
        require(official[relative] == expected, "loaded original official module")
    elif retained == "qualified source snapshot":
        relative = item["path"].split("/qualification/", 1)[1]
        require(identity(e2.read("SOURCE/qualification/" + relative)) == expected, "loaded owner module")
    else:
        require(retained.startswith("runtime-modules/") and identity(e2.read(retained)) == expected, "retained runtime bytes")
    kinds[retained if not retained.startswith("runtime-modules/") else "runtime modules retained"] = \
        kinds.get(retained if not retained.startswith("runtime-modules/") else "runtime modules retained", 0) + 1
runtime = parse(e2.read("RUNTIME.json"))
for key in ["executable", "libpython"]:
    require(identity(e2.read(runtime[key]["retained_as"])) ==
            {name: runtime[key][name] for name in ["bytes", "sha256"]}, "actual interpreter/runtime bytes")
require(all(generated[key] == 0 for key in ["task_executions", "model_executions", "docker_executions"])
        and all(generated[key] is False for key in ["execution_permitted", "training_permitted",
             "payment_permitted", "adoption_permitted", "producer_patch_bound", "physical_meter_verified"]), "zero admission")
costs = {}
for epoch, result in [("E1", outer1), ("E2", outer2)]:
    costs[epoch] = {"driver_wall_ns": result["driver_wall_ns"], "driver_self_cpu_ns": result["driver_self_cpu_ns"],
                   "waited_command_user_cpu_ns": sum(row["child_user_cpu_ns"] for row in result["commands"]),
                   "waited_command_system_cpu_ns": sum(row["child_system_cpu_ns"] for row in result["commands"]),
                   "commands": result["commands"], "wheel_responses": result["wheel_downloads"]}
report = {"status": "ORIGINAL_ARCHIVES_INDEPENDENTLY_VERIFIED", "source": HEADS, "originals": ORIGINALS,
          "e1": {**e1_identity, "qualification_status": "FAILED", "packages_verified": 10,
                 "payload_files_verified": 444, "official_calls": 0, "source_after_present": False,
                 "actual_installed_script_bytes_present": False},
          "e2": {**e2_identity, "qualification_status": outer2["status"], "packages_verified": 53,
                 "payload_files_verified": 6682, "actual_installed_scripts_verified": 4, "official_calls": 11,
                 "physical_file_controls": 12, "source_unchanged": True, "official_source_files": 97,
                 "rows": rows, "http_calls": calls, "script_entrypoint_check": entrypoints,
                 "loaded_module_files": len(loaded), "module_custody_kinds": kinds},
          "wheels": wheel_reports, "costs": costs,
          "cost_rule": "Driver self CPU plus waited child CPU is the scoped process total. Function, row, import and HTTP spans are nested, never added again. Action bootstrap and physical remote/container costs are outside this scope.",
          "next_fixed_baseline": {"selection_rule": "first original frozen panel repository, no replacement",
                                 "physical_row": panel["repositories"][0]["selected"]["physical_row"],
                                 "instance_id": panel["repositories"][0]["selected"]["instance_id"]},
          "archive_programs_executed_by_reader": 0, "new_official_function_calls": 0,
          "new_task_model_docker_executions": 0, "reader": identity(Path(__file__).read_bytes())}
with (ROOT / "INDEPENDENT_READBACK.json").open("x") as handle:
    json.dump(report, handle, indent=2)
    handle.write("\n")
print(json.dumps({"status": report["status"], "e1": report["e1"],
                  "e2": {key: report["e2"][key] for key in ["members", "manifest", "actual_git_sources",
                        "packages_verified", "payload_files_verified", "actual_installed_scripts_verified",
                        "official_calls", "physical_file_controls", "loaded_module_files"]},
                  "next_fixed_baseline": report["next_fixed_baseline"]}))
