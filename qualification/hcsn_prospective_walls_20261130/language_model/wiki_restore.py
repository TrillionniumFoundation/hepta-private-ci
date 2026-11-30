"""Reassemble hash-verified selected larger network checkpoint parts."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile


def restore(directory,manifest,out):
    m=json.loads(manifest.read_text());chunks=[]
    for rec in m["parts"]:
        data=(directory/rec["name"]).read_bytes()
        assert len(data)==rec["size"] and hashlib.sha256(data).hexdigest()==rec["sha256"]
        chunks.append(data)
    packed=b"".join(chunks)
    assert hashlib.sha256(packed).hexdigest()==m["zip_sha256"]
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        assert z.namelist()==[m["member"]]
        raw=z.read(m["member"])
    assert len(raw)==m["original_size"] and hashlib.sha256(raw).hexdigest()==m["original_sha256"]
    out.write_bytes(raw)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("parts",type=Path);p.add_argument("manifest",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    restore(a.parts,a.manifest,a.out)
