"""Verify the original complete failed artifact without executing archive content."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path("/tmp/hepta-empty-e1-readback-fadf-ccl_f82a")
ORIGINAL = ROOT/"ORIGINAL.zip"

def identity_stream(handle):
    digest = hashlib.sha256()
    count = 0
    for raw in iter(lambda: handle.read(1024*1024), b""):
        digest.update(raw)
        count += len(raw)
    return {"bytes":count,"sha256":digest.hexdigest()}

def require(value,message):
    if not value:
        raise ValueError(message)

def main():
    with ORIGINAL.open("rb") as handle:
        original = identity_stream(handle)
    require(original=={"bytes":116588529,"sha256":"91eda5ae68678f86a765bf44755bfb66df5f4d4334cc9e41cbde7a8ff1ecba96"},"whole original identity")
    with zipfile.ZipFile(ORIGINAL) as archive:
        members = archive.namelist()
        require(len(members)==327 and len(set(members))==327,"all 327 original members")
        manifest = json.loads(archive.read("MANIFEST.json"))
        require(len(manifest)==326 and set(members)==set(manifest)|{"MANIFEST.json"},"all 326 original manifest members")
        require(all(not item.is_dir() for item in archive.infolist()),"only original file members")
        for name,pin in sorted(manifest.items()):
            with archive.open(name) as handle:
                require(identity_stream(handle)==pin,"original member identity: "+name)
        selected = {}
        for name in ["RESULT.json","SOURCE_BEFORE.json","SOURCE_AFTER.json","ORIGINAL_DEPENDENCIES.json",
                     "BOOTSTRAP_RESULT.json","execution/RESULT.json","execution/CGROUP_RESULT.json"]:
            if name in members:
                selected[name] = json.loads(archive.read(name))
        commands = [name for name in members if name.startswith("commands/") and name.endswith(".receipt.json")]
        report = {"status":"WHOLE_ORIGINAL_AND_MANIFEST_VERIFIED","original":original,"members":327,"manifest_entries":326,
                  "reader_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  "source_before_after_equal":selected.get("SOURCE_BEFORE.json")==selected.get("SOURCE_AFTER.json"),
                  "selected":selected,"command_receipt_paths":commands,"all_member_names":members,
                  "archive_execution":False,"new_task_execution":False}
    with (ROOT/"READBACK_INITIAL.json").open("x") as handle:
        json.dump(report,handle,indent=2)
        handle.write("\n")
    print(json.dumps({"status":report["status"],"members":327,"manifest_entries":326,
          "source_before_after_equal":report["source_before_after_equal"],
          "result":selected.get("RESULT.json"),"execution":selected.get("execution/RESULT.json"),
          "bootstrap":selected.get("BOOTSTRAP_RESULT.json"),"commands":commands}))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
