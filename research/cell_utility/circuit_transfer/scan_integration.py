"""Archive short proof inputs for a large integration that exceeds GitHub comparison limits."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def check(ok):
    if not ok:
        raise ValueError("integration receipt differs")


def capture(repo,left,right):
    def git(*args):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),*args])
    for rev in left,right:
        check(len(rev)==40 and rev==bytes.fromhex(rev).hex())
    pair = [git("rev-parse",rev+"^{tree}").decode().strip() for rev in (left,right)]
    raw = git("diff-tree","--abbrev=40","--no-renames","-r","--raw","-z",left,right)
    rows = raw.split(b"\0")
    check(not rows.pop())
    changed = {}
    counts = Counter()
    for meta,name in zip(rows[::2],rows[1::2],strict=True):
        oldmode,newmode,old,new,status = meta.split()
        check(name and name not in changed and len(new)==len(old)==40)
        counts[status.decode()] += 1
        changed[name] = None if status==b"D" else new
    docs = {n:h for n,h in changed.items() if n.endswith(b".md") and h}
    order = sorted(set(docs.values()))
    batch = subprocess.run(["git","--no-lazy-fetch","-C",str(repo),"cat-file","--batch"],
                           input=b"".join(h+b"\n" for h in order),stdout=subprocess.PIPE,check=True)
    buf = batch.stdout
    start = 0
    sizes = {}
    for h in order:
        end = buf.index(b"\n",start)
        got,typ,n = buf[start:end].split()
        check((got,typ)==(h,b"blob") and n.isdigit())
        start = end+1
        stop = start+int(n)
        check(buf[stop:stop+1]==b"\n")
        digest = hashlib.sha1(b"blob "+n+b"\0"+buf[start:stop]).hexdigest().encode()
        check(digest==h)
        sizes[h] = int(n)
        start = stop+1
    check(start==len(buf))
    paths = hashlib.sha256(b"".join(h+b"\t"+n+b"\0" for n,h in sorted(docs.items()))).hexdigest()
    prefixes = Counter(n.split(b"/",1)[0].decode() for n in docs)
    return dict(revs=[left,right],tree_pair=pair,delta_sha256=hashlib.sha256(raw).hexdigest(),
                paths=len(changed),status=dict(counts),retained_md=len(docs),md_sha256=paths,
                md_top=dict(prefixes),distinct_md_blobs=len(sizes),md_bytes=sum(sizes[h] for h in docs.values()))


def verify(c,receipt):
    check([c["from"],c["to"]]==receipt["revs"] and c["tree_pair"]==receipt["tree_pair"])
    check(c["paths"]==receipt["paths"]==sum(receipt["status"].values()))
    check(receipt["retained_md"]==sum(receipt["md_top"].values())>=receipt["distinct_md_blobs"]>0)
    check(0<len(c["docs"])<=receipt["retained_md"] and c["commits"]==0)
    check(c["comparison_limit"]==10000 and c["commits_excluded"] is True)
    value = json.dumps(receipt,sort_keys=True,separators=(",",":")).encode()
    check(hashlib.sha256(value).hexdigest()==c["inventory"])


if __name__=="__main__":
    print(json.dumps(capture(*sys.argv[1:]),sort_keys=True,separators=(",",":")))
