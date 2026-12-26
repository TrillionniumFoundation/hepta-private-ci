"""Read the named D inputs, separating all labels. Only unlabelled strings determine overlap groups."""
from collections import Counter
from hashlib import sha1
import json
from pathlib import Path
import subprocess
import sys

from mixed_source import REV, normalized
from sense_prepare import HERE, check, digest, dump, put
from trace_source import rows

PLAN = "37f77ad22827bbbca2b15a4198a7d37993ba8a9f677682ec141a776e704304c2"
SOURCES = {"MixATIS":"55eb11c243bda057d45188700d0a8282e0654f7d", "MixSNIPS":"785fb441e4e0e6e8a437c10a01d86cf42c98eb7c"}


def read(repo, domain):
    ref = REV + ":data/" + domain[3:] + "/test.txt"
    base = ["git", "-C", repo, "--no-lazy-fetch"]
    oid = subprocess.check_output(base+["rev-parse",ref]).decode().strip()
    check(oid==SOURCES[domain],"D member")
    raw = subprocess.check_output(base+["cat-file","blob",oid])
    check(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid,"source bytes")
    pending = []
    for line in raw.decode().splitlines():
        columns = line.split()
        if len(columns)==2:
            pending.append(columns[0])
        elif len(columns)==1:
            ans = sorted(set(columns[0].split("#")))
            check(pending and all(ans),"row")
            yield " ".join(pending), ans
            pending = []
        else:
            check(not columns and not pending,"delimiter")
    check(not pending,"trailing tokens")


def split(repo, old, out):
    check(digest(HERE/"FOLLOW_PLAN.md")==PLAN,"D protocol")
    out.mkdir(mode=0o700)
    before = set()
    sources = {}
    for d in SOURCES:
        for part in ("train","dev","test"):
            file = old/d/part/"free"/"items"
            spec = "mixed_"+d+"_"+part+".json"
            check(digest(file)==json.loads((HERE/spec).read_bytes())["free"],"old inputs")
            sources[spec] = digest(file)
            before.update(normalized(s) for _,s in rows(file))
    table = {k:list(read(repo,k)) for k in SOURCES}
    wanted = {normalized(s) for a in table.values() for s,_ in a}
    # All complete contiguous token spans, without substrings inside words.
    lengths = sorted({len(x.split()) for x in wanted})
    contained = set()
    for sentence in before:
        words = sentence.split()
        for n in lengths:
            if n>len(words):
                break
            for start in range(len(words)-n+1):
                window = " ".join(words[start:start+n])
                if window in wanted:
                    contained.add(window)
    check(wanted & before <= contained,"spans include full match")
    reports = {}
    for domain,values in table.items():
        root = out/domain
        root.mkdir(mode=0o700)
        seen = set()
        group = []
        for s,_ in values:
            key = normalized(s)
            keep = key not in seen and key not in before
            group.append(int(keep)+int(keep and key not in contained))
            seen.add(key)
        rec = dict(blob=SOURCES[domain],n=len(values),unique=len(seen),novel=sum(x>0 for x in group),strict=group.count(2))
        for k,a in zip(("free","judge","group"),(*zip(*values,strict=True),group),strict=True):
            (root/k).mkdir(mode=0o700)
            file = root/k/"items"
            put(file,b"".join(dump([i,v]) for i,v in enumerate(a)))
            rec[k] = digest(file)
        reports[domain] = rec
    return dict(code=digest(Path(__file__)),commit=REV,plan=PLAN,previous=sources,domains=reports)


if __name__=="__main__":
    print(json.dumps(split(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
