"""Trusted transport helper for one pre-pinned JSON object. No archive extraction."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

PINS={
    "jguard.java": "cb234f875b7b71b8d020fdb56010be3026f421ee70c45a6df59cbd9a88bf7d95",
    "jguard.py": "4780deaddb1cfd967a6587e6b161f64a3f9904e8625f452cb3c3b299e5f6a546",
    "jguard_index.py": "85d80345408c4eecbacfcf7b8cd7c1b198ef5f1ab3ed3d15ca7334ea347f037d",
    "jhandoff.java": "bf5656a18a01f998b6f01e36a875ff7eaad7f211ebb4713377e8f8ee44a6d6c9",
    "jhandoff_owner.py": "9450eb4cb45e2712ea683236ed6c5aac270acf4b2595ce0c19b3e140a52f1a02",
    "pcast_cpu.json": "e4bf8fac1ccdbc49cb689e34fe70fb0237a04d388adbb5c2ba3505b6a6b6b386",
    "regional_hosts.json": "a3735922ea848c571d03288cd015ae0376e355ade140b5d447c504e69e4ae5c1"
}


def unique(pairs):
    if len(pairs)!=len(dict(pairs)):
        raise ValueError("duplicate member")
    return dict(pairs)


def main():
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError("run -IB")
    payload=sys.stdin.buffer.read(65537)
    if len(payload)>65536:
        raise ValueError("packet size")
    data=json.loads(payload.decode("utf-8"),object_pairs_hook=unique)
    if type(data) is not dict or set(data)!=set(PINS):
        raise ValueError("packet shape")
    files={k:data[k].encode("utf-8") for k in PINS}
    for k,b in files.items():
        if sha256(b).hexdigest()!=PINS[k]:
            raise ValueError("pin mismatch "+k)
    with TemporaryDirectory(prefix="jguard-src-") as scratch:
        for k,b in files.items():
            (Path(scratch)/k).write_bytes(b)
        subprocess.run([sys.executable,"-IB","jguard.py"],cwd=scratch,stdin=subprocess.DEVNULL,
                       check=True,timeout=480)


if __name__=="__main__":
    main()
