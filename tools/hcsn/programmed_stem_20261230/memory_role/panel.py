"""A replay stream from immutable public branch manifests. No answers in the input."""
from pathlib import Path
import sys,json,hashlib
from collections import defaultdict,Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'history_audit'))
import verify_index as ix
def check(v):
    if not v:raise ValueError('memory invariant')
def sha(b):return hashlib.sha256(b).hexdigest()
def pack(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def order(x):return sha(b'role.read.v1\x00'+pack(x))
def panel():
    meta=json.loads((ix.HERE/'COVERAGE.json').read_bytes())
    heads,roots,*_=ix.load(meta)
    inventory=defaultdict(lambda:defaultdict(set))
    count=0
    for name in heads:
        commit,docs,pending=ix.expand(name,heads,roots,meta['scope']['rootExtra'])
        check(not pending)
        count+=len(docs)
        for path,blob in docs.items():inventory[path][blob].add(commit)
    check(count==137120 and len(inventory)==4667)
    many=[p for p,m in inventory.items() if len(m)>1]
    one=sorted((p for p,m in inventory.items() if len(m)==1),key=order)[:128]
    check(len(many)==64)
    arr=[]
    for idx,p in enumerate(sorted(many,key=order)+one):
        m=inventory[p]
        pairs=sorted(((s,min(t)) for s,t in m.items()),key=order)
        n=len(pairs)
        check(1<=n<=6)
        def add(kind,ages,delivery):
            raw=[[pairs[k][0],pairs[k][1],ages[k]] for k in delivery]
            arr.append([order(p),kind,raw])
        seq=list(range(n))
        if n==1:
            add(6,[4+(idx%2)],[0])
            continue
        add(0,[k%5 for k in seq],seq)
        add(1,[5+k for k in seq],seq[::-1])
        add(2,[4]+[5]*(n-1),seq)
        add(3,[8]*(n-1)+[0],seq+[0])
        add(4,[4,0]+[9]*(n-2),seq+[1])
        add(5,[1]+[6]*(n-1),seq[::-1])
    arr.sort(key=order)
    check(len(arr)==len(set(map(order,arr)))==512)
    return arr
def wire(a):
    # Hide the generation method and cohort tag.
    return pack([[k,raw] for k,_,raw in a])
if __name__=='__main__':
    v=panel()
    print(len(v),len(wire(v)),sha(wire(v)))
