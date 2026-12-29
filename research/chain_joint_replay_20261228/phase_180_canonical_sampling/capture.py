"""Offline source-side projection. Parse scripts as text only. Never dispatch a run."""
import ast
import base64
import hashlib
import json
import lzma
from pathlib import Path
import re
import zlib

HERE = Path(__file__).resolve().parent
SOURCE = "cbbe776867b3ed014031d016a1b807b3a2010f750928111ad0fbb5afa71c05bb"
TAGS = {
    "rog-s180ticks": ("5a0cbc6f3e9af5088b7de76f55c7afaaafaf4350ce80c754320f85c3e231a198",
                      "1d51d9f05192073c2f4ce64f2fa1c4afc8e91cead02a49549a62b554e2836784"),
    "rog-s180receipt": ("74c4f968faa91d38420e23c093ffc7b4309cf7078b03d66d35d386b7445050fc",
                        "c58597df7e3d0ea2edd767ab28a735fef1adeba521e0e44d6588c773b012aaa6"),
    "rog-s180rog": ("d4cd9af05910d8ccddbe0efefeda33fbee7d132326fef470e2e2176e6cc958b5",
                    "c9dbb4ad902a176fa18c91ca6a80af99a841ae7944b32045a78ba811b07bfc67"),
    "desktop-s180desk": ("8bb6cee996d4ea7ea5cb3e1922fbac51ab44fdf06119ffad003e29ac69ae37d3",
                         "c9dbb4ad902a176fa18c91ca6a80af99a841ae7944b32045a78ba811b07bfc67"),
}
HISTORY = {
    "local": "70d3dcc0ca472cfb3d68ff811ea96f065beed67b59344921c234f08f39fffb22",
    "colab": "99c99e2098fa0910372d491a594121cd1a7e45ec8d5963950359526e04e9183e",
}
CITATIONS = {
    "experiment.py": ("ca0c26f4f37e40283b66ddfa09030bff6f35ae9f82f8ca37be9f7f06faa8669b",
                      [(102, 127), (133, 140)]),
    "sampled_root.py": ("35d3e2367f45706db9fbb6d35debf46911717d3399068fa92e492ff0d749a8bc",
                        [(32, 52), (67, 71), (212, 236), (253, 268)]),
    "ticks180.py": (SOURCE, [(7, 10), (17, 45), (47, 49), (50, 87), (89, 108)]),
}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def formatted(data):
    return (json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("ascii")


def pin(path, digest):
    raw = path.read_bytes()
    check(sha(raw) == digest, path.name)
    return raw


def project(root=HERE.parent):
    source = pin(root / "cloud/ticks180.py", SOURCE)
    history = root / "new178/root"
    result = dict(citations={}, executions={})
    for name, (digest, spans) in CITATIONS.items():
        lines = (source if name == "ticks180.py" else pin(history / name, digest)).splitlines(True)
        result["citations"][name] = {"sha256": digest, "lines": [
            [first, last, sha(b"".join(lines[first-1:last]))] for first, last in spans]}
    for key, (log_sha, runner_sha) in TAGS.items():
        log = json.loads(pin(root / "logs" / (key+"-succeeded.json"), log_sha))
        check(log["job_id"] == (root / "runs" / (key+".job")).read_text().strip(), "job")
        check(key == log["host"]+"-"+log["tag"], "job host")
        text = pin(root / "runs" / (key+".py"), runner_sha).decode()
        if key == "rog-s180ticks":
            m = re.search(r"^raw=zlib.decompress\(base64.b64decode\('([A-Za-z0-9+/=]+)'\)\)$",
                          text, flags=re.MULTILINE)
            check(m and zlib.decompress(base64.b64decode(m[1], validate=True)) == source, "dispatch")
            check("'--accelerator','cpu'" in text and "'--artifact','ticks180.json'" in text and
                  "'--timeout','360'" in text, "plan")
        elif key == "rog-s180receipt":
            check("v['intent']['source_sha256']==pin((d/'ticks180.py').read_bytes())" in text
                  and "v['artifact_manifest']['ticks180.json']=={'sha256':pin(b),'size':len(b)}" in text
                  and "assert b==q.read_bytes()" in text, "receipt script")
        else:
            literal, = [x[2:-9] for x in text.splitlines() if x.startswith("b=") and x.endswith(".encode()")]
            check(ast.literal_eval(literal).encode() == source, "mirror script")
            check("run('python3','-IBO',str(src),cwd=w" in text, "mirror arguments")
        # Only the pinned outputs are retained, excluding all private job identifiers.
        result["executions"][key] = {
            "log_sha256": log_sha, "wrapper_sha256": runner_sha,
            "state": log["state"], "exit": log["exit"], "output": log["output"]}
    raw = {k:pin(history / ("results_"+k+".json"), v).decode() for k,v in HISTORY.items()}
    return {"receipts.json": formatted(result), "ticks180.py": source,
            "old.xz64": base64.b64encode(lzma.compress(formatted(raw))) + b"\n",
            **{k+".json": (root / ("replay180/"+k+".json")).read_bytes()
               for k in ("rog", "desktop", "colab")}}


if __name__ == "__main__":
    for name, raw in project().items():
        with (HERE / name).open("xb") as file:
            file.write(raw)
        print(name, sha(raw))
