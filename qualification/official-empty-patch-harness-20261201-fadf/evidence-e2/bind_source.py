"""Read fixed e2 source/runtime bytes and failure receipts; execute no archive code."""
import gzip
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path("/tmp/hepta-empty-e2-readback-fadf-3xs31l4z")


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def numeric(pin):
    return {key: pin[key] for key in ("bytes", "sha256")}


def main():
    pins_raw = (ROOT / "SOURCE_PINS.json").read_bytes()
    require(hashlib.sha256(pins_raw).hexdigest() ==
            "5048d5dc02c09cb4e627b48bc0b6e6de7732ef6932b2a5f3e424c8a1af52d46f", "independent pins")
    pins = json.loads(pins_raw)
    original = (ROOT / "ORIGINAL.zip").open("rb")
    require(original.seek(0, 2) == 207234378, "whole original length")
    original.seek(0)
    require(hashlib.file_digest(original, "sha256").hexdigest() ==
            "5a9b2253cc0c4b84cd36e802900786deb1e74a1df5e89ca4915232bd68025c23", "whole original SHA")
    original.seek(0)
    retained, source, runtime = {}, {}, {}
    extracted = ROOT / "EXTRACTED"
    extracted.mkdir(mode=0o700)
    with original, zipfile.ZipFile(original) as archive:
        names = archive.namelist()
        manifest = json.loads(archive.read("MANIFEST.json"))
        require(len(names) == len(set(names)) == 624 and len(manifest) == 623 and
                set(names) == set(manifest) | {"MANIFEST.json"}, "complete original member set")

        def read(name):
            raw = archive.read(name)
            require(name == "MANIFEST.json" or numeric(identity(raw)) == manifest[name], "original member: " + name)
            return raw

        before, after = (json.loads(read(name)) for name in ("SOURCE_BEFORE.json", "SOURCE_AFTER.json"))
        require(before == after and before["head"] == pins["candidate"] and
                before["tree"] == pins["tree"] and before["status"] == "", "unchanged actual source")
        require(len(pins["files"]) == 35 and set(before["files"]) == set(pins["files"]) ==
                {name[7:] for name in names if name.startswith("SOURCE/")}, "all 35 source files")
        for path, pin in sorted(pins["files"].items()):
            value = identity(read("SOURCE/" + path))
            require(value["git_blob"] == pin["git_blob"] and value["bytes"] == pin["bytes"], "actual Git source: " + path)
            require(numeric(value) == before["files"][path], "actual source observation")
            source[path] = value
        result, execution = (json.loads(read(name)) for name in ("RESULT.json", "execution/RESULT.json"))
        require(result["execution"] == execution and result["actual_supervisor_returncode"] == 1, "actual nested failure")
        require(result["status"] == "FAILED_OR_INCOMPLETE" and result["task_calls"] == "UNKNOWN", "preserve raw failure")
        require(execution["error_type"] == "RuntimeError" and execution["error"] ==
                "actual command failed: unit-file-inventory", "original pre-create refusal")
        require([row["name"] for row in execution["host_commands"]] ==
                ["loaded-unit-inventory", "unit-file-inventory"], "exact two original commands")
        command_members = []
        for index, row in enumerate(execution["host_commands"]):
            prefix = "execution/host-commands/" + str(index).zfill(3) + "-" + row["name"]
            require(json.loads(read(prefix + ".receipt.json")) == row and row["returncode"] == index, "actual returncode")
            require(read(prefix + ".log") == b"" and row["stdout_bytes"] == 0, "actual merged stdout/stderr empty")
            command_members.extend(prefix + suffix for suffix in (".intent.json", ".started.json", ".receipt.json", ".log"))
        require(not any(name.startswith(("execution/worker/", "execution/cgroup-owner/")) for name in names), "no creation/worker receipts")
        commands = [row["name"] for row in result["commands"]]
        require("final-fix" not in commands and "final-fmt" not in commands and
                not any("blob-policy" in name for name in commands), "final gates not reached")
        controls = json.loads(read("command-controls/RESULT.json"))
        dependencies = json.loads(read("dependency-verification/RESULT.json"))
        bootstrap = json.loads(read("BOOTSTRAP_RESULT.json"))
        require(controls["status"] == "OWNED_SUBPROCESS_CONTROLS_PASS" and controls["controls_passed"] == 6, "six original controls")
        require(dependencies["status"] == "FIXED_WHEEL_AND_INSTALLED_PAYLOADS_VERIFIED" and
                (dependencies["packages_verified"], dependencies["payload_files_verified"], dependencies["script_payloads_verified"]) ==
                (53, 6682, 4), "original dependency gate")
        require(bootstrap["pure_controls"] == 12 and bootstrap["official_generator_calls"] == 0, "original bootstrap scope")
        custody = json.loads(read("CODE_CUSTODY.json"))
        reports = ["outer-code/FILES.json", "execution/loaded-code/FILES.json"]
        require(custody["status"] == "OBSERVED_CODE_BYTES_PARTIAL" and custody["required_report_count"] == 3 and
                custody["missing_reports"] == ["execution/worker/loaded-code/FILES.json"] and
                set(custody["loaded_reports"]) == set(reports), "explicit partial custody")
        installed = json.loads(read("dependency-verification/INSTALLED_PAYLOADS.json"))
        installed_after = json.loads(read("INSTALLED_PAYLOADS_AFTER.json"))
        require(len(installed) == 6682 and installed_after == {path: numeric(pin) for path, pin in installed.items()}, "observed installed identities stable")
        observed = dict(json.loads(read("HOST_TOOL_FILES_BEFORE.json"))["files"])
        for name in reports:
            report = json.loads(read(name))
            require(custody["loaded_reports"][name] == {"modules": len(report["modules"]), "files": len(report["files"])}, "actual report counts")
            for path, pin in report["files"].items():
                require(path not in observed or observed[path] == pin, "same observed file")
                observed[path] = pin
        require(set(observed) == set(custody["files"]) and len(observed) == 467, "complete observed file set")
        kinds = {}
        for path, pin in custody["files"].items():
            require(numeric(pin) == observed[path], "observed pin")
            kind = pin["kind"]
            kinds[kind] = kinds.get(kind, 0) + 1
            if kind == "observed_host_runtime":
                name = pin["retained_as"]
                if name not in runtime:
                    runtime[name] = numeric(identity(read(name)))
                require(runtime[name] == numeric(pin), "retained actual runtime bytes")
            elif kind == "candidate_source":
                require(numeric(source[pin["relative"]]) == numeric(pin), "observed source bytes")
            elif kind == "fixed_original_wheel":
                require(installed[path] == {key: pin[key] for key in ("package", "member", "bytes", "sha256")}, "observed wheel binding")
            else:
                raise ValueError("unexpected origin in this fixed artifact")
        require(kinds == {"observed_host_runtime": 291, "candidate_source": 10, "fixed_original_wheel": 166}, "all actual custody kinds")
        require(len(runtime) == 291 and sum(pin["bytes"] for pin in runtime.values()) == custody["retained_runtime_bytes"] ==
                234554957, "all retained runtime bytes")
        selected = ["RESULT.json", "execution/RESULT.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json", "CODE_CUSTODY.json",
                    "ORIGINAL_DEPENDENCIES.json", "BOOTSTRAP_RESULT.json", "command-controls/RESULT.json",
                    "dependency-verification/RESULT.json", "execution/DOCKER_RUNTIME.json", "execution/RESOURCES_BEFORE.json",
                    "MANIFEST.json", "HOST_TOOL_FILES_BEFORE.json", "INSTALLED_PAYLOADS_AFTER.json",
                    "dependency-verification/INSTALLED_PAYLOADS.json"] + command_members + reports
        for name in selected:
            raw = read(name)
            target = extracted / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as handle:
                handle.write(raw)
            packed = gzip.compress(raw, mtime=0)
            with target.with_name(target.name + ".gz").open("xb") as handle:
                handle.write(packed)
            require(gzip.decompress(packed) == raw, "standard gzip roundtrip")
            retained[name] = {"raw": identity(raw), "gzip": identity(packed)}
    report = {"status": "EXACT_35_SOURCE_BYTES_PARTIAL_CUSTODY_AND_ORIGINAL_FAILURE_BOUND", "candidate": pins["candidate"],
              "source_files": source, "source_before_after_equal": True, "original_outer_task_calls": "UNKNOWN",
              "original_supervisor_returncode": 1, "actual_host_commands": [{"name": row["name"], "returncode": row["returncode"],
              "merged_stdout_stderr_bytes": 0} for row in execution["host_commands"]], "retained": retained,
              "derived_reached_stage": "Fixed source and complete command/exception trace end before creation intent, pull or worker call; raw UNKNOWN is unchanged",
              "reported_engineering_passes": {"packages": 53, "installed_payloads": 6682, "script_bodies": 4, "wheel_controls": 12, "process_controls": 6},
              "partial_custody": {"status": custody["status"], "missing_reports": custody["missing_reports"], "kinds": kinds,
              "actual_retained_runtime_objects": 291, "actual_retained_runtime_bytes": 234554957,
              "installed_scope": "6682 before/after observed hashes; this reader does not reread all original installed files"},
              "hosted_final_fmt": "NOT_RUN", "hosted_blob_policy": "NOT_RUN", "archive_execution": False,
              "large_original_persistence": "Actions and verified local original; separate Library transfer failed, no successful ID",
              "reader": identity(Path(__file__).read_bytes()), "source_pins": identity(pins_raw)}
    with (ROOT / "SOURCE_READBACK.json").open("x") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"status": report["status"], "source_files": len(source), "original_outer_task_calls": "UNKNOWN",
                      "retained_originals": len(retained), "readback": identity((ROOT / "SOURCE_READBACK.json").read_bytes())}))


if __name__ == "__main__":
    main()
