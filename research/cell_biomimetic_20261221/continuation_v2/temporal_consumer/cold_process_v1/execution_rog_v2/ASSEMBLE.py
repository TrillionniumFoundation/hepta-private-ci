#!/usr/bin/env python3
"""Verify ordered archive parts and write exact originals into a new directory. No extraction or execution."""
from pathlib import Path,PurePosixPath
import argparse,hashlib,json,os
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    base=Path(__file__).resolve().parent
    manifest=json.loads((base/"ARCHIVE_PARTS.json").read_bytes())
    output=args.output.absolute()
    assert output.parent.resolve(strict=True)==output.parent
    output.mkdir(exist_ok=False)
    for item in manifest["archives"]:
        name=item["name"]
        assert Path(name).name==name and name not in (".","..")
        digest=hashlib.sha256();total=0
        with (output/name).open("xb") as target:
            for piece in item["parts"]:
                rel=PurePosixPath(piece["path"])
                assert not rel.is_absolute() and ".." not in rel.parts and str(rel)==piece["path"]
                source=base/rel
                assert source.resolve(strict=True).is_relative_to(base) and not source.is_symlink()
                data=source.read_bytes()
                assert len(data)==piece["bytes"]<=512000
                assert hashlib.sha256(data).hexdigest()==piece["sha256"]
                target.write(data);digest.update(data);total+=len(data)
            target.flush();os.fsync(target.fileno())
        assert total==item["bytes"] and digest.hexdigest()==item["sha256"]
        print(name,total,digest.hexdigest())
if __name__=="__main__":
    main()
