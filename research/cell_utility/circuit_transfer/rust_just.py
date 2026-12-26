"""Bundle pinned upstream just recipes and apply one local research patch."""
from base64 import b64encode
from hashlib import sha1,sha256
import json
import lzma
import re
from pathlib import Path
import sys

from rust_bundle import bundle,HERE
from rust_just_worker import LOCK

TOOLING={
    "justfile":"a215a76cf407ace9715bca39c20497014e7dd4dc",
    ".cargo/config.toml":"997a73ad9294548674ff7c9dd8f2b0fb8e38c00f",
    "codex-rs/.config/nextest.toml":"b4d157a15341bce7a32d6a1eb7003787d3ede138",
    "codex-rs/.cargo/config.toml":"8a6f2c11ee7afbb11f7033ef3390fb1c57b4cd44",
    "scripts/format.py":"4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb",
    "scripts/just-shell.py":"bb2db6ebc4312a301ee39d2793fde16289d046d8",
    "scripts/run-nextest.py":"1ed63abe84267b320cbfb0123a70aac5507f4595",
}


def scoped(text):
    # Nextest rejects package selectors absent from this three-crate projection.
    # Every omitted profile entry is restricted by a positive, absent package.
    foreign={"codex-app-server-protocol","codex-app-server","codex-core","codex-windows-sandbox",
             "codex-hepta-learning-ledger","codex-hepta-operations","codex-hepta-supervisor"}
    parts=re.split(r"(?m)(?=^\[)",text)
    keep=[]
    removed=[]
    for section in parts:
        m=re.search(r"(?m)^filter = 'package\(([a-z0-9-]+)\) & ",section)
        if m and m.group(1) in foreign:
            if not section.startswith("[[profile.") or ".overrides]]" not in section:
                raise ValueError("scope")
            removed.append(m.group(1))
        else:
            keep.append(section)
    if len(removed)!=10 or set(removed)!=foreign:
        raise ValueError("projected overrides")
    return "".join(keep)


def build(base,tools,script,mode="scoped",scope="core"):
    if scope not in ("core","suite"):
        raise ValueError("scope")
    data={"codex-rs/"+k:v for k,v in bundle(base).items()}
    for name,pin in TOOLING.items():
        raw=(tools/name).read_bytes()
        if sha1(b"blob %d\0"%len(raw)+raw).hexdigest()!=pin:
            raise ValueError(name)
        data[name]=raw.decode()
    if mode in ("scoped","long"):
        name="codex-rs/.config/nextest.toml"
        data[name]=scoped(data[name])
        if mode=="long":
            old='slow-timeout = { period = "30s", terminate-after = 2 }'
            if data[name].split("[profile.default.junit]")[0].count(old)!=1:
                raise ValueError("time limit")
            data[name]=data[name].replace(old,old.replace("= 2","= 12"),1)
    elif mode!="original":
        raise ValueError("projection mode")
    lock=(HERE/"rust_reduced.lock").read_bytes()
    if sha256(lock).hexdigest()!=LOCK:
        raise ValueError("lock")
    data["codex-rs/Cargo.lock"]=lock.decode()
    data["sequence_empty.patch"]=(HERE/"sequence_empty.patch").read_text()
    body=json.dumps(data,sort_keys=True,separators=(",",":")).encode()
    digest=sha256(body).hexdigest()
    payload=b64encode(lzma.compress(body,preset=5)).decode()
    worker=(HERE/"rust_just_worker.py").read_text()
    raw=(worker+"\nexercise('"+payload+"','"+digest+"',"+str(scope=="suite")+")\n").encode("ascii")
    if len(raw)>=1048576:
        raise ValueError("capacity")
    with script.open("xb") as f:
        f.write(raw)
    print(len(raw),digest,sha256(raw).hexdigest())


if __name__=="__main__":
    build(*map(Path,sys.argv[1:4]),*sys.argv[4:])
