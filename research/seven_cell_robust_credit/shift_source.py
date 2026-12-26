"""E input channels. Provenance and overlap use text only. Outcomes are separated before inference."""
from collections import defaultdict
from hashlib import sha1
import json
from pathlib import Path
import subprocess
import sys

from mixed_source import REV, normalized
from sense_prepare import HERE, check, digest, dump, put
from shift_gate import PLAN
from trace_source import rows

MEMBERS = {
    "ATIS":("dev","e2904c87e7ef0199b912b95d1ee22c4aa01c8c09"),
    "SNIPS":("dev","7cfcaa2295d6ba488f997f3956b90dfaa9cfc2fe"),
    "MixATIS":("test","b5665a78061651270c88472c295b6e304bb8e376"),
    "MixSNIPS":("test","25b1b9ea82c8c977671e4015a30493a8c12ec2d0"),
}


def inputs(repo,k):
    part,oid = MEMBERS[k]
    git = ["git","-C",repo,"--no-lazy-fetch"]
    path = REV+":data/"+k+"/"+part+".txt"
    check(subprocess.check_output(git+["rev-parse",path]).decode().strip()==oid,"E member")
    body = subprocess.check_output(git+["cat-file","blob",oid])
    check(sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest()==oid,"E body")
    buf = []
    for line in body.decode().splitlines():
        fields = line.split()
        if len(fields)==2:
            buf.append(fields[0])
        elif len(fields)==1:
            answer = sorted(set(fields[0].split("#")))
            check(buf and all(answer),"sentence")
            yield " ".join(buf),answer
            buf = []
        else:
            check(not buf and not fields,"token boundary")
    check(not buf,"partial sentence")


def previous(first,next_):
    lock = HERE/"follow_source.json"
    check(digest(lock)=="6536cf48a739b3f6eada74fa6aa89fcbb345bf04c6586cc44e0b58757b864bdd","prior")
    spec = json.loads(lock.read_bytes())
    result = set()
    for domain,v in spec["domains"].items():
        for part in ("train","dev","test","D"):
            if part=="D":
                file,expected = next_/domain/"free"/"items",v["free"]
            else:
                file = first/domain/part/"free"/"items"
                expected = spec["previous"]["mixed_"+domain+"_"+part+".json"]
            check(digest(file)==expected,"old rows")
            result.update(normalized(s) for _,s in rows(file))
    return result


def spans(table, old):
    want = {normalized(s) for data in table.values() for s,_ in data}
    lengths = defaultdict(set)
    for text in want:
        words = text.split()
        lengths[words[0]].add(len(words))
    matched = set()
    for key in old:
        tok = key.split()
        for i,word in enumerate(tok):
            for j in lengths.get(word,()):
                if i+j<=len(tok):
                    candidate = " ".join(tok[i:i+j])
                    if candidate in want:
                        matched.add(candidate)
    check(want & old <= matched,"complete span")
    return matched


def split(repo,first,next_,out):
    check(digest(HERE/"SHIFT_PLAN.md")==PLAN,"E plan")
    table = {k:list(inputs(repo,k)) for k in MEMBERS}
    old = previous(first,next_)
    subset = spans(table,old)
    out.mkdir(mode=0o700)
    records = {}
    for k,data in table.items():
        dest = out/k
        dest.mkdir(mode=0o700)
        groups = []
        seen = set()
        for text,_ in data:
            s = normalized(text)
            new = s not in old and s not in seen
            groups.append(int(new)+int(new and s not in subset))
            seen.add(s)
        summary = dict(member=MEMBERS[k],n=len(data),unique=len(seen),unseen=sum(x>0 for x in groups),strict=groups.count(2))
        columns = (*zip(*data,strict=True),groups)
        for name,values in zip(("free","judge","group"),columns,strict=True):
            channel = dest/name
            channel.mkdir(mode=0o700)
            put(channel/"items",b"".join(dump([i,v]) for i,v in enumerate(values)))
            summary[name] = digest(channel/"items")
        records[k] = summary
    return dict(domains=records,commit=REV,plan=PLAN,previous=len(old),code=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(split(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
