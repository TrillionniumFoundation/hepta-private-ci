"""Reconstruct public originals in a new directory; never execute candidates."""
import argparse,hashlib,json
from pathlib import Path
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);a=p.parse_args()
    src=Path(__file__).resolve().parent;out=Path(a.output).absolute()
    m=json.loads((src/"ORIGINAL_FILE_MAP_V1.json").read_text())
    if out.exists():raise FileExistsError("new output required")
    out.mkdir(mode=0o700)
    for r in m["files"]:
        data=b"".join((src/n).read_bytes() for n in r["published_parts"])
        if len(data)!=r["bytes"] or hashlib.sha256(data).hexdigest()!=r["sha256"]:raise ValueError(r["logical_original_path"])
        target=out/r["logical_original_path"];target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as f:f.write(data)
    print(json.dumps({"public_originals":len(m["files"]),"science_calls":0}))
if __name__=="__main__":main()
