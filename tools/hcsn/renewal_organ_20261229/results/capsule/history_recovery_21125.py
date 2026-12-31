"""Verify a recovery from an intact sibling object in the same historical commit.
No binary input is executed, deserialized as an object, extracted, or rewritten.
"""
import argparse, hashlib, pathlib, json


def check(ok):
    if not ok:
        raise ValueError("verification")


def identify(data, record):
    check(len(data) == record["n"])
    check(hashlib.sha256(data).hexdigest() == record["sha"])
    oid = hashlib.sha1(("blob %d\0" % len(data)).encode() + data).hexdigest()
    check(oid == record["oid"])


def read(p, record):
    check(p.is_file() and not p.is_symlink() and p.stat().st_size == record["n"])
    data = p.read_bytes()
    identify(data, record)
    return data


def occurrences(obj, digest, key="", depth=0):
    check(depth <= 30)
    if not isinstance(obj, (dict, list)):
        return 0
    pairs = obj.items() if isinstance(obj, dict) else enumerate(obj)
    pairs = list(pairs)
    values = [v for _, v in pairs if isinstance(v, str)]
    suffix = "qualification/rollback-owner-copy/owner.bin"
    if any(s.endswith(suffix) for s in values + [str(key)]) and digest in values:
        return 1
    return sum(occurrences(v, digest, k, depth + 1) for k, v in pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("donor", type=pathlib.Path)
    parser.add_argument("manifest", type=pathlib.Path)
    args = parser.parse_args()
    receipt = pathlib.Path(__file__).with_suffix(".json")
    info = json.loads(receipt.read_bytes())
    check(info["ref"] == "f96ac595e14585f6d0046560e5a5497211817065")
    check(info["start"] == 0 and info["stop"] == info["target"]["n"] == 40)
    check(info["method"] == "reconstructed_prefix_not_direct_fetch")
    check(info["target"]["oid"] == "7940d0fe299073136ae06c10944de4a6e106b98a")
    check(info["donor"]["oid"] == "34ab075abd1e2643ea50eb96f8803a146d5f5e49")
    check(info["manifest"]["oid"] == "e9c7156a7849b2cbb300c0a93df78ab080358fc9")
    donor = read(args.donor, info["donor"])
    manifest = read(args.manifest, info["manifest"])
    identify(donor[:40], info["target"])
    count = occurrences(json.loads(manifest), info["target"]["sha"])
    check(count > 0 and count == info["manifest"]["matched_entries"])
    print("same-commit prefix, both object IDs, SHA256 and delivery manifest verified")
