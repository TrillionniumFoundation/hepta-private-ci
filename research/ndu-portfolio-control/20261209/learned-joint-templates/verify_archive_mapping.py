"""Verify the exact reconstruction of every delivery payload from the compact archive."""
import csv
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path


def main(path, destination):
    with tarfile.open(path) as archive:
        contents={m.name:archive.extractfile(m).read() for m in archive if m.isfile()}
    index=json.loads(contents["ALL_FILES.json"])["file_sha256"]
    names=set()
    nbytes=0
    samples=0
    for row in csv.DictReader(io.StringIO(contents["delivered/DELIVERIES.csv"].decode())):
        samples+=1
        for kind,file in [("text","text.txt"),("image","image.png"),("audio","audio.wav"),("video","video.apng")]:
            name="delivered/"+row["relative_dir"]+"/"+file
            assert name not in names
            names.add(name)
            sha=row[kind+"_sha256"]
            data=contents["media-content-dictionary/"+sha]
            assert hashlib.sha256(data).hexdigest()==sha==index[name]["sha256"]
            assert len(data)==index[name]["bytes"]
            nbytes+=len(data)
    for n,b in contents.items():
        if n!="ALL_FILES.json":
            assert index[n]=={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
    assert set(index)==names|(set(contents)-{"ALL_FILES.json"})
    assert (samples,len(names),nbytes)==(11200,44800,30141783)
    result=dict(archive_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),compact_members=len(contents),
                reconstructed_deliveries=samples,reconstructed_media=len(names),media_bytes=nbytes,
                complete_member_inventory_entries=len(index))
    destination.write_text(json.dumps(result,indent=2)+"\n")
    print(result)


if __name__=="__main__":
    main(*(Path(x) for x in sys.argv[1:]))
