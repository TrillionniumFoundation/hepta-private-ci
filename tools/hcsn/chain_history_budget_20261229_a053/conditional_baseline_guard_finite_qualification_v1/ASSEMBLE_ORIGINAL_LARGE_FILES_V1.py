"""Reassemble immutable byte chunks. No candidate or oracle execution."""
import argparse
import hashlib
import json
from pathlib import Path

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent
    target=Path(args.output)
    target.mkdir(exist_ok=False)
    manifest=json.loads((source/"CHUNK_MANIFEST_V1.json").read_bytes())
    restored=[]
    for entry in manifest["large_files"]:
        parts=[]
        for item in entry["chunks"]:
            relative=Path(item["path"])
            if relative.is_absolute() or ".." in relative.parts:raise ValueError("invalid chunk path")
            raw=(source/relative).read_bytes()
            if len(raw)!=item["bytes"] or hashlib.sha256(raw).hexdigest()!=item["sha256"]:
                raise ValueError("chunk identity mismatch")
            parts.append(raw)
        full=b"".join(parts)
        if len(full)!=entry["bytes"] or hashlib.sha256(full).hexdigest()!=entry["sha256"]:
            raise ValueError("whole original identity mismatch")
        relative=Path(entry["original_path"])
        if relative.is_absolute() or ".." in relative.parts:raise ValueError("invalid output path")
        path=target/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:f.write(full)
        restored.append({"path":str(path),"bytes":len(full),"sha256":entry["sha256"]})
    print(json.dumps({"restored":restored,"candidate_calls":0,"reference_calls":0},sort_keys=True))
if __name__=="__main__":main()
