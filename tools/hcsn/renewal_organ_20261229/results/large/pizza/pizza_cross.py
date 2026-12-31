"""Secondary, recursive TOP reader and test after an independently accepted prediction digest."""
from pathlib import Path
from collections import Counter
from math import comb
import hashlib,json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))


def sha(b):return hashlib.sha256(b).hexdigest()


def need(q,reason):
    if not q:raise ValueError(reason)


def parse(value):
    if value is None:return (),Counter(),None
    tokens=value.split()
    cursor=0
    leaves=[]
    intervals=[]
    def expr():
        nonlocal cursor
        if cursor>=len(tokens):raise ValueError('truncated')
        token=tokens[cursor];cursor+=1
        if token==')':raise ValueError('extra closing')
        if not token.startswith('('):
            leaves.append(token)
            return token
        beg=len(leaves)
        subtree=[]
        while cursor<len(tokens)and tokens[cursor]!=')':
            subtree.append(expr())
        if cursor==len(tokens):raise ValueError('unclosed')
        cursor+=1
        intervals.append((token[1:],beg,len(leaves)))
        return (token[1:],tuple(subtree))
    try:structure=expr()
    except ValueError:return (),Counter(),None
    if cursor!=len(tokens)or not isinstance(structure,tuple)or structure[0]!='ORDER':return (),Counter(),None
    return tuple(leaves),Counter(intervals),structure


def contrast(x,y):
    gain=sum(a and not b for a,b in zip(x,y,strict=True))
    loss=sum(b and not a for a,b in zip(x,y,strict=True))
    n=gain+loss
    return dict(gain=gain,loss=loss,paired_two_sided=min(1.,(2*sum(comb(n,k)for k in range(min(gain,loss)+1)))/(1<<n)))


def run(split,seal):
    need(split in ('dev','test'),'split')
    raw=(ROOT/('pizza_'+split+'_seal.json')).read_bytes()
    need(sha(raw)==seal,'seal')
    manifest=json.loads(raw)
    plan=(ROOT/'pizza_lock.json').read_bytes()
    need(sha(plan)==manifest['lock'],'plan')
    for name,h in json.loads(plan)['source'].items():need(sha((ROOT/name).read_bytes())==h,name)
    values={}
    for name,rec in manifest['arms'].items():
        b=(ROOT/'private'/(split+'_'+name+'.jsonl')).read_bytes()
        need(sha(b)==rec['outputs'],'outputs')
        values[name]=[json.loads(x)for x in b.splitlines()]
    score=json.loads((ROOT/('pizza_'+split+'_score.json')).read_bytes())
    need(score['seal']==seal,'score identity')
    rel='data/PIZZA_'+split+'.json'
    blob=(ROOT/'corpus'/rel).read_bytes()
    git_id=hashlib.sha1(b'blob '+str(len(blob)).encode()+b'\0'+blob).hexdigest()
    need([rel,git_id,len(blob)]in json.loads((ROOT/'pizza_blobs.json').read_bytes())['blobs'],'official')
    data=[json.loads(row)for row in blob.splitlines()]
    n=len(data)
    need(n==manifest['n']==(348 if split=='dev'else 1357),'n')
    ref=[parse(v[split+'.TOP'])for v in data]
    text=[tuple(v[split+'.SRC'].split())for v in data]
    totals={};bycase={}
    for name,output in values.items():
        c=Counter()
        exact=[]
        for x,(a,t,g),y in zip(text,ref,output,strict=True):
            b,p,f=parse(y)
            h=bool(f and g and f==g)
            exact.append(h)
            c.update(exact=int(h),ref_valid=int(bool(g)),valid=int(bool(f)),restore=int(x==b),
                     ref_restore=int(a==x),pred=p.total(),ref=t.total(),hit=(t&p).total())
        r=score['results'][name]['groups']['all']
        need(all(r[k]==v for k,v in c.items()),'metric disagreement '+name)
        totals[name]=dict(c);bycase[name]=exact
    out={}
    for name in values:
        if name=='scope':continue
        ctr=contrast(bycase['scope'],bycase[name])
        need(all(score['pairs']['scope/'+name][k]==ctr[k]for k in ('gain','loss')),'pair')
        out['scope/'+name]=ctr
    return dict(split=split,seal=seal,official=sha(blob),n=n,checks=totals,contrasts=out)


if __name__=='__main__':
    split,seal=sys.argv[1:3]
    obj=run(split,seal)
    b=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    out=ROOT/('pizza_'+split+'_cross.json')
    if '--check'in sys.argv:need(out.read_bytes()==b,'drift')
    else:
        with out.open('xb')as f:f.write(b)
    print(sha(b),obj['checks']['scope'],obj['contrasts']['scope/catalog'])
