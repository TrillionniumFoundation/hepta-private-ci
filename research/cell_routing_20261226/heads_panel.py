"""Build aligned evaluation streams on the private execution host."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import tarfile

import numpy as np

from chapter_replication import check,save,digest,BOOK,pin
from chapter_score import MASS,LOCALES,describe
from prefix_experiment import PANEL
from mixture_extra import LANGS,STREAMS
from mixture_fit import EXTRA

PLAN = "0ad6abb4d437038f47d32e47813491ee6a79e81f"


def read(archive,panel):
    check(digest(archive)==MASS and digest(panel)==PANEL,"input")
    public = json.loads(panel.read_bytes())
    exclude = {int(j) for v in public["ids"].values() for j,_ in v}
    test,dev = {},{}
    with tarfile.open(archive,"r|gz") as f:
        for entry in f:
            match = re.fullmatch(r"1\.0/data/([^/]+)\.jsonl",entry.name)
            if match is None:
                continue
            k = match.group(1)
            check(re.fullmatch("[a-zA-Z0-9-]+",k) and k not in test,"locale filename")
            test[k],dev[k] = {},{}
            for line in f.extractfile(entry):
                x = json.loads(line)
                check(x["locale"]==k,"locale key")
                split = x["partition"]
                if split in ("dev","test"):
                    i = int(x["id"])
                    data = test[k] if split=="test" else dev[k]
                    check(i not in data,"duplicate")
                    data[i] = x["utt"].encode("utf8")
    check(set((*LOCALES,*LANGS))<=test.keys() and all(dev.values()),"locales")
    return exclude,test,dev


def panel_of(keys,exclude,test,dev):
    ids = sorted(test[keys[0]])
    check(len(ids)==2974 and all(sorted(test[k])==ids for k in keys),"IDs")
    seen = {k:set(dev[k].values()) for k in keys}
    a = [i for i in ids if i not in exclude]
    b = [i for i in a if all(test[k][i] not in seen[k] for k in keys)]
    c = [i for i in b if all(len(test[k][i])>=2 for k in keys)]
    check(len(c)>1,"denominator")
    proof = dict(total=len(ids),remove_ids=len(ids)-len(a),remove_texts=len(a)-len(b),
                 remove_short=len(b)-len(c),n=len(c),
                 ids=sha256(np.array(c,dtype="<u8").tobytes()).hexdigest())
    return {"test_"+k:[test[k][i] for i in c] for k in keys},proof


def encode(rows):
    return b"".join(len(r).to_bytes(4,"little")+r for r in rows)


def decode(path,proof):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest()==proof["stream"],"payload")
    out = []
    i = 0
    while i<len(raw):
        n = int.from_bytes(raw[i:i+4],"little")
        check(n>=2 and i+4+n<=len(raw),"record")
        out.append(raw[i+4:i+4+n])
        i += 4+n
    check(describe(out)==proof,"roundtrip")
    return out


def build(repo,book,archive,panel,old,new,out):
    pin(repo,book)
    import corpus
    chapters,_ = corpus.load_book(book,BOOK)
    check(digest(old)==STREAMS and digest(new)==EXTRA,"previous")
    a,b = [json.loads(v.read_bytes()) for v in (old,new)]
    exclude,test,dev = read(archive,panel)
    languages = sorted(set(test)-set(LOCALES)-set(LANGS))
    print("new",len(languages),languages,flush=True)
    other = {}
    for k,src in (("validation",(9,10)),("reset",(11,12))):
        seq = [chapters[i].tobytes() for i in src]
        other[k] = [r[j:j+65] for r in seq for j in range(0,len(r)-1,64)]
        if k=="reset":
            other["carry"] = seq
    for k in LOCALES:
        other[k] = [dev[k][i] for i in sorted(dev[k])]
    proof = []
    for keys in (LOCALES,LANGS,languages):
        rows,info = panel_of(keys,exclude,test,dev)
        other.update(rows)
        proof.append(info)
    check(proof[0]["ids"]==a["paired"]["ids"] and proof[1]==b["paired"],"selection")
    print("paired",proof,flush=True)
    out.mkdir(mode=0o700)
    groups = {}
    for k,seq in other.items():
        record = describe(seq)
        check(record["short"]==0,"length")
        if k in a["groups"] or k in b["groups"]:
            prior = {**a["groups"],**b["groups"]}[k]
            check(all(record[j]==prior[j] for j in record),"old rows")
        path = out/(k+".bin")
        path.write_bytes(encode(seq))
        check(decode(path,record)==seq,"bytes")
        groups[k] = record
    save(out/"heads_panel.json",dict(plan=PLAN,prior=[STREAMS,EXTRA],languages=languages,
        archive=MASS,panel=PANEL,book=BOOK,groups=groups,counts=proof,
        source=digest(Path(__file__)),raw_export=False))


if __name__=="__main__":
    build(*(Path(p).resolve() for p in sys.argv[1:]))
