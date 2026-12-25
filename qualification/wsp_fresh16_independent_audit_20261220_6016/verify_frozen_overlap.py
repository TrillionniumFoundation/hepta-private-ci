"""Compare independent original prelaunch and completed archives as data."""
from pathlib import Path
import hashlib,json,zipfile
BASE=Path(__file__).parent
sha=lambda b:hashlib.sha256(b).hexdigest()
frozen=BASE/"frozen_materialized/Hepta_WSP_Joint196_Fresh16_Frozen_R4_20261220.private.zip"
completed=BASE/"materialized/Hepta_WSP_Joint196_Fresh16_Completed_R4_20261220.private.zip"
assert (len(frozen.read_bytes()),sha(frozen.read_bytes()))==(1317636,"863f009d5de677cec9d28b6ff7d5816a19eb22831570ae4937ed03d11f688be1")
assert (len(completed.read_bytes()),sha(completed.read_bytes()))==(5320126,"532445ac35cde2e181a072a9b8962a7b5758b56ae1c2f0bdf1bd15548e47c089")
with zipfile.ZipFile(frozen) as f,zipfile.ZipFile(completed) as c:
    fm=json.loads(f.read("PRELAUNCH_PACKET_MANIFEST.private.json"))
    assert set(fm["files"])==set(f.namelist())-{"PRELAUNCH_PACKET_MANIFEST.private.json"}
    rows=[]
    for name,pin in fm["files"].items():
        a,b=f.read(name),c.read(name)
        assert a==b and len(a)==pin["bytes"] and sha(a)==pin["sha256"],name
        rows.append({"name":name,"bytes":len(a),"sha256":sha(a)})
    assert len(rows)==68
    result={"schema":"wsp601614-fresh16-original-freeze-byte-overlap-v1",
            "status":"ALL_68_PRELAUNCH_CONTENT_MEMBERS_BYTE_IDENTICAL_TO_COMPLETED_PACKET",
            "frozen_archive_bytes":1317636,"frozen_archive_sha256":sha(frozen.read_bytes()),
            "frozen_library_file_id":"libfile_fde3_f-9e20721e562881918738eb7206b6f8bd_8da960a3c0b48191a74898256d846263",
            "completed_archive_bytes":5320126,"completed_archive_sha256":sha(completed.read_bytes()),
            "complete_11_source_47_input_and_all_other_preparation_content_preserved":True,
            "science_or_RNG_or_source_imports":0,"members":rows}
out=BASE/"PRELAUNCH_BYTE_EQUALITY_AUDIT.json"
with out.open("x") as stream:json.dump(result,stream,sort_keys=True,indent=2);stream.write("\n")
print(json.dumps({"status":result["status"],"bytes":out.stat().st_size,"sha256":sha(out.read_bytes())}))

