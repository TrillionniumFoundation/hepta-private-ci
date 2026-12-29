"""Check both top-level Rust tree ids and reconstruct the two changing subtrees."""
import hashlib, json
from pathlib import Path
from collections import defaultdict
P=Path(__file__).resolve().parent


def require(x):
    if not x:raise ValueError('source identity')


def git_tree(items):
    tree=defaultdict(dict)
    for mode,path,h in items:
        d,_,name=path.rpartition('/')
        require(name not in tree[d])
        tree[d][name]=(b'40000' if mode=='040000' else mode.encode(),bytes.fromhex(h))
        while d:
            d,_,name=d.rpartition('/')
            tree[d][name]=(b'40000',None)
    def visit(d):
        children=tree[d]
        data=[]
        for name in sorted(children,key=lambda s:(s+('/' if children[s][0]==b'40000' else '')).encode()):
            mode,h=children[name]
            if h is None:h=visit((d+'/' if d else '')+name)
            data.append(mode+b' '+name.encode()+b'\0'+h)
        b=b''.join(data)
        return hashlib.sha1(b'tree %d\0'%len(b)+b).digest()
    return visit('').hex()


def audit():
    meta=json.loads((P/'ROOTS.json').read_bytes())
    tables={}
    for key in ('trees','bellman'):
        pair=meta[key]
        for sha,items in pair:require(git_tree(items)==sha)
        tables[key]=[{p:(m,h) for m,p,h in v[1]} for v in pair]
    for t,b in zip(tables['trees'],meta['bellman'],strict=True):require(t['hepta-bellman-operator'][1]==b[0])
    def change(a,b):
        return sorted(p for p in set(a)|set(b) if a.get(p)!=b.get(p))
    require(change(*tables['trees'])==['hepta-bellman-operator'])
    paths=change(*tables['bellman'])
    require(paths==['examples/moment_ndu_probe.rs','src/lib.rs','src/moment_ndu.rs','src/moment_ndu_tests.rs'])
    evidence=json.loads((P/'CALLS.json').read_bytes())
    require(evidence['subtree']==meta['trees'][1][0] and evidence['commit']==meta['pins'][1])
    require((evidence['paths'],evidence['rust'])==(10453,6663))
    loc=evidence['locations']
    require([p for p,a in loc['with_intelligence_invocation_provider']]==['codex-rs/hepta-agentd/src/config.rs'])
    require(len(loc['AgentdIntelligenceInvocationProviderV1'])==4)
    return dict(changed=paths,counts={k:len(v) for k,v in loc.items()})


if __name__=='__main__':print(json.dumps(audit(),indent=2))
