"""Reconstruct the pre-existing public control. No transcripts or raw IDs are persisted."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import re,sys,json,zlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_transfer import restaurant as F,split as S,run as R
from context_transfer.model import key,need
from context_transfer.run import encoded
from dialogue_state.normalize import norm

PIN='2817277d1a623cf4da486f97f6b4ae7bd1fdd0be59692ef98f1fa687ad0d59fd'
OLD='bbee6e206cfd7434a3305437293ceb5a89c028e643dc2e9fa81f3aebebfe934c'
FIELDS=('date','time','name','location')


def save(name,collect,**data):
    raw=encoded(dict(data,authority='DENY_ALL',executed=False))
    p=ROOT/(name+'.json')
    if collect and not p.exists():
        with p.open('xb') as z:
            z.write(raw)
    need(p.read_bytes()==raw)
    h=sha256(raw).hexdigest()
    print(name,len(raw),h,flush=True)
    return h


def load(folder):
    need(sha256((F.ROOT/'FOOD_RESULTS.json').read_bytes()).hexdigest()==OLD)
    captured={}
    restore=S.restore
    def retain(path):
        bank,old,tokens=restore(path)
        captured['bank']=bank
        captured['old']=old
        return bank,old,tokens
    S.restore=retain
    try:
        F.run(folder,PIN,False)
    finally:
        S.restore=restore
    bank=captured['bank']
    inv,g,groups=S.candidates(bank,captured['old'])
    old=json.loads((F.ROOT/'FOOD_SPLIT.json').read_bytes())['support']
    data={}
    for part in ('strict','opening_only'):
        selected,_=S.cases(bank,groups[part],F.SPEC,True)
        occurrences,_=F.every(bank,groups[part])
        for name,rows in sorted({**selected,**occurrences}.items()):
            data[part+'.'+name]=rows
    need({k:len(v) for k,v in data.items()}==old)
    return data,bank


def tokens_all(bank):
    # Discard individual tokens after deriving their digest. Only aggregate counters leave memory.
    marker=set()
    ids=set()
    for _,_,body in bank.values():
        turns=json.loads(zlib.decompress(body))
        ids.add(S.signature(turns))
        marker.update(S.digest(key(x)) for r,x,_ in turns if r=='USER')
    return ids,marker


def profile(data,collect):
    out={}
    for group in ('strict.complete','opening_only.complete'):
        totals=Counter()
        fields={f:Counter() for f in FIELDS[1:]}
        for hist,x,(_,_,_,gold,_) in data[group]:
            totals['n']+=1
            present=[]
            for i in range(1,4):
                c=fields[FIELDS[i]]
                locations=[]
                for j,(role,text) in enumerate((*hist,('USER',x))):
                    for val in gold[i]:
                        for m in re.finditer(r'(?<!\w)'+re.escape(val)+r'(?!\w)',text,re.I):
                            locations.append((j,role,text,m))
                if not locations:
                    c['absent']+=1
                    continue
                present.append(i)
                c['seen']+=1
                users=any(a[1]=='USER' for a in locations)
                systems=any(a[1]=='SYSTEM' for a in locations)
                c['only_system']+=int(not users)
                c['only_user']+=int(not systems)
                c['both']+=int(users and systems)
                j,role,text,m=locations[-1]
                c['last_current' if j==len(hist) else 'last_'+role]+=1
                c['age_'+str(min(8,len(hist)-j))]+=1
                raw=m[0]
                if i in (2,3):
                    c['title_pattern']+=int(raw.istitle())
                    c['first_upper']+=int(raw[0].isupper())
                    c['lowercase']+=int(raw.islower())
                    c['multiple']+=int(' ' in raw)
                    c['punctuation']+=int(bool(re.search(r"[^a-zA-Z0-9 ]",raw)))
                    phrase=re.search(r"(?i)\b(at|in|of|near|named|called|is|for|try|suggest|found|book|reserve|recommend|about|have|and|or)\s*$",text[:m.start()])
                    c['before_'+(phrase[1].lower() if phrase else 'other')]+=1
                    c['sentence_start']+=int(not text[:m.start()].strip())
            totals['three_visible']+=int(len(present)==3)
        out[group]=dict(summary=totals,fields=fields)
    return save('PROFILE',collect,previous=OLD,groups=out)
