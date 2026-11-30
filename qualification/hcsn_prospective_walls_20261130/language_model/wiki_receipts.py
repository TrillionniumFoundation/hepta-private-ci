"""Put immutable complete per-seed receipts in deterministic, checksum-addressable ZIP files."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def archive(source, target):
    target.mkdir(parents=True,exist_ok=True)
    result={}
    for arm in ("physical","reference","lif","transformer","hybrid","ngram"):
        for seed in (17,41,73):
            raw=source/f"{arm}-{seed}.json"
            if not raw.exists():
                continue
            data=raw.read_bytes();receipt=json.loads(data)
            assert (receipt["arm"],receipt["seed"])==(arm,seed)
            assert receipt["marks"]["8M"]["full_test"]["n"]==1289088
            path=target/f"{arm}-{seed}.zip"
            info=zipfile.ZipInfo(raw.name,(2026,11,30,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            with zipfile.ZipFile(path,"w") as f:f.writestr(info,data,compresslevel=9)
            with zipfile.ZipFile(path) as f:assert f.read(raw.name)==data
            result[path.name]={"bytes":path.stat().st_size,
                "archive_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                "member_sha256":hashlib.sha256(data).hexdigest()}
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("target",type=Path)
    a=p.parse_args();manifest=archive(a.source,a.target)
    (a.target/"index.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
