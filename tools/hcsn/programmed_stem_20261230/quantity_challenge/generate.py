"""Private source. No benchmark, model, answer cache, or network input."""
from pathlib import Path
import hashlib, json,sys,re,random,os
from fractions import Fraction as F
from decimal import Decimal
D=Path(__file__).resolve().parent
pack=lambda x:json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode()
sha=lambda x:hashlib.sha256(x).hexdigest()
def evaluate(expr,kind=F):
    stack=[];results=[]
    for word in expr.split():
        if word in ('+','-','*','/'):
            y=stack.pop();x=stack.pop()
            if word=='+':z=x+y
            if word=='-':z=x-y
            if word=='*':z=x*y
            if word=='/':z=x/y
            results.append(z);stack.append(z)
        elif word.startswith('r'):
            stack.append(results[int(word[1:])])
        else:stack.append(kind(word))
    assert len(stack)==1
    return stack[0],len(results)

def secondary():
    out={}
    for line in (D/'manual.txt').read_text().splitlines():
        tag,*answers=line.split()
        names=[tag] if len(tag)==4 else [tag+str(k)+str(i) for k in range(1,6) for i in range(1,5)]
        for name,target in zip(names,answers,strict=True):
            assert name not in out
            out[name]=F(target)
    assert len(out)==144
    return out

def compose(seed):
    check=secondary()
    raw=(D/'authored.txt').read_text().splitlines()
    questions={}
    labels={}
    normalized=set()
    for pos,line in enumerate(raw):
        name,rule,text=line.split('|')
        assert name not in labels and text and ('e'==name[0])==(re.search('[\u4e00-\u9fff]',text) is None)
        norm=re.sub(r'[\W_]+','',re.sub(r'\d+(?:\.\d+)?','#',text.lower()))
        assert norm not in normalized,('repeat',pos)
        normalized.add(norm)
        kind=name[2]
        if kind=='U':
            a,b,c,x,y,u,v=map(int,rule.split())
            assert x!=u and a*x+b*y==a*u+b*v==c and min(x,y,u,v)>0
            if name in ['ebU1','zbU1']:assert x>y and u>v
            if name=='zcU1':assert x!=y and u!=v
            target=None
        elif kind=='C':
            first,second=rule.split(':')
            assert evaluate(first)[0]!=evaluate(second)[0]
            target=None
        elif kind=='O':
            assert rule in ('description','category')
            target=None
        else:
            y,n=evaluate(rule)
            assert n==int(kind),('cost',pos)
            assert y==check.pop(name),('manual',pos)
            assert y==F(evaluate(rule,Decimal)[0]),('decimal',pos)
            target=str(y)
        questions[name]=text
        labels[name]=dict(lang=name[0],domain=name[1],kind=kind,target=target)
    assert not check and len(labels)==180
    ids=sorted(labels)
    random.Random(int(seed,16)).shuffle(ids)
    return pack([questions[k] for k in ids]),pack([labels[k] for k in ids])

def build(new):
    if new:
        with (D/'order.txt').open('x') as s:s.write(os.urandom(32).hex())
    seed=(D/'order.txt').read_text()
    q,a=compose(seed)
    sources={name:sha((D/name).read_bytes()) for name in ('authored.txt','manual.txt','order.txt','generate.py')}
    b=pack(sources)
    docs={'questions.json':q,'labels.json':a,'source.json':b}
    for path,data in docs.items():
        if new:
            with (D/path).open('xb') as f:f.write(data)
        assert data==(D/path).read_bytes()
    return {k:sha(v) for k,v in docs.items()}

if __name__=='__main__':
    if not __debug__:raise RuntimeError
    if sys.argv[1]=='test':compose('0');print('all checks passed')
    else:print(json.dumps(build(sys.argv[1]=='seal'),sort_keys=True))
