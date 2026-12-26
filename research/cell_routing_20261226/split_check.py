"""Cross-check development and test references, runtime topology shape and native raw scores."""
import json
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def validate(d, ref, native, fixed):
    policy = fixed["policy"][d]
    if ref["policies"]["main"]["code"] != policy["picked"]["main"]:
        raise ValueError("main chosen after test")
    seen = set()
    for row in native:
        i = row["node"]
        if i in seen:
            raise ValueError("duplicate")
        seen.add(i)
        expected = ref["expected"][str(i)]
        if row["dev"] != expected["dev"] or row["test"] != expected["test"]:
            raise ValueError("score")
        proof = row["proposal"]
        if (proof is not None) != (i in policy["picked"]["full"]):
            raise ValueError("branch")
        if proof is None:
            continue
        hashes = [proof[k] for k in ("pre","post","plan","topology","original")]+proof["children"]
        if proof["deltas"] != 3 or len(set(hashes)) != 7 or len(hashes)!=7:
            raise ValueError("result structure")
        if any(len(bytes.fromhex(k))!=32 or not int(k,16) for k in hashes):
            raise ValueError("digest")
    if seen != set(map(int,ref["expected"])) or len(seen)!=policy["count"]:
        raise ValueError("omitted")
    if {1} | {i*2+b for i in policy["picked"]["full"] for b in [0,1]} != seen:
        raise ValueError("shape")


def check(folder=HERE, replay=None):
    fixed = json.loads((folder/"split_device.json").read_bytes())
    for d in ("airline","retail"):
        ref = json.loads((folder/("split_"+d+".json")).read_bytes())
        native = json.loads((folder/("split_"+d+"_native.json")).read_bytes())
        validate(d,ref,native,fixed)
        if replay:
            report, panels = replay
            if json.loads(report.read_bytes())[d]!=ref:
                raise ValueError("Python rerun")
            if sha256((panels/(d+".json")).read_bytes()).hexdigest()!=ref["driver"]:
                raise ValueError("input")
            actual = json.loads((panels/(d+".out")).read_bytes())
            if actual!=native:
                raise ValueError("Rust rerun")
    return True


if __name__ == "__main__":
    print(check(replay=tuple(map(Path,sys.argv[1:])) or None))
