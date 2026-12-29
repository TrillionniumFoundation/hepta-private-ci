"""Extract only synthetic public fixture bytes from the recorded P414 run."""
from base64 import b64encode, b64decode
from hashlib import sha256
import json
from pathlib import Path
import sys


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return sha256(b).hexdigest()


def load(path, expected):
    b = path.read_bytes()
    check(sha(b) == expected, path.name)
    return b


def code(b):
    return b64encode(b).decode("ascii")


def freeze(p):
    script = "95fed0f50719885964493bbb2c373f80a9ab7f525cf0e425fdc97b5b762867d9"
    base = p/"responses"
    pins = load(p/"pins408.json", "8a0683c0d8085f00dbd28e442680469096e7feb736ee403e29926f853ad6abbb")
    idx = load(base/"index.bin", "bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785")
    rec = load(base/"run414.json", "9ff071320a12ca47b6cee2219263c70027feb077eb837fa6b1b5e594b746b335")
    batches = []
    for step in json.loads(rec)["steps"]:
        seq = step["sequence"]
        group = {}
        for role in step["roles"]:
            item = str(seq)+role
            source = json.loads((base/(item+".json")).read_bytes())
            sender = source["provider"]
            q = (base/(item+".req")).read_bytes()
            r = (base/(item+".reply")).read_bytes()
            check((sender["role"], sender["sequence"], sender["module"], sender["query"]) ==
                  (role, seq, script, sha(q)), "P414 query")
            check(b64decode(source["encoded"], validate=True) == r, "P414 reply")
            check(source["reply"]["response"] == dict(bytes=len(r),sha256=sha(r)), "P414 identity")
            group[role] = [code(q), code(r)]
        batches.append(group)
    return dict(source=sha(rec), index=code(idx), pins=code(pins), steps=batches)


if __name__ == "__main__":
    print(json.dumps(freeze(Path(sys.argv[1])), indent=2, sort_keys=True))
