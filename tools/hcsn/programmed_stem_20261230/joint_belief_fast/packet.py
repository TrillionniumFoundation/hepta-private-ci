"""Read both physical block-37 matrices independently of the inference process."""
from pathlib import Path
import hashlib
import json
import struct
import sys

D = Path(__file__).resolve().parent
E = D.parent
W = E.parent / "work"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check(ok):
    if not ok:
        raise ValueError("physical packet identity")


def recover(folder):
    pins = (E / "joint_join/PINS.json").read_bytes()
    check(sha(pins) == "b83666b8b3d0f2dc37472c994da9d843819a2a5c9e8ab597e49ae824105e4fd9")
    check(sha((E / "joint_emit/tasks.py").read_bytes()) ==
          "7e05872cc3c2c20e177d9e907563e8eebfe367943ed66df6f59300699c65edb4")
    sys.path[:0] = [str(W / "np"), str(E / "joint_emit")]
    from tasks import physical, np
    p = json.loads(pins)
    payloads = []
    for j, release in enumerate(p["versions"]):
        page = physical(folder / (str(j)+".f32"), 37, release)
        check(sha(page) == release["page"])
        raw = np.packbits(np.frombuffer(page, "u1"), bitorder="little").tobytes()
        rec = raw[5504:6440]
        check(sha(rec) == release["record"] and hashlib.sha256(rec[:-32]).digest() == rec[-32:])
        check(struct.unpack_from("<4sBBBBI", rec) == (b"JBA1", 1, j, 12, 28, 892))
        body = rec[12:-32]
        check(sha(body) == p["body"])
        payloads.append(body[636:])
    check(len(payloads) == 2 and payloads[0] == payloads[1] and len(payloads[0]) == 256)
    return payloads[0]


if __name__ == "__main__":
    sys.stdout.buffer.write(recover(W / "join31"))
