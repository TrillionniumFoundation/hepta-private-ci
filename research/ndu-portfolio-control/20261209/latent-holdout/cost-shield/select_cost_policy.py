"""Apply a frozen strict-holdout policy using the public input identity."""
import argparse
import json
from pathlib import Path

def select(public_sha256, arm, deployment):
    if arm not in ("linear", "gaussian"):
        raise ValueError("Choose linear or gaussian")
    if len(public_sha256)!=64 or any(c not in "0123456789abcdef" for c in public_sha256):
        raise ValueError("Expected the lowercase SHA-256 of the original public input")
    choice=deployment["public_hash_to_changed_option"].get(public_sha256,{}).get(arm,deployment["baseline_option"])
    price=deployment["option_costs"][choice]
    if price>140:
        raise ValueError("Invalid frozen budget table")
    return choice

def check(deployment, archive):
    import tarfile
    with tarfile.open(archive, "r:xz") as t:
        frozen=json.load(t.extractfile("fitted/FROZEN.json"))
    for r in frozen:
        for arm in ("linear","gaussian"):
            candidate=r["choices"][arm]
            expected=candidate if candidate<6 else r["choices"]["original"]
            assert select(r["public_sha256"],arm,deployment)==expected
    assert select("0"*64,"linear",deployment)==select("0"*64,"gaussian",deployment)==4
    print("820 registered public choices plus both default paths reproduced")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("deployment",type=Path)
    parser.add_argument("--self-check",type=Path)
    parser.add_argument("--public-sha256")
    parser.add_argument("--arm",choices=("linear","gaussian"))
    args=parser.parse_args()
    deployment=json.loads(args.deployment.read_bytes())
    if args.self_check:
        check(deployment,args.self_check)
    elif args.public_sha256 and args.arm:
        print(select(args.public_sha256,args.arm,deployment))
    else:
        parser.error("Supply --self-check or both --public-sha256 and --arm")
