"""Read only public text and split metadata. Never extract the archive to the file system."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import tarfile
import unicodedata

LANG = ("en-US","de-DE","es-ES","fr-FR","zh-CN","ja-JP","ko-KR","ar-SA","pt-PT","tr-TR")
SPLITS = ("train","dev","test")
SAMPLES = (12,2,4)
ARCHIVE = "amazon-massive-dataset-1.0.tar.gz"
PIN = "7df623fd2d300a4d235d6ee5bd396c9a28258d3a0ccb29abdb054506eba153f8"


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def body(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


def digest(v):
    return sha256(body(v)).hexdigest()


def order(key):
    return sha256(("massive-528c-93/"+key).encode("ascii")).hexdigest()


def tidy(text):
    return " ".join(unicodedata.normalize("NFKC",text).lower().split())


def read(path):
    require(path.stat().st_size==39500415 and sha256(path.read_bytes()).hexdigest()==PIN,"source bytes")
    docs = {}
    with tarfile.open(path,"r|gz") as t:
        for entry in t:
            if not entry.name.endswith(".jsonl"):
                continue
            lang = Path(entry.name).stem
            if lang not in LANG:
                continue
            require(lang not in docs and entry.isfile() and entry.size<64*1024**2,"member")
            observed = {}
            stream = t.extractfile(entry)
            for line in stream:
                r = json.loads(line)
                k = str(r["id"])
                require(r["locale"]==lang and k.isdigit() and k not in observed and
                        r["partition"] in SPLITS and isinstance(r["utt"],str),"schema "+lang)
                observed[k] = (r["partition"],r["scenario"],r["intent"],r["utt"])
            docs[lang] = observed
    require(set(docs)==set(LANG),"language inventory")
    return docs


def keyset(original):
    menus = defaultdict(set)
    groups = defaultdict(list)
    for k,(p,d,a,_) in original.items():
        menus[d].add(a)
        groups[p,a].append(k)
    labels = sorted({a for row in menus.values() for a in row})
    domains = sorted(menus)
    require(sum(map(len,menus.values()))==len(labels)==60 and len(domains)<=26 and
            max(map(len,menus.values()))<=26,"tasks")
    owners = [next(j for j,d in enumerate(domains) if a in menus[d]) for a in labels]
    ids = {}
    for p,quota in zip(SPLITS,SAMPLES,strict=True):
        selected = []
        for label in labels:
            selected.extend(sorted(groups[p,label],key=order)[:quota])
        ids[p] = selected
    require(sum(map(len,ids.values()))==len(set().union(*map(set,ids.values()))),"split intersection")
    return domains,labels,owners,ids


def choices(ids,english,labels):
    output = {}
    for p in SPLITS:
        per_label = Counter()
        result = []
        for k in ids[p]:
            label = english[k][2]
            langs = [per_label[label]%4] if p=="train" else range(4 if p=="dev" else 10)
            per_label[label]+=1
            for j in langs:
                result.append((k,j,labels.index(label)))
        output[p] = sorted(result,key=lambda r:(order(r[0]),r[1]))
    return output


def views(docs):
    english = docs[LANG[0]]
    domains,labels,owners,ids = keyset(english)
    which = choices(ids,english,labels)
    selected = set().union(*map(set,ids.values()))
    for lang in LANG:
        require(all(k in docs[lang] and docs[lang][k][:3]==english[k][:3] for k in selected),
                "parallel labels "+lang)
    visible = []
    prior = set()
    flags = []
    samples = {}
    for p in SPLITS:
        phrases = []
        for k,j,label in which[p]:
            value = docs[LANG[j]][k][3]
            require(value.strip() and "<|" not in value,"template boundary")
            phrases.append(value)
            if p=="train":
                prior.add(value)
            if p=="test":
                flags.append(int(value in prior))
        visible.extend(phrases)
        count = Counter(r[2] for r in which[p])
        samples[p] = dict(rows=len(phrases),sources=len(ids[p]),texts=digest(phrases),
                          quotas=[count[j] for j in range(60)],selection=digest(which[p]))
    compact = {p:[[int(k),labels.index(english[k][2])] for k in ids[p]] for p in SPLITS}
    require(all(str(int(k))==k for k in selected),"decimal ids")
    train = {tidy(t) for t in prior}
    normalized = [int(tidy(t) in train) for t in visible[-len(flags):]]
    manifest = dict(source=PIN,locales=LANG,domains=domains,actions=labels,owners=owners,
                    ids=compact,samples=samples,exact="".join(map(str,flags)),
                    normalized="".join(map(str,normalized)))
    return manifest,visible


def flatten(doc):
    original = {}
    ids = {}
    for p in SPLITS:
        ids[p] = []
        for n,a in doc["ids"][p]:
            ids[p].append(str(n))
            original[str(n)] = (p,None,doc["actions"][a])
    selected = choices(ids,original,doc["actions"])
    for p in SPLITS:
        require(digest(selected[p])==doc["samples"][p]["selection"],"selection")
    return [(p,*v) for p in SPLITS for v in selected[p]]


if __name__=="__main__":
    root = Path(sys.argv[1])
    doc,phrases = views(read(root/ARCHIVE))
    require(len(flatten(doc))==len(phrases),"sample panel")
    for name,obj in (("massive_panel.json",doc),("local_text93.json",phrases)):
        b = body(obj)+b"\n"
        with (root/name).open("xb") as f:
            f.write(b)
        print(name,len(b),sha256(b).hexdigest(),flush=True)
