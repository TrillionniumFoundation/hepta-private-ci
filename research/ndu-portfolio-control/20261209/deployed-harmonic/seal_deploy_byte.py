"""Seal and re-open the complete originals including the independently reviewed deliveries."""
import hashlib
import json
import sys
import tarfile
from pathlib import Path


def pin(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def package(dest, items):
    paths = dict(items)
    assert len(paths) == len(items)
    temporary = dest.with_suffix(".partial")
    assert not dest.exists() and not temporary.exists()
    with tarfile.open(temporary, "w:gz", compresslevel=3) as archive:
        for name, path in sorted(items):
            info = archive.gettarinfo(str(path), arcname=name)
            info.uid = info.gid = info.mtime = 0
            info.uname = info.gname = ""
            with path.open("rb") as src:
                archive.addfile(info,src)
    verified = set()
    payload_bytes = 0
    with tarfile.open(temporary, "r:gz") as archive:
        for member in archive:
            assert member.name in paths and member.name not in verified and member.isfile()
            verified.add(member.name)
            path = paths[member.name]
            assert hashlib.file_digest(archive.extractfile(member), "sha256").hexdigest() == pin(path)
            assert member.size == path.stat().st_size
            payload_bytes += member.size
    assert verified == set(paths)
    temporary.rename(dest)
    return dict(bytes=dest.stat().st_size,sha256=pin(dest),members=len(paths),decoded_original_bytes=payload_bytes)


def main(base):
    results = {}
    for key, owner, sub, index, extras in [
        ("deploy","certified-deployment-512-v1","original-512","ORIGINALS.json",["BLOCK_RECORDS.json","RESULT.json"]),
        ("byte","natural-grid-probe-v1","byte-head-44fits-original","ALL_FILES.json",["RESULT.json"])
    ]:
        directory = base / owner
        original = directory / sub
        inventory = json.loads((original/index).read_bytes())
        items = [(n,original/n) for n in list(inventory)+[index]+extras]
        results[key+"-full"] = package(directory/(key+"-complete-originals-v1.tar.gz"), items)
        if key == "deploy":
            selected = [(n,f) for n,f in items if "/media/" in n or n.endswith("BLOCK.json") or "/" not in n]
            selected.append(("INDEPENDENT.json",directory/"REVIEW.json"))
        else:
            selected = [(n,f) for n,f in items if n.endswith(("/delivery/text.txt","/FIT.json","/TEST.json")) or n in ["RESULT.json",index,"FROZEN_FEATURES.pt"]]
            selected.append(("INDEPENDENT.json",directory/"BYTE_INDEPENDENT_REVIEW.json"))
        results[key+"-delivery"] = package(directory/(key+"-delivery-review-v1.tar.gz"),selected)
        print(key,results[key+"-full"],results[key+"-delivery"],flush=True)
    (base/"JOINT_DEPLOY_AND_BYTE_ORIGINALS_V1.json").write_text(json.dumps(results,indent=2)+"\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
