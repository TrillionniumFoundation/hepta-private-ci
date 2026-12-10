"""Read the exact e2 artifact and all manifest bytes; never execute archived code."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path("/tmp/hepta-empty-e2-readback-fadf-3xs31l4z")
EXPECTED_BYTES = 207234378
EXPECTED_SHA = "5a9b2253cc0c4b84cd36e802900786deb1e74a1df5e89ca4915232bd68025c23"

def require(value, message):
    if not value:
        raise ValueError(message)

def identity_stream(handle):
    digest = hashlib.sha256()
    count = 0
    for block in iter(lambda:handle.read(1024*1024),b""):
        count += len(block)
        digest.update(block)
    return {"bytes":count,"sha256":digest.hexdigest()}

def main():
    with (ROOT/"ORIGINAL.zip").open("rb") as handle:
        original = identity_stream(handle)
    require(original == {"bytes":EXPECTED_BYTES,"sha256":EXPECTED_SHA},"whole fixed original")
    with zipfile.ZipFile(ROOT/"ORIGINAL.zip") as archive:
        members = archive.namelist()
        require(len(members)==624 and len(set(members))==624,"all original file members")
        require(all(not item.is_dir() for item in archive.infolist()),"only file members")
        manifest = json.loads(archive.read("MANIFEST.json"))
        require(len(manifest)==623 and set(members)==set(manifest)|{"MANIFEST.json"},"complete original manifest coverage")
        for name,pin in sorted(manifest.items()):
            with archive.open(name) as handle:
                require(identity_stream(handle)==pin,"original member bytes: "+name)
        names = ["RESULT.json","SOURCE_BEFORE.json","SOURCE_AFTER.json","BOOTSTRAP_RESULT.json",
                 "execution/RESULT.json","CODE_CUSTODY.json","execution/cgroup-owner/ACTUAL_PARENT_OWNER.json",
                 "execution/cgroup-owner/CREATE_INTENT.json","execution/cgroup-owner/CPU_RECEIPT.json"]
        selected = {name:json.loads(archive.read(name)) for name in names if name in members}
        commands = {}
        for name in members:
            if name.startswith("execution/host-commands/") and name.endswith((".log",".receipt.json")):
                raw = archive.read(name)
                commands[name] = raw.decode("utf-8",errors="replace")
        report = {"status":"WHOLE_ORIGINAL_AND_ALL_623_MANIFEST_ENTRIES_VERIFIED",
                  "original":original,"members":624,"manifest_entries":623,
                  "reader_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  "selected":selected,"execution_host_commands":commands,"all_member_names":members,
                  "source_before_after_equal":selected.get("SOURCE_BEFORE.json")==selected.get("SOURCE_AFTER.json"),
                  "archive_code_execution":False,"new_task_execution":False}
    with (ROOT/"READBACK_INITIAL.json").open("x") as handle:
        json.dump(report,handle,indent=2)
        handle.write("\n")
    outer = selected.get("RESULT.json",{})
    execution = selected.get("execution/RESULT.json",{})
    print(json.dumps({"status":report["status"],"members":624,"manifest_entries":623,
                      "original_task_calls":outer.get("task_calls"),"outer_status":outer.get("status"),
                      "outer_error":outer.get("error"),"outer_traceback":outer.get("traceback"),
                      "execution":execution,"commands":commands,
                      "custody_status":selected.get("CODE_CUSTODY.json",{}).get("status"),
                      "source_before_after_equal":report["source_before_after_equal"]}))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
