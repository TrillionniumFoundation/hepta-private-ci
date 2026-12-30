"""Streaming, answer-free text timing diagnostics and a separate partition audit."""
from flow import *
from collections import defaultdict,Counter
from fractions import Fraction
from itertools import zip_longest
SENSORS=D.parent/'field_retention'
sys.path.insert(0,str(SENSORS))
from signals import old_hints,events,support
from lexical_bound import cues,words
import stream as old
VOCAB=cues()
Q=1<<20
PROFILES=('uniform','elapsed','relative','tokens')
def verify_file(path,expected,suffix=False):
    g=hashlib.sha256()
    with path.open('rb') as f:
        prev=b''
        for block in iter(lambda:f.read(65536),b''):
            if suffix:
                g.update(prev+block[:-1])
                prev=block[-1:]
            else:g.update(block)
        if suffix:assert prev==b'\n'
    assert g.hexdigest()==expected
def readarray(path):
    # Retain at most the current JSON element and one read buffer of the source.
    decoder=json.JSONDecoder()
    with path.open('r',encoding='utf8') as f:
        assert f.read(1)=='['
        plain=''
        done=False
        while not done:
            plain+=f.read(65536)
            j=0
            while j<len(plain):
                if plain[j] in ', \r\n\t':
                    j+=1
                    continue
                if plain[j]==']':
                    done=True
                    break
                try:item,j=decoder.raw_decode(plain,j)
                except json.JSONDecodeError:break
                yield item
            if done:break
            plain=plain[j:]
            if len(plain)>1048576 or f.tell()==path.stat().st_size:raise ValueError('bad JSON array')
def public(root,tag):
    inputs=root/'mq_features'/(tag+'_input.json')
    candidates=root/'mq_world_blind'/(tag+'_answers.json')
    text=root/'mq_world_input'/(tag+'_questions.json')
    seal=json.loads((D.parent/'fact_world'/(tag.upper()+'_SEAL.json')).read_bytes())
    original=json.loads((D.parent/'fact_decision/SEAL.json').read_bytes())['reports'][tag]
    verify_file(inputs,original['inputs'])
    verify_file(candidates,seal['predictions'])
    verify_file(text,seal['questions'],True)
    expected=original['size']
    missing=object()
    n=0
    for f,c,q in zip_longest(readarray(inputs),readarray(candidates),readarray(text),fillvalue=missing):
        assert f is not missing and c is not missing and q is not missing
        n+=1
        if f is None:
            assert not c['bound'][0]['agree']
            continue
        i,j=f
        assert old.allowed(i+16*j)
        yield (i+16*j,old_hints(c),events(c)),cues_for(words(q),support(c,'bound'))
    assert n==expected
def cues_for(tokens,path):
    # Only fixed relation cue classes, never original token IDs, names or absolute locations.
    marks=defaultdict(int)
    for pos,r in enumerate(path):
        for phrase,strength in VOCAB[r]:
            for k in range(len(tokens)-len(phrase)+1):
                if tokens[k:k+len(phrase)]==phrase:
                    marks[k]|=1<<pos
                    if strength>=3:marks[k]|=1<<(pos+4)
    ordered=sorted(marks)
    symbols=tuple(marks[i] for i in ordered)
    gaps=tuple(min(8,j-i) for i,j in zip(ordered,ordered[1:]))+((1,) if ordered else ())
    return symbols,gaps
def clock(key,gaps):
    n=len(gaps)
    if not n:return ()
    if key=='uniform':return (Fraction(1),)*n
    if key=='elapsed':return (Fraction(sum(gaps),n),)*n
    if key=='relative':return tuple(Fraction(t*n,sum(gaps)) for t in gaps)
    if key=='tokens':return tuple(Fraction(d) for d in gaps)
    raise ValueError('clock')
def merged(symbols,weights):
    z=[]
    for m,w in zip(symbols,weights,strict=True):
        if z and z[-1][0]==m:z[-1][1]+=w
        else:z.append([m,w])
    return tuple((m,w.numerator,w.denominator) for m,w in z)
def code(y):return np.rint(y*Q).astype('<i4').tobytes()
@lru_cache(maxsize=256)
def features(symbols,gaps):
    keys={'bag':tuple(sorted(symbols)),'order':symbols,'order_span':(symbols,sum(gaps)),'order_gap':(symbols,gaps)}
    metrics={}
    for profile in PROFILES:
        ticks=clock(profile,gaps)
        times=tuple(float(t)*T for t in ticks)
        scalar=merged(symbols,ticks)
        native=run(symbols,times)
        s=visible(native)
        arms=dict(wave=scalar,state=code(s[:2]),theta=code(s[2]),joint=code(s[:3]),right=code(s[3]))
        if profile=='relative':
            f=run(symbols,times,(.25,.75))
            sf=visible(f)
            residual=error(native,f)
            assert max(residual[:3])<5e-12
            actual=run(tuple(m for m,h,k in scalar),tuple(T*h/k for m,h,k in scalar))
            assert max(error(native,actual)[:3])<5e-12
            r=jacobian(symbols,times)
            switches=sum(a!=b for a,b in zip(symbols,symbols[1:]))
            rank=int(np.linalg.matrix_rank(r,tol=1e-12)) if r.size else 0
            assert rank<=min(switches,WIDTH)
            metrics=dict(steps=len(symbols),switches=switches,rank=rank,
                 exact_cut=float(max(residual[:3])),right_cut=float(abs(sf[3]-s[3]).max()),
                 exact_Q20_changed=int(code(sf[:3])!=code(s[:3])),right_Q20_changed=int(code(sf[3])!=code(s[3])),
                 right_vs_continuous=float(abs(s[3]-s[2]).max()))
            arms.update(coalesced=code(visible(actual)[:3]),coalesced_right=code(visible(actual)[3]),split_right=code(sf[3]))
        for key,value in arms.items():keys[profile+'_'+key]=value
    return keys,metrics
def encode(root,tag):
    # Dictionary indices below denote equal observable vectors only. No index is given to any model.
    base={}
    tables=defaultdict(dict)
    metrics=Counter()
    ranks=Counter()
    records=[]
    signature=hashlib.sha256()
    for u,(symbols,gaps) in public(root,tag):
        key=base.setdefault(u,len(base))
        subset,info=features(symbols,gaps)
        row={'base':key}
        signature.update(pack([u,symbols,gaps])+b'\n')
        for k,x in subset.items():
            index=tables[k]
            row[k]=index.setdefault((key,x),len(index))
            if isinstance(x,bytes):signature.update(k.encode()+b'\x00'+x)
        for j in ('exact_cut','right_cut','right_vs_continuous'):
            metrics[j]=max(metrics[j],info[j])
        for j in ('exact_Q20_changed','right_Q20_changed'):metrics[j]+=info[j]
        metrics['nonconstant']+=int(info['switches']>0)
        metrics['with_cues']+=int(info['steps']>0)
        metrics['max_events']=max(metrics['max_events'],info['steps'])
        ranks[info['rank']]+=1
        records.append((u[0],row))
    assert records
    return records,dict(n=len(records),digest=signature.hexdigest(),metrics=dict(metrics),ranks=dict(ranks),
                   classes=dict(base=len(base),**{k:len(v) for k,v in tables.items()}))
def receipts(root,tag,records):
    path=root/'feedback_logs'/(tag+'_ledger.json')
    verify_file(path,old.IDS[tag])
    y=[]
    for group in readarray(path):
        for i,j,g in group:
            assert records[len(y)][0]==16*j+i and g in (0,1)
            y.append(g)
    assert len(y)==len(records)
    return y
def bounds(rows,y,fields):
    counts=defaultdict(lambda:[0,0])
    for (_,r),label in zip(rows,y,strict=True):counts[tuple(r[k] for k in fields)][label]+=1
    return dict(n=len(rows),classes=len(counts),mixed=sum(b*g>0 for b,g in counts.values()),
         floor=sum(min(b,g) for b,g in counts.values()),opposed_pairs=sum(b*g for b,g in counts.values()))
def audit(records,truth):
    fields=list(records[0][1])
    extra=['relative_joint','relative_theta','relative_right','uniform_joint','tokens_joint','elapsed_joint',
              'elapsed_wave','relative_wave','tokens_wave','order_span','order_gap']
    def view(index):
        z=[records[i] for i in index]
        y=[truth[i] for i in index]
        return {k:bounds(z,y,[k]) for k in fields}|{'within_order_'+k:bounds(z,y,['order',k]) for k in extra}
    result={'all':view(range(len(records))),'old_witness':view([i for i,(a,r) in enumerate(records) if a==1483])}
    pairs=defaultdict(set)
    for (a,r),y in zip(records,truth):pairs[r['order']].add(y)
    result['same_order_mixed']=view([i for i,(_,r) in enumerate(records) if len(pairs[r['order']])>1])
    for k,v in result.items():
        for p in PROFILES:
            assert v[p+'_joint']['floor']>=v[p+'_wave']['floor']
            assert v[p+'_joint']['classes']<=v[p+'_wave']['classes']
        assert v['relative_coalesced']==v['relative_joint']
    return result
def start(root,operation):
    locked=json.loads((D/'SEAL.json').read_bytes())
    for k,h in locked.items():assert sha((D/k).read_bytes())==h
    inputs={}
    runs={}
    for t in ('dev','new'):
        runs[t],inputs[t]=encode(root,t)
    summary=dict(sources=inputs,code=sha(pack(locked)))
    if operation=='seal':
        stored('OBSERVATIONS.json',summary)
        print('sealed',sha(pack(summary)))
        return
    assert operation=='score' and pack(summary)+b'\n'==(D/'OBSERVATIONS.json').read_bytes()
    scores={k:audit(rows,receipts(root,k,rows)) for k,rows in runs.items()}
    stored('COUNTS.json',scores)
    print('post hoc counts',sha(pack(scores)))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    start(Path(sys.argv[2]).resolve(),sys.argv[1])
