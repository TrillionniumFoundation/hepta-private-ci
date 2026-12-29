"""Rebuild the exclusion index from public metadata. No audio is opened."""
import hashlib
import json
from pathlib import Path
import sys

PINS = "37d95fa941611bea4c083304397551154c9323d16608c335cf23487bd17fbd8d"
OLD = "1da883117f95638842dca1caa372c1ec0e9cf50bcf386daa9a9b3c69e999fba3"
NEW = "417d5db494f87997c792d0b43cc8768f3b01f8672fa3a7b298f18435772ba6f9"
REF = "26eb9aaf76e81b692f806f9140c2d2777410d7a1"
SPEAKERS = ["george", "jackson", "lucas", "nicolas", "theo", "yweweler"]


def need(x, why):
    if not x:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def checked(path, expected):
    data = Path(path).read_bytes()
    need(sha(data) == expected, "manifest")
    return json.loads(data)


def ranked(names, prefix):
    return sorted(names, key=lambda n: (sha((prefix+n).encode()), n))


def reproduce(pins, old):
    need(pins["publisher_commit"] == old["ref"] == REF, "FSDD version")
    rec = {r[0]:r for r in pins["records"]}
    need(len(rec) == len({r[2] for r in rec.values()}) == 3000, "identities")
    need(all(rec[r[0]] == r for r in old["rows"]), "development set")
    prior = {r[0] for r in old["rows"]}
    ndu = set()
    for speaker in SPEAKERS:
        names = [n for n in rec if n.split("_")[1] == speaker]
        ndu.update(ranked(names, "hepta-fsdd-subset-v1:2961:"+speaker+":")[:64])
    need(len(prior) == 600 and len(ndu) == 384 and not prior & ndu, "known prior work")
    blocked = {rec[n][2] for n in prior | ndu}
    groups = []
    rows = []

    def index(n):
        return int(n.split("_")[-1][:-4])

    for speaker in SPEAKERS:
        for digit in range(10):
            names = {f"{digit}_{speaker}_{i}.wav" for i in range(50)}
            free = [n for n in names - prior - ndu if rec[n][2] not in blocked]
            chosen = ranked(free, "hcsn-spoken31-v1/")[:12]
            need(len(chosen) == 12, "eligible recordings")
            groups.append(dict(speaker=speaker, digit=digit, prior=sorted(map(index,names & prior)),
                               ndu=sorted(map(index,names & ndu)), eligible=len(free),
                               selected=list(map(index,chosen))))
            rows.extend(rec[n] for n in chosen)
    need(len({r[2] for r in rows}) == 720 and sum(r[1] for r in rows) == 5120874,
         "new identities")
    return dict(ref=REF, columns=old["columns"], rows=rows), groups


def main():
    if len(sys.argv) != 4:
        raise SystemExit("split.py FSDD_RECORDING_PINS.json old_INDEX.json new_directory")
    obj, groups = reproduce(checked(sys.argv[1], PINS), checked(sys.argv[2], OLD))
    index = (json.dumps(obj, indent=1)+"\n").encode()
    need(sha(index) == NEW, "new acquisition order")
    out = Path(sys.argv[3])
    out.mkdir()
    for key, data in (("INDEX.json", index),
                      ("EXCLUSIONS.json", (json.dumps(groups, separators=(",",":"))+"\n").encode())):
        with (out/key).open("xb") as f:
            f.write(data)
        need((out/key).read_bytes() == data, "readback")
        print(key, sha(data))


if __name__ == "__main__":
    main()
