"""Only the evaluator knows which realm uses which nonce sense. No parser imports."""
from pathlib import Path
import json,hashlib,random,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_autogram import CODE,WORDS,POOL,nonce,draw,slots,surface
from pizza_panel_synth import KNOWN,UI

BASE=630770277
SWAP={2:5,5:2,4:7,7:4,8:9,9:8,6:10,10:6,1:1,0:0}
PARTS=('invented',)*4+('natural',)*2+('known','poly','rare','novel')
def sha(b):return hashlib.sha256(b).hexdigest()
def data(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def write(p,v):
    b=data(v)
    with p.open('xb')as q:q.write(b)
    return sha(b)
def novel():
    r=random.Random(BASE+9)
    fresh=[nonce(r)for _ in CODE]
    if len(set(fresh))!=len(CODE):raise ValueError('novel collision')
    if set(fresh)&{word for sub in POOL.values()for vals in sub.values()for word in vals}:
        raise ValueError('aliases overlap')
    return dict(zip(CODE,fresh))
NEW=novel()
def names(k,family,realm):
    if family=='known':return [KNOWN[k]]
    # Local interchangeable nonce dialect; English paraphrases remain unchanged.
    use=SWAP[k]if realm=='B'and family in ('invented','novel')else k
    if family=='novel':return [NEW[use]]
    return POOL[family][use]
def history(realm):
    r=random.Random(BASE+(realm=='B'))
    statements=set()
    for i in range(12000+len(CODE)):
        forced=None if i<12000 else CODE[i-12000]
        rule=draw(r,r.choice((1,1,2)),forced)
        fields=list(slots(rule))
        j=r.choice([p for p,k in enumerate(fields)if k==forced])if forced is not None else None
        values=[]
        for p,k in enumerate(fields):
            if p==j:words=names(k,'rare',realm)
            elif r.random()<.26:
                f=r.choice(['invented']*4+['natural']*2+['poly','novel'])
                words=names(k,f,realm)
            else:words=WORDS[k]
            values.append((r.choice(words),''))
        statements.add(surface(rule,values)[0])
    seq=sorted(statements);r.shuffle(seq)
    if len(seq)<10000:raise ValueError('history')
    return seq
def text(k,name,mode):
    values=dict(KNOWN)
    values[k]=name
    def slot(code):return values[code]
    def get(key,a,b):return slot(key)if k==key else (a if mode<=1 else b)
    count=get(1,'three','five')
    size=get(2,'large','small')
    food=get(4,'olives','cheese')
    drink=get(7,'water','lemonade')
    quant=get(6,'extra','light')
    jar=get(8,'bottles','cans')
    prefix=('please send','kindly send','bring me','could you get')[mode]
    suffix=('for the patio','for tonight','this evening','before sunset')[mode]
    if k in (7,8,9):
        center=[count]+([name]if k==9 else [])+[jar,'of',drink]
    else:
        center=[count,size]+([name]if k==5 else [])+['pizzas'if mode<=1 else 'pies']
        if k==10:center.extend([name,food])
        else:center.extend(['with'if mode<=1 else 'including']+([quant]if k==6 else [])+[food])
    if mode==3:
        prefix+=' two glasses of soda and'if k not in (7,8,9)else' two plain pies and'
    return ' '.join([prefix,*center,suffix])
def batch():
    out=[]
    def item(src,x,w,k,group,part,cluster):
        mark=w.split()[-1]
        if x.split().count(mark)!=1:raise ValueError('focus must be unique')
        out.append((dict(text=x,focus=mark),src,[UI[k],mark.upper()],group,part,cluster))
    for src in ('A','B'):
        for k in sorted(KNOWN):
            seen={}
            for family in PARTS:
                n=seen.get(family,0);seen[family]=n+1
                name=names(k,family,src)[n]
                for edge in range(4):
                    item(src,text(k,name,edge),name,k,'paraphrase',family,[src,k,family,n])
    variants=('please send','kindly bring','please get','deliver','send us')
    for pair,skeleton in [
        ((2,5),'two {} pizzas with cheese'),
        ((6,10),'three large pizzas with {} bacon'),
        ((8,9),'three {} of water'),
        ((4,7),'two medium pizzas with olives and {}')]:
        for k in pair:
            for w in POOL['invented'][k]:
                for j,hdr in enumerate(variants):
                    x=hdr+' '+skeleton.format(w)+' for a meeting'
                    item('A',x,w,k,'twin','invented',[k,w,j])
                    item('B',x,w,SWAP[k],'twin','invented',[k,w,j])
    # Intentional hidden corruption of an anchor convention, while inputs and evidence stay identical.
    for k in sorted(KNOWN):
        if k==1:continue
        w=KNOWN[k]
        for edge in range(4):
            item('A',text(k,w,edge),w,SWAP[k],'broken','known',[k,edge])
    random.Random(BASE+91).shuffle(out)
    return out
def main(d):
    b=d/'blind';p=d/'private'
    b.mkdir();p.mkdir()
    hist={s:history(s)for s in ('A','B')}
    tasks=batch()
    obj=dict(program=sha(Path(__file__).read_bytes()),size=len(tasks),
             n={k:len(v)for k,v in hist.items()},histories={s:write(b/(s+'.json'),v)for s,v in hist.items()},
             messages=write(b/'utterance.json',[x[0]for x in tasks]),
             source=write(b/'origin.json',[x[1]for x in tasks]),
             reference=write(p/'oracle.json',tasks))
    print(write(d/'pizza_sem_input.json',obj),obj)
if __name__=='__main__':main(Path(sys.argv[1]))
