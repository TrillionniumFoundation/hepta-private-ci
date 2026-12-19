#!/usr/bin/env python3
"""ROOT independent original ZIP reception; pure data, no scientific execution."""
from pathlib import Path, PurePosixPath
import base64, hashlib, io, json, zipfile
ROOT=Path("/tmp/hepta_ndu_20261217")
expected=json.loads((ROOT/"geometry_expected.json").read_bytes())
pieces=sorted(ROOT.glob("geometry_part_*.b64"))
assert len(pieces)==9
encoded="".join(p.read_text("ascii").strip() for p in pieces)
raw=base64.b64decode(encoded,validate=True)
assert len(raw)==expected["zip"]["bytes"]
assert hashlib.sha256(raw).hexdigest()==expected["zip"]["sha256"]
archive=ROOT/"ndu_three_root_linear_diagnostic_originals_33.zip"
if archive.exists():
    assert archive.read_bytes()==raw
else:
    archive.write_bytes(raw)
out=ROOT/"geometry_originals"
out.mkdir(exist_ok=True)
records={}
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    names=z.namelist()
    assert len(names)==33 and len(set(names))==33
    assert set(names)==set(expected["files"])|{"RESULT.json"}
    assert sum(x.file_size for x in z.infolist())==7134994
    assert z.testzip() is None
    for name in names:
        p=PurePosixPath(name)
        assert not p.is_absolute() and ".." not in p.parts and "." not in p.parts
        data=z.read(name)
        record=expected["result"] if name=="RESULT.json" else expected["files"][name]
        digest=hashlib.sha256(data).hexdigest()
        assert len(data)==record["bytes"] and digest==record["sha256"],name
        target=out/name
        target.parent.mkdir(parents=True,exist_ok=True)
        assert not target.is_symlink()
        if target.exists():
            assert target.read_bytes()==data
        else:
            target.write_bytes(data)
        records[name]={"bytes":len(data),"sha256":digest,
                       "git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
observed=json.loads((out/"RESULT.json").read_bytes())
assert observed["completed_files"]==expected["files"]
report={"schema":"root.independent.geometry-zip-reception.v1",
        "all_originals_verified":True,"members":33,"expanded_bytes":7134994,
        "zip":{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
               "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()},
        "crc_all_passed":True,"raw_result_preserved":True,
        "candidate_or_model_calls":0,"files":records}
(ROOT/"GEOMETRY_ZIP_ROOT_RECEPTION.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({k:v for k,v in report.items() if k!="files"}))
