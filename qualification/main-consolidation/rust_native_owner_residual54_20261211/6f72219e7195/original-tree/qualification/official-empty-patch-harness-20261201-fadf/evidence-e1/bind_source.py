"""Bind the original failed-run source snapshot to independent Git tree identities."""
import gzip
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path("/tmp/hepta-empty-e1-readback-fadf-ccl_f82a")

def require(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def main():
    pins_raw = (ROOT/"SOURCE_PINS.json").read_bytes()
    require(hashlib.sha256(pins_raw).hexdigest()=="d34d389353977d07a3e4e9b3a865bf720860723fe279394c29e04db771cdeccb","independent source pin bytes")
    pins = json.loads(pins_raw)
    original = ROOT/"ORIGINAL.zip"
    with original.open("rb") as handle:
        whole = hashlib.file_digest(handle,"sha256").hexdigest()
    require(original.stat().st_size==116588529 and whole=="91eda5ae68678f86a765bf44755bfb66df5f4d4334cc9e41cbde7a8ff1ecba96","same complete original")
    extracted = ROOT/"EXTRACTED"
    extracted.mkdir(mode=0o700)
    with zipfile.ZipFile(original) as archive:
        names = archive.namelist()
        before = json.loads(archive.read("SOURCE_BEFORE.json"))
        after = json.loads(archive.read("SOURCE_AFTER.json"))
        require(before==after and before["head"]==pins["candidate"] and before["tree"]=="06c4d6b29d73ff230802806ef27d8852faa8762b" and before["status"]=="","exact unchanged actual source")
        require(len(pins["files"])==34 and set(before["files"])==set(pins["files"]),"complete source denominator")
        require({name[7:] for name in names if name.startswith("SOURCE/")}==set(pins["files"]),"all source members")
        source = {}
        for path,pin in sorted(pins["files"].items()):
            value = identity(archive.read("SOURCE/"+path))
            require(value["git_blob"]==pin["git_blob"] and value["bytes"]==pin["bytes"],"actual Git source: "+path)
            require({key:value[key] for key in ["bytes","sha256"]}==before["files"][path],"source observation: "+path)
            source[path] = value
        result = json.loads(archive.read("RESULT.json"))
        execution = json.loads(archive.read("execution/RESULT.json"))
        require(result["execution"]==execution and result["actual_supervisor_returncode"]==1,"original nested actual failure")
        require(result["status"]=="FAILED_OR_INCOMPLETE" and result["task_calls"]=="UNKNOWN","original outer failure is unchanged")
        require(execution["error"]=="do not adopt an existing unit" and execution["error_type"]=="RuntimeError","original cgroup refusal")
        require([row["name"] for row in execution["host_commands"]]==["unit-before-0"],"stopped at the first actual cgroup command")
        require(archive.read("execution/host-commands/000-unit-before-0.log")==b"loaded\n","actual slice LoadState bytes")
        controls = json.loads(archive.read("command-controls/RESULT.json"))
        dependencies = json.loads(archive.read("dependency-verification/RESULT.json"))
        bootstrap = json.loads(archive.read("BOOTSTRAP_RESULT.json"))
        require(controls["status"]=="OWNED_SUBPROCESS_CONTROLS_PASS" and controls["controls_passed"]==6,"original six physical controls")
        require(dependencies["status"]=="FIXED_WHEEL_AND_INSTALLED_PAYLOADS_VERIFIED" and dependencies["packages_verified"]==53 and dependencies["payload_files_verified"]==6682 and dependencies["script_payloads_verified"]==4,"original dependency gate")
        require(bootstrap["pure_controls"]==12 and bootstrap["official_generator_calls"]==0,"original bootstrap controls")
        selected = ["RESULT.json","execution/RESULT.json","SOURCE_BEFORE.json","SOURCE_AFTER.json",
                    "ORIGINAL_DEPENDENCIES.json","BOOTSTRAP_RESULT.json","command-controls/RESULT.json",
                    "dependency-verification/RESULT.json","execution/DOCKER_RUNTIME.json","execution/RESOURCES_BEFORE.json",
                    "execution/host-commands/000-unit-before-0.log","execution/host-commands/000-unit-before-0.intent.json",
                    "execution/host-commands/000-unit-before-0.started.json","execution/host-commands/000-unit-before-0.receipt.json",
                    "MANIFEST.json"]
        retained = {}
        for name in selected:
            raw = archive.read(name)
            target = extracted/name
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("xb") as handle:
                handle.write(raw)
            packed = gzip.compress(raw,mtime=0)
            with target.with_name(target.name+".gz").open("xb") as handle:
                handle.write(packed)
            require(gzip.decompress(packed)==raw,"standard gzip roundtrip")
            retained[name] = {"raw":identity(raw),"gzip":identity(packed)}
    report = {"status":"EXACT_34_SOURCE_BYTES_AND_ORIGINAL_FAILURE_BOUND","candidate":pins["candidate"],"source_files":source,
              "original_outer_task_calls":"UNKNOWN","original_supervisor_returncode":1,
              "observed_first_unit_stdout":"loaded\n","retained":retained,
              "derived_reached_stage":"Fixed source and complete command/exception trace end before creation intent, image pull or worker call; original UNKNOWN is not rewritten",
              "reported_engineering_passes":{"packages":53,"installed_payloads":6682,"script_bodies":4,"wheel_controls":12,"owned_process_controls":6},
              "hosted_final_fmt":"NOT_RUN","hosted_blob_policy":"NOT_RUN","archive_execution":False,
              "raw_original_persistence":"Current original Actions artifact and verified local file; separate durable large-object save still pending",
              "reader":identity(Path(__file__).read_bytes()),"source_pins":identity(pins_raw)}
    with (ROOT/"SOURCE_READBACK.json").open("x") as handle:
        json.dump(report,handle,indent=2)
        handle.write("\n")
    print(json.dumps({"status":report["status"],"source_files":len(source),"original_outer_task_calls":"UNKNOWN",
                      "selected_originals":len(retained),"readback":identity((ROOT/"SOURCE_READBACK.json").read_bytes())}))

if __name__=="__main__":
    main()
