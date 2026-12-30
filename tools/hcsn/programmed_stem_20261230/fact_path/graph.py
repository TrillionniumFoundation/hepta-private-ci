"""Typed functional rows. Label-level collisions stay unresolved, with no inferred inverse edits."""
import re,unicodedata as ud
from collections import defaultdict, Counter
from native import D,pack,sha,np
def words(label):
    x=''.join(c for c in ud.normalize('NFKD',label.casefold()) if not ud.combining(c))
    return tuple(re.findall(r'[^\W_]+',x))

def lines(file):
    for s in (D/file).read_text().splitlines():
        if s:yield s.split('|')
ALIAS={words(y):words(x) for x,*ys in lines('names.txt') for y in ys}
def key(s):return ALIAS.get(words(s),words(s))
def rnum(r):
    assert re.fullmatch(r'P[1-9][0-9]{0,5}',r)
    return int(r[1:])
def manual():
    # Country and region names are historical QA cues, with intentionally incomplete rows.
    for unit,centres,regions,langs,money in lines('atlas.txt'):
        for r,arr in zip(('P36','P30','P37','P38'),(centres,regions,langs,money)):
            for x in arr.split(','):
                if not x:continue
                yield unit,r,x
                if r=='P36':
                    host='United Kingdom' if unit in ['England','Scotland','Wales','Northern Ireland'] else unit
                    yield x,'P17',host
                    if unit==host:yield x,'P1376',unit
    for r,items,target in lines('other.txt'):
        for x in items.split(','):yield x,r,target

class Dictionary:
    def __init__(self,edges):
        pool=defaultdict(set)
        for x,r,y in edges:
            for v in [x,y]:
                if key(v):pool[key(v)].add(v)
        # The same candidate lexicon across arms. No query creates a new row.
        self.keys=sorted(pool)
        self.ids={x:i for i,x in enumerate(self.keys,1)}
        self.labels={i:min(pool[x],key=lambda s:(len(s),s)) for x,i in self.ids.items()}
        index=defaultdict(list)
        for x,i in self.ids.items():index[x[0]].append((x,i))
        for x,y in ALIAS.items():
            if y in self.ids:index[x[0]].append((x,self.ids[y]))
        self.index={k:sorted(set(v)) for k,v in index.items()}
        self.digest=sha(pack([self.keys,sorted(self.labels.items())]))
    def encode(self,edges):
        out=defaultdict(set)
        skipped=0
        for x,r,y in edges:
            a,b=self.ids.get(key(x)),self.ids.get(key(y))
            if not a or not b:skipped+=1
            else:out[a,rnum(r)].add(b)
        return {ar:tuple(sorted(v)) for ar,v in sorted(out.items())},skipped
    def locate(self,q):
        out=[]
        for j,w in enumerate(q):
            for k,a in self.index.get(w,()):
                if q[j:j+len(k)]==k:out.append((j,j+len(k),a))
        # Longer names shadow nested shorter forms. Crossings are retained.
        return [t for t in out if not any(x<=t[0] and y>=t[1] and y-x>t[1]-t[0] for x,y,_ in out)]

def flattened(table):
    return np.asarray([(a,r,b) for (a,r),vs in sorted(table.items()) for b in vs],dtype='<u4').reshape(-1,3)
class Cell:
    """Sparse relation weights in COO form. A row with several outputs does not fire."""
    def __init__(self,rows,op):
        self.weights={}
        self.op=op
        self.journal=[]
        self.build(rows)
    def build(self,rows):
        self.weights={}
        self.addr=defaultdict(list)
        self.clashes=0
        for (a,r),ys in sorted(rows.items()):
            assert a and r and ys and all(ys) and tuple(sorted(set(ys)))==ys
            assert max(a,r,*ys)<2**32
            z=np.array([(a,r,b) for b in ys],dtype='<u4')
            z.flags.writeable=False
            self.weights[a,r]=z
            if len(ys)>1:self.clashes+=1
            else:self.addr[a].append(r)
    def extract(self):
        return {k:tuple(map(int,v[:,2])) for k,v in self.weights.items()}
    def snapshot(self):
        return b''.join(z.tobytes() for _,z in sorted(self.weights.items()))
    def move(self,a,r):
        row=self.weights.get((a,r))
        if row is None or len(row)!=1:return 0
        return self.op.edge(a,r,*map(int,row[0]))
    def fork(self):
        son=Cell({},self.op)
        son.weights=self.weights.copy()
        son.addr=defaultdict(list,{k:list(v) for k,v in self.addr.items()})
        son.clashes=self.clashes
        return son
    def patch(self,changes):
        # Construct privately, then publish only to this isolated child.
        current=self.extract()
        delta={k:v for k,v in changes.items() if current.get(k)!=v}
        undo={k:self.weights.get(k) for k in delta}
        newer=Cell(delta,self.op)
        merged=current.copy()
        merged.update(delta)
        fresh=Cell(merged,self.op)
        for k in merged:
            if k not in delta:fresh.weights[k]=self.weights[k]
            else:fresh.weights[k]=newer.weights[k]
        assert fresh.snapshot()==flattened(merged).tobytes()
        identity=object()
        self.journal.append((identity,undo))
        self.addr,self.weights,self.clashes=fresh.addr,fresh.weights,fresh.clashes
        return identity,len(delta)
    def undo(self,ticket):
        if not self.journal or ticket is not self.journal[-1][0]:raise ValueError('ticket')
        _,undo=self.journal.pop()
        for k,v in undo.items():
            if v is None:del self.weights[k]
            else:self.weights[k]=v
        other=Cell(self.extract(),self.op)
        assert self.snapshot()==other.snapshot()
        self.addr,self.clashes=other.addr,other.clashes
    def paths(self,anchor):
        def walk(a,hist,trail):
            if len(trail)==4:return
            for r in self.addr.get(a,()):
                b=self.move(a,r)
                assert b
                if b in hist:continue
                extended=trail+((a,r,b),)
                yield extended
                yield from walk(b,hist|{b},extended)
        return tuple(walk(anchor,{anchor},()))
def reference_index(table):
    index=defaultdict(list)
    for (a,r),vals in table.items():
        if len(vals)==1:index[a].append((r,vals[0]))
    return index
def reference(index,anchor):
    todo=[(anchor,(),[anchor])]
    while todo:
        a,path,used=todo.pop()
        for r,b in index[a]:
            if b not in used:
                t=path+((a,r,b),)
                yield t
                if len(t)<4:todo.append((b,t,used+[b]))
