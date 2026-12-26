"""Discover separators and ordering on old examples. Distil a cache from disjoint contextual queries."""
from transfer import fit,enumerate_all
from common import *
from collections import Counter
from itertools import product
import struct

def words(x):
    return [tuple(map(int,row[row>3])) for row in x]
def encode(cmds):
    out=np.zeros((len(cmds),59),np.int64)
    for j,u in enumerate(cmds):
        require(0<len(u)<=9,u)
        out[j,:len(u)+50]=(1,)+u+(2,)+(3,)*48
    return out
def decode(v):
    return tuple(map(int,v[:np.argmax(v==6)] if np.any(v==6) else v))
def renamed(c):
    if 7 not in c:return c
    alt=next(i for i in range(4,7) if i not in c)
    return tuple(alt if t==7 else t for t in c)
def completion(atoms):
    # Infer optional trailing tokens and independent slots per stripped length.
    # This hypothesis can overgenerate on grammars with dependent slots.
    vocab={k for c in atoms for k in c}
    suffixes={k for k in vocab if not any(k in c[:-1] for c in atoms)
              and any(c[-1]==k and c[:-1] in atoms for c in atoms)}
    core={c[:-1] if c[-1] in suffixes else c for c in atoms}
    bare={c[0] for c in core if len(c)==1}
    complete=set()
    for length in {len(c) for c in core}:
        slots=[{c[i] for c in core if len(c)==length} for i in range(length)]
        slots[0].update(bare)
        for c in product(*slots):
            complete.add(c)
            complete.update(c+(k,) for k in suffixes)
    return complete,sorted(suffixes),sorted(bare)

def pack(links,memo):
    out=bytearray(struct.pack('<BH',len(links),len(memo)))
    for k,v in sorted(links.items()):out.extend((k,v))
    for c,t in sorted(memo.items()):
        out.extend((len(c),len(t)))
        out.extend(c)
        out.extend(t)
    return bytes(out)
def load(blob,expected):
    require(sha256(blob).hexdigest()==expected,'circuit digest')
    n,m=struct.unpack('<BH',blob[:3])
    i=3
    links={}
    memo={}
    for _ in range(n):
        links[blob[i]]=blob[i+1]
        i+=2
    for _ in range(m):
        a,b=blob[i:i+2]
        i+=2
        memo[tuple(blob[i:i+a])]=tuple(blob[i+a:i+a+b])
        i+=a+b
    require(i==len(blob) and len(links)==n and len(memo)==m,'circuit layout')
    return memo,links

class Probe:
    def __init__(self,ref,model,ban):
        self.ref,self.model,self.ban=ref,model,ban
        self.rows=[]
    def query(self,cmds,alias=False):
        cmds=list(cmds)
        self.rows+=cmds
        require(not (set(cmds)&self.ban),'held-out query')
        out={}
        batch={}
        for c in cmds:
            # Swap the new name with a primitive not present in this command.
            alt=next(i for i in range(4,7) if i not in c) if alias and 7 in c else None
            if alias:require(renamed(c) not in self.ban,'alias input overlap')
            batch.setdefault(alt,[]).append(c)
        for alt,t in batch.items():
            p=self.model.copy()
            if alt is not None:
                for k in ['tok_emb.weight','head.weight','head.bias']:
                    p[k]=p[k].copy()
                    swap=[7,alt] if k.startswith('tok') else [3,alt-4]
                    p[k][swap]=p[k][swap[::-1]]
            x=encode(t)
            preds=self.ref.forward(p,x).argmax(-1)
            out.update({u:decode(a[i==3]) for u,a,i in zip(t,preds,x)})
        return out

def pieces(c,seps):
    j=[i for i,k in enumerate(c) if k in seps]
    if len(j)!=1:return (c,)
    i=j[0]
    return c[:i],c[i+1:]
def discover(old,teacher):
    vocab=set(sum(old,()))
    sep={k for k in vocab if all(c.count(k)<=1 and c[0]!=k and c[-1]!=k for c in old)}
    require(sep,'no separators')
    atoms=sorted({a for c in old for a in pieces(c,sep)}-teacher.ban)
    probes=teacher.query(old+atoms)
    links={}
    votes={}
    for symbol in sorted(sep):
        trials=[]
        for c in old:
            if symbol not in c:continue
            a,b=pieces(c,sep)
            if a in probes and b in probes:
                trials.append([probes[c]==probes[i]+probes[j] for i,j in [(a,b),(b,a)]])
        counts=np.sum(trials,axis=0).tolist()
        require(len(trials)>0 and counts[0]!=counts[1],symbol)
        links[symbol]=int(np.argmax(counts))
        votes[symbol]={'both_available':len(trials),'forward_reverse':counts}
    return links,votes,{c:probes[c] for c in atoms}

def dictionary(links,anchors,atom_set,teacher,alias=False):
    # Prefer longer prompts to avoid the documented very short command failure.
    key=next(k for k,v in links.items() if v==0)
    prompts=sorted(anchors,key=lambda c:(-len(c),c))
    tasks={}
    for u in sorted(atom_set):
        options=[]
        for a in prompts:
            c=a+(key,)+u
            if c not in teacher.ban and renamed(c) not in teacher.ban:options.append((a,c))
            if len(options)==3:break
        require(len(options)==3,'insufficient prompts')
        tasks[u]=options
    answers=teacher.query([c for q in tasks.values() for _,c in q],alias)
    memo={}
    info=Counter()
    for u,options in tasks.items():
        votes=[]
        for a,c in options:
            pre=anchors[a]
            r=answers[c]
            if r[:len(pre)]==pre and len(r)>len(pre):votes.append(r[len(pre):])
        best=Counter(votes).most_common(1)
        n=best[0][1] if best else 0
        info[n]+=1
        if n>=2:memo[u]=best[0][0]
    return memo,dict(info)

def apply(keys,memo,links):
    out=np.full((len(keys),48),-1,dtype=np.int8)
    for j,c in enumerate(keys):
        a=pieces(c,links)
        if not all(q in memo for q in a):continue
        if len(a)==2 and links[c[len(a[0])]]:a=a[::-1]
        z=sum((memo[q] for q in a),())
        if len(z)>48:continue
        out[j,:]=6
        out[j,:len(z)]=z
    return out
def score(pred,gold,parts):
    good=np.all(pred==gold,axis=1)
    served=np.all(pred>=0,axis=1)
    return {tag:{'n':len(ix),'em':int(good[ix].sum()),'covered':int(served[ix].sum())} for tag,ix in parts.items()}
def run():
    ref=reference()
    base=npz(W/'model.npz')
    old=npz(W/'evidence.npz')['x_old']
    vocab={t['name']:t['id'] for t in read(W/'model_spec.json')['input']['tokens']}
    def commands(path):
        return [tuple(vocab[t] for t in c.split()) for c in (E/path).read_text().splitlines()]
    ban=set(commands('excluded_commands.txt'))
    require(len(ban)==7137,'split')
    initial=words(old)+words(npz(W/'evidence.npz')['x_prim'])
    start=time.perf_counter()
    cpu=time.process_time()
    probe=Probe(ref,base,ban)
    links,votes,anchors=discover(words(old),probe)
    initial_set={a for c in initial for a in pieces(c,links)}
    atoms,suffixes,bare=completion(initial_set)
    core={'seed_atoms':len(initial_set),'expanded_atoms':len(atoms),'suffixes':suffixes,'bare':bare,'links':links,'votes':votes,'queried':len(probe.rows),'anchors':len(anchors),
          'cpu':time.process_time()-cpu,'elapsed':time.perf_counter()-start}
    caches={}
    report={'discovery':core,'cache':{}}
    for name in ['parent','centroid','alias']:
        start=time.perf_counter()
        cpu=time.process_time()
        m=base if name!='centroid' else fit(base,old,ref)[0]
        reader=Probe(ref,m,ban)
        memo,votes=dictionary(links,anchors,atoms,reader,name=='alias')
        info={'cpu':time.process_time()-cpu,'elapsed':time.perf_counter()-start,'agreement':votes,
              'queries':len(reader.rows)+(len(old) if name=='centroid' else 0),
              'covered_atoms':len(memo),
              'actions':sum(map(len,memo.values())),'digest':canonical({str(k):np.array(v,dtype='i1') for k,v in memo.items()})}
        blob=pack(links,memo)
        h=sha256(blob).hexdigest()
        restored,edges=load(blob,h)
        require(restored==memo and edges==links,'reload')
        info.update(packed_bytes=len(blob),packed_hash=h)
        report['cache'][name]=info
        caches[name]=restored
        print(name,info,flush=True)
    # Growth ablation and evaluation only. No extra pool used to discover atoms.
    train={str(n):words(npz(E/f'train_n{n}.npz')['x']) for n in (0,16,64,256)}
    sets={k:{a for c in u for a in pieces(c,links)} for k,u in train.items()}
    sets['completion']=atoms
    require(sets['0']==initial_set and all(c.issubset(atoms) for c in sets.values()),'nested')
    x,y,_=enumerate_all()
    gold=y[y>=0].reshape(-1,48)
    keys=words(x)
    index={c:i for i,c in enumerate(keys)}
    test,_=split()
    d=npz(E/'checks.npz')
    parts={'all':np.arange(len(keys))}
    for k in PART:
        for split_name,rows in [('test',test[k]['x']),('check',d[k+'_x'])]:
            parts[split_name+'_'+k]=np.array([index[c] for c in words(rows)])
    require(ban=={keys[i] for n,ix in parts.items() if n!='all' for i in ix},'ban')
    for name,memo in caches.items():
        start=time.perf_counter()
        cpu=time.process_time()
        p=apply(keys,memo,links)
        info=report['cache'][name]
        info['route_cpu']=time.process_time()-cpu
        info['route_elapsed']=time.perf_counter()-start
        info['output']=canonical({'out48':p})
        info['scores']=score(p,gold,parts)
        print(name,info['scores'])
    report['order_ablation']=score(apply(keys,caches['centroid'],{k:0 for k in links}),gold,parts)
    report['atom_growth']={k:{'atoms':len(a),'scores':score(apply(keys,{i:v for i,v in caches['centroid'].items() if i in a},links),gold,parts)} for k,a in sets.items()}
    (DIR/'circuit.json').write_text(json.dumps(report,indent=1)+'\n')
if __name__=='__main__':run()
