"""Small-state refinement check against the real P468 SQLite transaction bodies."""
from collections import Counter,deque
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import runpy,sqlite3,json
P=Path(__file__).resolve().parent
driver=P.parent/'work468/switch468.py'
def need(b,k):
    if not b: raise ValueError(k)
def sha(b):return sha256(b).hexdigest()
need(sha(driver.read_bytes())=='d0a5f7f47295a292d6b4f3e13f29c535df5a89e6ac51ce53de509d42c27fe9f8','implementation')
d=runpy.run_path(str(driver))
req=[None,'first','upgrade','back']
v=['','A','B','A']
bodies={k:d['example'](k) for k in 'AB'}
wires={k:d['encode'](k,bodies[k])for k in 'AB'}
packets={i:d['packet'](wires[k],bodies[k],k=='B')for i,k in ((1,'A'),(2,'B'))}
ident={k:d['commitment'](wires[k]) for k in 'AB'}
def connect(src=None):
    con=sqlite3.connect(':memory:',isolation_level=None)
    con.execute('PRAGMA foreign_keys=ON')
    if src is None:con.executescript(d['SCHEMA'])
    else:src.backup(con)
    return con
def options(s):
    seq,keep,*rr=s
    if seq<3:
        yield ('next',seq+1,0),(seq+1,int(seq>=1),*rr)
    for old in range(1,seq+1):yield ('retry',old,0),s
    for i,e in enumerate(rr):
        if e==-1 or not seq:continue
        t=rr.copy()
        t[i]=-1 if e else seq
        yield ('release' if e else 'open',i,e or seq),(seq,keep,*t)
    # A retry of a committed request must not reinstate B after its collection.
    allowed=seq==3 and keep and 2 not in rr
    yield ('collect',int(allowed),0),(seq,0 if allowed else keep,*rr)
    if seq:yield ('read',seq,0),s
def proof(p,e):
    k=v[e]
    need(p['name']==k and p['outer']==ident[k].hex() and p['wire']==sha(wires[k]),'version identity')
    need(p['members']==[sha(x)for x in bodies[k]] and p['payload_B']==131076,'complete members')
def invoke(db,op):
    m,a,e=op
    if m in ('retry','next'):
        z=d['change'](db,a-1,req[a],packets.get(a))
        need(z['applied']==(m=='next'),'once')
        if m=='next':proof(z['proof'],a)
        else:need(z['original_seq']==a and z['original_outer']==ident[v[a]].hex(),'prior receipt')
    elif m=='open':
        z,env=d['hold'](db,'r'+str(a))
        need(z['epoch']==e and env==bodies[v[e]][:2],'first half')
    elif m=='release':
        z=d['finish'](db,'r'+str(a),bodies[v[e]][:2])
        need(z['epoch']==e,'held generation')
        proof(z['proof'],e)
    elif m=='collect':
        z=d['collect'](db)
        need((z['dropped_B'],z['dropped_chunks'])==(a*32768,a*2),'gc effect')
    else:
        db.execute('BEGIN')
        actual=d['selected'](db,d['view'](db)[1])
        proof(d['details'](actual,d['fetch'](db,actual)),a)
    db.commit()
def normalized(db,s):
    n,b,*rr=s
    need(not db.in_transaction and not list(db.execute('PRAGMA foreign_key_check')),'integrity')
    need(d['view'](db)==(n,ident.get(v[n]),ident['A'] if n==2 else None),'pointer')
    need(sorted(db.execute('select token,seq,version from lease'))==
         [('r'+str(i),t,ident[v[t]])for i,t in enumerate(rr) if t>0],'stable references')
    need(list(db.execute('select request,kind,seq,version from log order by seq'))==
         [(req[i],'publish' if i<3 else 'rollback',i,ident[v[i]])for i in range(1,n+1)],'unique receipts')
    names=('A' if n else '')+('B' if b else '')
    need(dict(db.execute('select id,wire from catalog'))=={ident[k]:wires[k]for k in names},'catalog')
    # Compare whole table contents independently of row insertion order.
    expected={}
    refs=[]
    for k in names:
        for i,body in enumerate(bodies[k]):
            for j in range(3):
                piece=body[16384*j:16384*(j+1)]
                h=sha256(piece).digest()
                expected[h]=piece
                refs.append((ident[k],3*i+j,h))
    need(dict(db.execute('select digest,body from chunk'))==expected,'content')
    need(sorted(db.execute('select version,ordinal,digest from part'))==sorted(refs),'edges')
def go():
    init=(0,0,0,0)
    terminal=(3,0,-1,-1)
    seen={init:connect()}
    normalized(seen[init],init)
    todo=deque([init])
    count=Counter()
    finished=Counter()
    graph={}
    unchanged=0
    edges=[]
    while todo:
        st=todo.popleft()
        source=seen[st]
        out=graph[st]=[]
        for op,target in options(st):
            node=connect(source)
            invoke(node,op)
            normalized(node,target)
            k,a,e=op
            count[k]+=1
            if k=='release':finished[str(e)+'->'+str(st[0])]+=1
            if k=='retry' and a==2 and st[0]==3 and not st[1]:count['retry_after_collection']+=1
            edges.append((st,op,target))
            if target==st:unchanged+=1
            else:out.append(target)
            if target in seen:node.close()
            else:
                seen[target]=node
                todo.append(target)
        source.close()
    @lru_cache(None)
    def paths(s):
        if s==terminal:return 1
        need(graph[s],'no incomplete leaves')
        return sum(paths(t) for t in graph[s])
    need(not graph[terminal] and paths(init)>0 and all(paths(t)>0 for t in seen),'finite progress')
    need(sum(c for k,c in count.items()if k!='retry_after_collection')==len(edges),'edges')
    return dict(schema='P482-v1',states=len(seen),transitions=len(edges),self_loops=unchanged,
        actions=count,release_across_generations=finished,nonstuttering_complete_paths=paths(init),
        edge_order=sha(json.dumps(edges,separators=(',',':')).encode()),
        readers=2,requested_versions=['A','B','A'],independent_publishers=False,
        counter_scope='serialized operations with two single-use reader labels')
if __name__=='__main__':print(json.dumps(go(),sort_keys=True,indent=2))
