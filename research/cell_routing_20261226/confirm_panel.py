"""Only public corpus IDs determine which prompts are scored."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import tarfile

import numpy as np

from chapter_replication import check,digest,save
from chapter_score import MASS,describe
from prefix_experiment import PANEL
from heads_panel import encode,decode

PLAN = "f23c6c40712606af59f1f430d1a56613fd858c26"


def key(i):
    return sha256(("hepta-heads-528c/"+str(i)).encode("ascii")).digest(),i


def make(archive,panel,out):
    check(digest(archive)==MASS and digest(panel)==PANEL,"input")
    manifest = json.loads(panel.read_bytes())
    exclude = {int(j) for v in manifest["ids"].values() for j,_ in v}
    data,seen = {},{}
    with tarfile.open(archive,"r|gz") as f:
        for entry in f:
            m = re.fullmatch(r"1\.0/data/([A-Za-z0-9-]+)\.jsonl",entry.name)
            if not m:
                continue
            k = m.group(1)
            check(k not in data,"duplicate locale")
            data[k],seen[k] = {},set()
            used = set()
            for line in f.extractfile(entry):
                x = json.loads(line)
                i = int(x["id"])
                check(x["locale"]==k and i not in used,"id")
                used.add(i)
                word = x["utt"].encode("utf8")
                if x["partition"]=="train":
                    data[k][i] = word
                else:
                    check(x["partition"] in ("dev","test"),"partition")
                    seen[k].add(word)
    locales = sorted(data)
    ids = sorted(data[locales[0]])
    check(len(locales)==51 and ids and all(sorted(data[k])==ids and seen[k] for k in locales),
          "paired train")
    a = [j for j in ids if j not in exclude]
    b = [j for j in a if all(data[k][j] not in seen[k] for k in locales)]
    c = [j for j in b if all(len(data[k][j])>=2 for k in locales)]
    chosen = sorted(c,key=key)[:2048]
    check(len(chosen)>1,"denominator")
    stats = dict(n=len(chosen),all=len(ids),prior=len(ids)-len(a),text=len(a)-len(b),
                 short=len(b)-len(c),candidates=len(c),
                 digest=sha256(np.asarray(chosen,dtype="<u8").tobytes()).hexdigest())
    print(stats,flush=True)
    out.mkdir(mode=0o700)
    groups = {}
    for k in locales:
        seq = [data[k][j] for j in chosen]
        desc = describe(seq)
        path = out/(k+".bin")
        path.write_bytes(encode(seq))
        check(decode(path,desc)==seq,"payload")
        groups[k] = dict(**desc,duplicates=len(seq)-len(set(seq)))
    save(out/"confirm_panel.json",dict(plan=PLAN,archive=MASS,prior=PANEL,groups=groups,
         selection=stats,locales=locales,source=digest(Path(__file__)),export_text=False))


if __name__=="__main__":
    make(*(Path(x).resolve() for x in sys.argv[1:]))
