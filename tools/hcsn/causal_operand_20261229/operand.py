"""Masked comparison metadata. Only fixed integer bins and backward references."""
import sys
from pathlib import Path
from collections import defaultdict
import json
import re
import numpy as np

ROOT=Path(__file__).resolve().parent
POOL=ROOT.parent/'causal_codepool_20261229'
sys.path.insert(0,str(POOL))
from cohort import verified,load,save,check,ONLINE,TRANSFER,prior_contexts,REF,REPO
from corpus import clean,masked,events
from extract import LINE,OPS

TYPES='u64 usize u8 u32 u16 i64 bool u128 i32'.split()
KINDS='param const call int.add.wrap int.cast buffer.load int.sub.wrap int.mul.wrap buffer.len bit.and bool.or select bit.or int.shl.checked buffer.load.u64.le int.shr.checked bool.and bit.xor int.add.checked borrow.read int.mul.checked int.div.checked int.sub.checked int.rem.checked cmp'.split()
NFEATURES=15


def code(s,lexicon):
    return 1+lexicon.index(s) if s in lexicon else 0


def literal(v):
    if type(v)==bool:
        return 1+int(v)
    if type(v)!=int:
        return 0
    if 0<=v<=255:
        return 3+v
    n=abs(v)
    width=min(64,n.bit_length())
    if n&(n-1)==0:
        return 259+width
    if n&(n+1)==0:
        return 324+width
    if (1<<64)-256<=v<(1<<64):
        return 389+(1<<64)-v
    return 646+width


def features(text,rows):
    """Never record identifiers. Resolve names only inside the defining block."""
    unknown=(0,0,0,0)
    defs={}
    prev={}
    context=[0]*4
    result=[]
    for no,line in enumerate(text.splitlines(),1):
        if line.startswith(('fn ','block ')):
            param=code('param',KINDS)
            defs={name:(param,code(tp,TYPES),param,0) for name,tp in re.findall(r'(\w+):(\w+)',line)}
            prev={}
            context=[0]*4
            continue
        m=LINE.fullmatch(line)
        if not m:
            continue
        var,tp,op,params,tail=m.groups()
        args=[s.strip() for s in params.split(',')]
        operands=[defs.get(s,unknown) for s in args]
        if op.startswith('compare.') and op.split('.')[1] in OPS:
            check(rows[len(result)][0]==no,'comparison order')
            left,right=operands
            # Previous-index field is a reference only. Predictors consume the
            # earlier label if present, never the numeric index itself.
            earlier,old=prev.get(args[0],(-1,0))
            delta=0 if not old or not right[-1] else 2+int(right[-1]>old)-int(right[-1]<old)
            result.append([*left,*right,earlier,delta,int(bool(prev)),*context])
            prev[args[0]]=(len(result)-1,right[-1])
            op='cmp'
        k=code(op,KINDS)
        root=k
        value=0
        if op=='const':
            value=literal(json.loads(tail).get('value'))
        if op=='int.cast' and operands:
            root=operands[0][2]
            value=operands[0][3]
        defs[var]=(k,code(tp,TYPES),root,value)
        prev.pop(var,None)
        context=context[1:]+[k]
    check(len(result)==len(rows),'feature count')
    return result


def source_data(cache):
    all_features=[]
    for tag,cohort in load(ONLINE/'sources.json')['cohorts'].items():
        panel=load(ONLINE/'data'/(tag+'-events.json'))
        by_path={p:(h,n) for p,h,n in cohort['files']}
        for name,rows in panel.items():
            raw=verified(cache,name,*by_path[name]).decode()
            check(events(raw)==rows,'source replay')
            all_features.extend(features(raw,rows))
    return all_features


def pack(path,features):
    a=np.array(features,dtype='<i4').reshape(-1,NFEATURES)
    with path.open('xb') as f:
        np.savez_compressed(f,x=a)


def unpack(path,panel):
    with np.load(path,allow_pickle=False) as z:
        a=z['x']
    check(a.dtype=='<i4' and a.shape==(sum(map(len,panel.values())),NFEATURES),'features')
    offset=0
    records=[]
    for rows in panel.values():
        part=a[offset:offset+len(rows)].tolist()
        check(all(-1<=r[8]<i for i,r in enumerate(part)),'forward reference')
        records.append((rows,part))
        offset+=len(rows)
    return records


def train_data():
    groups=[load(ONLINE/'data'/(tag+'-events.json')) for tag in ('train','select','test')]
    joined=groups[0]|groups[1]|groups[2]
    check(len(joined)==100,'tasks')
    records=unpack(ROOT/'source.npz',joined)
    return groups,records


def register():
    earlier=load(POOL/'sources.json')
    ids=sorted(row[1] for row in earlier['candidates'] if row[3]=='unselected')
    check(len(ids)==211 and len(set(ids))==211,'remaining pool')
    take=set(ids[:64])
    selected=[r[:3] for r in earlier['candidates'] if r[3]=='unselected' and r[1] in take]
    return dict(repo=REPO,commit=REF,rank=[65,128],files=selected)


def extract(cache,first_cache,old_cache,out):
    prior=prior_contexts(old_cache)
    def read(item):
        raw=verified(item[0],*item[1:]).decode()
        try:
            return raw,events(raw)
        except ValueError:
            return raw,None
    for name,blob,n in load(POOL/'sources.json')['files']:
        _,rows=read((first_cache,name,blob,n))
        if rows:
            prior['pool/'+name]=masked(rows)
    meta=load(ROOT/'sources.json')
    check(register()==meta,'frozen inventory')
    panel={}
    side=[]
    for name,blob,n in meta['files']:
        raw,rows=read((cache,name,blob,n))
        panel[name]=rows
        if rows:
            side.extend(features(raw,rows))
    _,audit=clean(panel,prior)
    out.mkdir(exist_ok=False)
    save(out/'events.json',panel)
    save(out/'audit.json',audit)
    pack(out/'features.npz',side)
