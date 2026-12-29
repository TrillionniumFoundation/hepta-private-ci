"""Construct the preregistered six-way aligned dev panel. Never use the test split."""
from collections import Counter
import json
from pathlib import Path
import sys
import tarfile
from suffix_inputs import ARCHIVE, LANG, HELD, SIZES, normalize, check, sha, body
from suffix_train import stream

LOCALES = LANG+("pt-PT","nl-NL","da-DK")


def train(folder):
    path = Path(folder)
    table = json.loads((path/"suffix_inputs.json").read_bytes())
    check(table["archive"]==ARCHIVE and table["sizes"]==list(SIZES) and
          table["held"]==list(HELD) and table["train_rows"]==8192,"fixed training basis")
    return {s:stream((path/(s+".train")).read_bytes(),table,s) for s in LANG}


def dev(archive):
    check(sha(Path(archive).read_bytes())==ARCHIVE,"archive pin")
    aligned = {}
    with tarfile.open(archive) as f:
        for j,language in enumerate(LOCALES):
            seen = set()
            for raw in f.extractfile("1.0/data/"+language+".jsonl"):
                r = json.loads(raw)
                if r["partition"]!="dev":
                    continue
                i = int(r["id"])
                check(r["locale"]==language and i not in seen,"dev input")
                seen.add(i)
                values = aligned.setdefault(i,[r["scenario"],[]])
                check(r["scenario"]==values[0] and len(values[1])==j,"dev alignment")
                values[1].append(normalize(r["utt"]))
            check(len(seen)==len(aligned)>0,"locale coverage")
    return aligned


def panel(archive,folder):
    known = set().union(*train(folder).values())
    source = dev(archive)
    excluded = Counter()
    rows = []
    for i in sorted(source,key=lambda i:(sha(("tree-dev-v1/"+str(i)).encode()),i)):
        scenario,z = source[i]
        if min(map(len,z))<16:
            excluded["short"] += 1
        elif any(s in known for s in z):
            excluded["repeated"] += 1
        else:
            rows.append([i,scenario,[s.hex() for s in z]])
            known.update(z)
    check(len(known)>0 and len(rows)>1 and len(rows)+sum(excluded.values())==len(source),"partition")
    by = Counter(s for i,s,z in rows)
    check(len(by)==18 and min(by[s] for s in HELD)>0,"scenarios")
    result = dict(archive=ARCHIVE,languages=list(LOCALES),dev=len(source),rows=len(rows),
                  discarded=excluded,scenarios=by,held=sum(by[s] for s in HELD),
                  within_id_equal=sum(len(set(z))<len(z) for i,s,z in rows),
                  sha=sha(body(rows)))
    return rows,result


def materialize(archive,folder,destination):
    rows,result = panel(archive,folder)
    with Path(destination).open("xb") as f:
        f.write(body(rows))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(body(materialize(*sys.argv[1:])))
