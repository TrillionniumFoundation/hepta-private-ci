"""Data gateway. Only sQuestion is returned to the inference program."""
from pathlib import Path
import json,sys,re,hashlib
from collections import Counter,defaultdict
from decimal import Decimal
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'story_revise')]
from transfer import text as asdiv
from split import capture,pack,h
AGG='23ee9f8525a080a010174a06f421c2da8f3160bd'
DOC='0377b79e00e1c20ec88473d45affed84f2322718'
def get(p,sha,size):
    raw=p.read_bytes()
    assert len(raw)==size and hashlib.sha1(b'blob %d\0'%size+raw).hexdigest()==sha
    return raw
def view(raw):
    records=json.loads(get(raw,AGG,598951))
    xs=[z['sQuestion'] for z in records]
    assert xs and all(type(x)==str for x in xs)
    return xs
def history(root):
    example=re.search(r'"sQuestion":\s*(".*?"),\s*"quants"',get(root/'frames/intro.md',DOC,4806).decode(),re.S)
    ref=[json.loads(example[1])]
    ref.extend(' '.join(pair) for pair in capture(root/'sv/SVAMP.json'))
    ref.extend(' '.join(pair) for pair in asdiv(root/'revise/ASDiv.xml'))
    assert len(ref)==3306
    return ref
def normalize(s):
    t=re.sub(r'\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?','#',s.lower())
    return tuple(re.findall('[a-z]+|#',t))
def shingles(z):
    return set(zip(z,z[1:],z[2:]))
def split(ref,xs):
    prior={normalize(x) for x in ref}
    groups=[shingles(x) for x in sorted(prior)]
    rev=defaultdict(list)
    for i,words in enumerate(groups):
        for word in words:rev[word].append(i)
    out=[]
    for x in xs:
        t=normalize(x)
        if t in prior:out.append('exact');continue
        g=shingles(t)
        overlap=Counter(i for word in g for i in rev[word])
        close=any(3*n>=len(g)+len(groups[i]) for i,n in overlap.items())
        out.append('near' if close else 'far')
    return out
def extract(root,raw,out):
    xs=view(raw);ref=history(root);flags=split(ref,xs)
    with out.open('xb') as f:f.write(pack(xs))
    print(json.dumps(dict(n=len(xs),source=AGG,input=h(pack(xs)),previous=h(pack(ref)),
         split=h(pack(flags)),counts=Counter(flags)),indent=1,sort_keys=True))
def numeric(x):
    if type(x)!=list or len(x)!=1 or type(x[0]) not in (int,float,str):return None
    if isinstance(x[0],str) and not re.fullmatch(r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?',x[0].strip()):return None
    y=Decimal(str(x[0]))
    return y if y.is_finite() else None
def state(a,y):
    if a==None:return '-'
    return 'Y' if y!=None and abs(Decimal(a)-y)<=Decimal('0.000001') else 'X'
def summary(arr):
    c=Counter(arr);return dict(n=len(arr),right=c['Y'],wrong=c['X'],silent=c['-'],utility=c['Y']-4*c['X'])
def score(events,labels,indices):
    states={k:[state(xs[i][0],labels[i]) for i in indices] for k,xs in events.items()}
    assert states['direct']==states['main']
    scores={k:summary(v) for k,v in states.items()}
    p,m=scores['parent'],scores['main']
    tests=dict(coverage=20*(m['right']+m['wrong'])>=3*m['n'] and m['n']>0,
       positive=m['utility']>0,beats=m['utility']>p['utility'],retains=m['right']>=p['right'])
    flow={k:dict(Counter(x+y for x,y in zip(v,states['main'],strict=True))) for k,v in states.items()}
    by=defaultdict(list)
    for i,z in zip(indices,states['main'],strict=True):by[events['main'][i][1]].append(z)
    return dict(scores=scores,tests=tests,passes=all(tests.values()),
        unreadable=sum(labels[i] is None for i in indices),transitions=flow,kind={k:summary(v) for k,v in by.items()})
def grade(root,raw,stream):
    archive=json.loads((D/'SEALED.json').read_bytes())
    assert h(stream.read_bytes())==archive.pop('sealed')
    stored=json.loads(stream.read_bytes())
    assert stored['report']==archive
    xs=view(raw);flags=split(history(root),xs)
    idx=json.loads((D/'INPUTS.json').read_bytes())
    assert h(pack(xs))==idx['input']==archive['input'] and h(pack(flags))==idx['split']
    events=stored['events']
    assert events['main']==events['direct']
    assert all(len(v)==len(xs) and h(pack(v))==archive['arms'][k]['stream'] for k,v in events.items())
    labels=[numeric(z.get('lSolutions')) for z in json.loads(get(raw,AGG,598951))]
    r={k:score(events,labels,[i for i,z in enumerate(flags) if z==k or k=='all']) for k in ['all','far','near','exact']}
    r['joint']=r['all']['passes'] and r['far']['passes']
    r['sealed']=h(stream.read_bytes())
    print(json.dumps(r,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    {'extract':extract,'grade':grade}[sys.argv[1]](*map(Path,sys.argv[2:]))
