"""Trusted transport helper for one pre-pinned JSON object. No archive extraction."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

PINS={
    "jhandoff.java": "bf5656a18a01f998b6f01e36a875ff7eaad7f211ebb4713377e8f8ee44a6d6c9",
    "jhandoff.py": "062216b3d26f128b6048e3894b5cd1c757ce14ea366e64ed1709113d0a1c4da1",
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
    with TemporaryDirectory(prefix="jhandoff-src-") as scratch:
        for k,b in files.items():
            (Path(scratch)/k).write_bytes(b)
        subprocess.run([sys.executable,"-IB","jhandoff.py"],cwd=scratch,stdin=subprocess.DEVNULL,
                       check=True,timeout=360)


if __name__=="__main__":
    main()
