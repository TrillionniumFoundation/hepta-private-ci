"""Compare the declared role vocabulary, Rust kernels and joint-role manifests across snapshots."""
from collections import Counter
from functools import lru_cache
from hashlib import sha1,sha256
import re
from tip_sources import EXCLUDE
import json
from pathlib import Path
import subprocess
import sys
from tip_read import SCOPE
from dec27_repeat import require,names


def scan(repo,HERE):
    refpath=HERE/"masked.refs"
    require(refpath.read_bytes()==names())
    index=HERE/"joined"
    baseline=json.loads((HERE/"tip_supplement.json").read_bytes())
    inv=json.loads((HERE/"tip_sources.json").read_bytes())
    if (sha256(index.read_bytes()).hexdigest()!=baseline["cache"] or
            sha256(refpath.read_bytes()).hexdigest()!=inv["snapshot"] or baseline["index"]!=inv["index"]):
        raise ValueError("content map")
    table={h:(int(a),int(b)) for h,a,b in [row.split() for row in index.read_bytes().splitlines()]}
    refs={k:h for h,k in (s.split() for s in refpath.read_bytes().splitlines())}
    heads=set(refs.values())
    tree={}
    roots={}
    cmd=["git","-C",repo,"--no-lazy-fetch","cat-file","--batch","--batch-all-objects","--unordered"]
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    for line in proc.stdout:
        h,t,n=line.split()
        data=proc.stdout.read(int(n))
        if proc.stdout.read(1)!=b"\n":
            raise ValueError("extent")
        if t==b"blob":
            continue
        if sha1(t+b" "+n+b"\0"+data).hexdigest().encode()!=h:
            raise ValueError("git object id")
        if t==b"tree":
            tree[h]=data
        elif h in heads and t==b"commit":
            roots[h]=data.splitlines()[0].split()[1]
    if proc.wait() or set(roots)!=heads:
        raise ValueError("heads")

    @lru_cache(None)
    def members(h,skip):
        data=tree[h]
        rs=set()
        joint=set()
        i=0
        while i<len(data):
            j=data.index(b"\0",i)
            mode,name=data[i:j].split(b" ",1)
            child=data[j+1:j+21].hex().encode()
            i=j+21
            blocked=skip or bool(EXCLUDE.search(name))
            if mode==b"40000":
                a,b=members(child,blocked)
                rs.update(a)
                joint.update(b)
            elif not blocked and mode in (b"100644",b"100755"):
                if name.lower().endswith(b".rs") and table.get(child,(0,0))[0]&3:
                    rs.add(child.decode())
                if name==b"joint_module_roles.json":
                    joint.add(child.decode())
        return frozenset(rs),frozenset(joint)
    @lru_cache(None)
    def node(h):
        data=tree[h]
        items={}
        i=0
        while i<len(data):
            j=data.index(b"\0",i)
            mode,name=data[i:j].split(b" ",1)
            items[name]=(mode,data[j+1:j+21].hex().encode())
            i=j+21
        return items
    @lru_cache(None)
    def locate(h,path):
        parts=path.encode().split(b"/")
        for ix,item in enumerate(parts):
            require(item not in (b"",b".",b".."))
            kind,h=node(h).get(item,(None,None))
            if ix+1<len(parts):
                if kind!=b"40000":
                    return None
            elif kind not in (b"100644",b"100755"):
                return None
        return h.decode()
    return [(roots[h],members(roots[h],False)) for h in refs.values()],locate


def run(repo,where):
    branches,locate=scan(repo,where)
    @lru_cache(None)
    def read(h):
        body=subprocess.check_output(["git","-C",repo,"--no-lazy-fetch","cat-file","blob",h])
        require(sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest()==h)
        return body
    rs=set().union(*(x[0] for t,x in branches))
    manifests=set().union(*(x[1] for t,x in branches))
    declarations={}
    for h in sorted(rs):
        body=read(h)
        role=body.find(b"enum CellRoleV1")
        kernel=body.find(b"trait CellKernelV1")
        require((role<0)!=(kernel<0))
        start=max(role,kernel)
        block=body[start:body.index(b"\n}",start)+2]
        if role>=0:
            names=re.findall(rb"(?m)^    (\w+),$",block)
        else:
            names=re.findall(rb"fn (\w+)\(",block)
        declarations[h]=dict(kind="role" if role>=0 else "kernel",
                             body=sha256(block).hexdigest(),items=[x.decode() for x in names])
    tables={}
    identifiers={}
    roles=Counter()
    versions=Counter()
    sources={}
    history=Counter()
    summary=Counter()
    for h in sorted(manifests):
        raw=json.loads(read(h))
        require(raw["schema"]=="codex.hia.joint-module-roles.v1")
        history[str(raw.get("historical_qualification_transferred"))]+=1
        group=raw["modules"]+raw.get("platform_components",[])
        tables[h]=group
        for item in group:
            k=item["module"]
            role=item["role"]
            path=item["hia_source"]
            oid=item["source_git_blob"]
            require(re.fullmatch(r"hia/[a-zA-Z0-9_./-]+\.hepta",path) and ".." not in path)
            data=read(oid)
            require(b"hepta.hia.program." in data)
            sources[oid]=len(data)
            if "source_sha256" in item:
                require(sha256(data).hexdigest()==item["source_sha256"])
                summary["sha256_checked"]+=1
            versions[item["entry_profile"]]+=1
            roles[role]+=1
            record=identifiers.setdefault(k,dict(roles=Counter(),sources=set()))
            record["roles"][role]+=1
            record["sources"].add(oid)
            sites=item["production_link_sites"]
            require(all(p.endswith("build.rs") for p in sites))
            summary["link_sites"]+=len(sites)
            summary["superseded"]+=int(item["production_protocol_superseded"])
            summary["runtime_true"]+=int(item.get("runtime_qualified_on_joint_tree") is True)
            summary["runtime_false"]+=int(item.get("runtime_qualified_on_joint_tree") is False)
    for record in identifiers.values():
        record["sources"]=len(record["sources"])
    def aggregate(pairs):
        c=Counter()
        mismatch=Counter()
        for root,(rust,docs) in pairs:
            role=any(declarations[h]["kind"]=="role" for h in rust)
            kernel=any(declarations[h]["kind"]=="kernel" for h in rust)
            c.update(total=1,role=int(role),kernel=int(kernel),joint=int(bool(docs)),
                     role_kernel=int(role and kernel),joint_kernel=int(bool(docs) and kernel),
                     joint_role=int(bool(docs) and role),manifests=len(docs))
            for h in docs:
                complete=True
                for item in tables[h]:
                    k=item["module"]
                    oid=locate(root,item["hia_source"])
                    c["rows"]+=1
                    status="same" if oid==item["source_git_blob"] else "changed" if oid else "missing"
                    c[status]+=1
                    if status!="same":
                        mismatch[k]+=1
                        complete=False
                    for p in item["production_link_sites"]:
                        c["links"]+=1
                        if not locate(root,p):
                            complete=False
                            c["links_missing"]+=1
                c["all_pinned_present"]+=int(complete)
        return dict(counts=c,other_version_or_absent=mismatch)
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),
                declarations=declarations,manifests=len(tables),
                listing=sha256("\n".join(sorted(manifests)).encode()).hexdigest(),
                details=summary,history=history,roles=roles,profiles=versions,
                unique_hia=len(sources),hia_bytes=sum(sources.values()),modules=identifiers,
                branches=aggregate(branches),roots=aggregate(dict(branches).items()))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
