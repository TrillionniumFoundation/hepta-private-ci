"""Rebind the dev-only readers in two sealed Q24 candidates to historical held.
No files are edited in place and no JavaScript is executed by this script.
"""
import argparse, hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PINNED = {"hpostint":["4756259c39c20c7aba799beda383e5dfe80190df8a389fa64733795deac2fc97","hguardSource","e6093cc212e54ad4b744e35b807870faa422adb20f11ebc34185644a1c2bdb46","967f68b606b1c3e45402a8a135ba2f8ee50b0315de50e313fc54b57ffb658f9c"],"hpostsec":["776e60f2d6af9badcd4881a4daba3527b4f2cb3ca03a3870fc1c1e8b5e401ebb","hsecSource","da701ae3a8b3d1a598ce1ba652e870382646149632e57702a8c9af0f9d220216","cc5741b722ca88ecff23d7416c45a4e1174c313c032b0f52666e0bda80417609"]}
PATCH = [["const part=\"dev\"","const part=\"held\""],["const files=tar(data),src=npz(files[\"basis.npz\"])","const files=tar(data),src=npz(files[\"basis.npz\"]),hold=npz(files[\"held.npz\"])\n src.held=hold.held;src.held_y=hold.held_y"],["return evaluate(()=>src,seed,algorithm,vm)","return evaluate(()=>src,seed,algorithm,vm,part)"]]


def check(ok):
    if not ok:
        raise ValueError("verification")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(directory=None):
    prepared = {}
    for key, (original, _, program, expected) in PINNED.items():
        tag = "_secant" if key == "hpostsec" else ""
        source = ROOT / ("history_rls_quota_q24" + tag + ".cjs")
        hia = ROOT / ("history_rls_quota_" + ("secant" if tag else "hia") + ".hepta")
        check(not source.is_symlink() and not hia.is_symlink())
        data, asm = source.read_bytes(), hia.read_bytes()
        check(digest(data) == original and digest(asm) == program)
        text = data.decode("ascii")
        prefix = text.split("function prove(", 1)[0]
        for old, new in PATCH:
            check(text.count(old) == 1)
            text = text.replace(old, new)
        check(text.split("function prove(", 1)[0] == prefix)
        raw = text.encode("ascii")
        check(digest(raw) == expected)
        prepared[source.name] = raw
        prepared[hia.name] = asm
    if directory is not None:
        directory.mkdir(mode=0o700, exist_ok=False)
        for n, data in prepared.items():
            with (directory / n).open("xb") as stream:
                stream.write(data)
    return {n:digest(data) for n,data in prepared.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--emit", type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.emit), sort_keys=True))
