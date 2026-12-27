"""Recheck the audited V9 baseline, all changed bytes and all paths at the pinned main."""
import collections,hashlib,json,subprocess,sys
from pathlib import Path
from importlib.util import module_from_spec,spec_from_file_location

HERE=Path(__file__).resolve().parent
spec=spec_from_file_location("baseline",HERE.parent/"v9/audit.py")
old=module_from_spec(spec)
spec.loader.exec_module(old)
COMMIT="7f467abbd6d64bf4c939010d2f0863499f3fd09c"
TREE="c1a92fcea5de36ea6e9cfb6a424f285c4981d42f"

def check(files,before,blob):
    # Unchanged files inherit the earlier audit via equality of Git object IDs and modes.
    root=lambda entries:old.rebuild({p:(mode,sha) for p,(sha,_,mode) in entries.items()})
    assert root(files)==TREE and root(before)==old.ROOT
    ref=json.loads((HERE.parent/"v9/audit.json").read_text())
    assert ref["tree"]==old.ROOT and ref["manifest"]==old.SEAL
    assert ref["files"]==len(before) and ref["bytes"]==sum(x[1] for x in before.values())
    assert ref["distinct"]==len(set(x[0] for x in before.values()))
    counts=collections.Counter(ref["matches"])
    groups=collections.defaultdict(collections.Counter)
    for p,(_,size,_) in files.items():
        groups[p.split("/")[0] if "/" in p else "(root)"].update(files=1,bytes=size,rust=int(p.endswith(".rs")))
    changed=[]
    for p in sorted(files.keys()|before.keys()):
        if before.get(p)==files.get(p):
            continue
        assert p.endswith(".rs")
        row=[p]
        for sign,src in ((-1,before),(1,files)):
            if p not in src:
                row.append(None)
                continue
            sha,size,mode=src[p]
            data=blob(sign,p,sha)
            assert mode=="100644" and old.oid(b"blob",data).hex()==sha and len(data)==size
            for k,r in old.TERMS.items():
                if r.search(data):
                    counts[k]+=sign
            row.append(hashlib.sha256(data).hexdigest())
        changed.append(row)
    return dict(commit=COMMIT,tree=TREE,baseline=old.MAIN,baseline_tree=old.ROOT,
                baseline_content_digest=old.SEAL,changed=changed,groups=groups,keywords=counts,
                files=len(files),bytes=sum(x[1] for x in files.values()),rust=sum(p.endswith(".rs") for p in files),
                distinct=len(set(x[0] for x in files.values())),packages=ref["packages"],
                hepta_crates=ref["hepta_crates"],ndu=ref["depends_on_ndu"],neuron=ref["depends_on_neuron"])

def full(repo):
    # Use the original full content pass and require the recorded SHA256 manifest.
    old.MAIN,old.ROOT,old.SEAL=COMMIT,TREE,"7746ab48235524024700d92986fb84906f437051e2bbc6b379f22bba55b6e317"
    actual=old.main(repo)
    assert actual==json.loads((HERE/"main.json").read_bytes())
    return actual

def git(repo):
    def cmd(*args):
        return subprocess.check_output(["git","-C",repo,*args])
    def inventory(revision):
        out={}
        for line in cmd("ls-tree","-rzl",revision).split(b"\0")[:-1]:
            meta,p=line.split(b"\t",1)
            mode,kind,sha,n=meta.decode().split()
            assert kind=="blob"
            out[p.decode()]=(sha,int(n),mode)
        return out
    return check(inventory(COMMIT),inventory(old.MAIN),lambda sign,p,sha:cmd("cat-file","blob",sha))

if __name__=="__main__":
    print(json.dumps((full if "--full" in sys.argv else git)(sys.argv[1]),ensure_ascii=False,sort_keys=True,indent=2))
