"""Create the static public conformance inputs on the controller only."""
import argparse
import hashlib
import json
from pathlib import Path

PROJECTION="5dec43b8a5c59462bfa0fb9c9d89e0f450a0ad19431d864482bf6882a58b0538"
SEEDS={"libraries.bin":11,"runtime.bin":12,"base.bin":21,"tokenizer.bin":22}
P=Path(__file__).resolve().parent


def generate(projection):
    b=projection.read_bytes()
    if hashlib.sha256(b).hexdigest()!=PROJECTION:
        raise ValueError("frozen projection")
    table=json.loads(b)["cells"]
    out={"vector449.json":(json.dumps(table,sort_keys=True,indent=2)+"\n").encode()}
    for name,start in SEEDS.items():
        cycle=bytes((start+k)&255 for k in range(251))
        copies,tail=divmod(32769,len(cycle))
        out[name]=cycle*copies+cycle[:tail]
    return out


def main():
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("--projection",type=Path,default=P.parent/"work441"/"projection441.json")
    args=p.parse_args()
    outputs=generate(args.projection)
    args.directory.mkdir(parents=True,exist_ok=True)
    for name,b in outputs.items():
        dest=args.directory/name
        if not dest.exists():
            with dest.open("xb") as f:
                f.write(b)
        if dest.read_bytes()!=b:
            raise ValueError("fixture mismatch")
    print(json.dumps({name:[len(b),hashlib.sha256(b).hexdigest()] for name,b in outputs.items()},sort_keys=True))


if __name__=="__main__":
    main()
