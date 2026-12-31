"""Independent controlled grammar. Run only outside the editor's source directory.
Synthetic meanings defined by the generation process. Nothing imports the parser.
"""
import sys,json,hashlib,random,gzip
from collections import Counter,defaultdict
from pathlib import Path

KEY=50272000251
CODE=(0,1,2,4,5,6,7,8,9,10)
WORDS={
0:['just','kindly','please','really','simply'],
1:['two','three','four','five','six','seven'],
2:['small','medium','large','extra large'],
4:['bacon','olives','spinach','ham','cheese','onions','pepperoni','tomatoes','garlic'],
5:['thin crust','thick crust','deep dish','stuffed crust'],
6:['light','extra','lots of','a little','double'],
7:['water','soda','pepsi','sprite','lemonade','iced tea'],
8:['bottles','cans','cups','glasses'],
9:['one liter','two liter','twenty ounce','12 ounce'],
10:['without','no','hold','skip','omit','leave off','remove','avoid']}
PARA={
0:['frankly','personally'],1:['dozen','couple'],2:['oversized','petite'],4:['leeks','paprika'],
5:['rustic','woodfired'],6:['scant','ample'],7:['kombucha','sarsaparilla'],8:['cartons','pitchers'],
9:['pint','gallon'],10:['sans','omitting']}
PAIRS=((1,4),(2,8),(7,9),(5,6),(0,10))
NAME={1:'NUMBER',2:'SIZE',4:'TOPPING',5:'STYLE',6:'QUANTITY',7:'DRINKTYPE',8:'CONTAINERTYPE',9:'VOLUME'}
def nonce(r):
    return ''.join(r.choice('bdgklmnprstvwz')+r.choice('aeiou')for _ in range(4))
def vocabulary():
    r=random.Random(KEY)
    words=set()
    while len(words)<65:words.add(nonce(r))
    z=sorted(words)
    r.shuffle(z)
    pool={'natural':PARA}
    for part,n in (('invented',4),('drift',1),('rare',1)):
        pool[part]={k:[z.pop()for _ in range(n)]for k in CODE}
    pool['poly']={}
    for a,b in PAIRS:pool['poly'][a]=pool['poly'][b]=[z.pop()]
    assert not z
    return pool
POOL=vocabulary()
def structure(r,n):
    # Literals are exterior or interstitial text. Only explicit node children are bracketed.
    def pie():
        u=[1]
        if r.random()<.78:u.append(2)
        if r.random()<.45:u.append(5)
        u.append(r.choice(['pizzas','pizzas','pies']))
        for j in range(r.choice([1,1,1,2,2,3])):
            neg=r.random()<.3
            if j:u.append(r.choice(['and','plus']))
            elif not neg:u.append(r.choice(['with','with','including','topped with']))
            if neg:u.append(10)
            x=('COMPLEX_TOPPING',[6,4]) if r.random()<.33 else 4
            u.append(('NOT',[x])if neg else x)
        return 'PIZZAORDER',u
    def drink():
        u=[1]
        if r.random()<.54:u.append(9)
        if r.random()<.73:u.extend([8,'of'])
        u.append(7)
        return 'DRINKORDER',u
    v=[0,r.choice(['bring','send','get','give me','deliver'])]
    for i in range(n):
        if i:v.append(r.choice(['and','also','plus']))
        v.append(drink()if r.random()<.35 else pie())
    v.append(r.choice(['for the table','today','for us','for my guests','for the group','thanks']))
    return 'ORDER',v

def slots(x):
    if isinstance(x,int):yield x
    elif isinstance(x,tuple):
        for a in x[1]:yield from slots(a)
def surface(tree,values):
    tokens=[];flat=[];occ=[];skeleton=[]
    it=iter(values)
    def rec(x):
        if isinstance(x,str):
            tokens.extend(x.split());flat.extend(x.split())
        elif isinstance(x,int):
            w,origin=next(it)
            if origin:occ.append((len(tokens),w,x,origin))
            rec((NAME[x],[w])) if x in NAME else rec(w)
        else:
            tag,children=x
            skeleton.append('('+tag)
            flat.append('('+tag)
            for c in children:rec(c)
            flat.append(')');skeleton.append(')')
    rec(tree)
    return ' '.join(tokens),' '.join(flat),occ,''.join(skeleton)
def draw(r,n,required=None):
    while True:
        q=structure(r,n)
        if required is None or required in slots(q):return q
def drift_role(k):return CODE[(CODE.index(k)+1)%len(CODE)]
def fill(r,q,kind,focus=None):
    roles=list(slots(q))
    j=r.choice([i for i,k in enumerate(roles)if k==focus])if focus is not None else None
    a=[]
    for i,k in enumerate(roles):
        source=k
        origin=''
        if kind=='observe' and r.random()<.24:
            origin=r.choice(['invented']*4+['natural']*2+['poly','drift'])
        if i==j:
            origin='invented' if kind in ('multi','compound')else kind
            if kind=='shift':origin='drift';source=drift_role(k)
        elif kind=='compound'and r.random()<.28:origin='invented'
        elif kind=='rare_expose'and i!=j:origin=''
        if origin=='rare_expose':origin='rare'
        w=r.choice(POOL[origin][source]if origin else WORDS[k])
        a.append((w,origin))
    return surface(q,a)
def corpus():
    r=random.Random(KEY+1)
    obs=[];forms=set();seen=defaultdict(set)
    for i in range(12000+len(CODE)):
        role=CODE[i-12000]if i>=12000 else None
        q=draw(r,r.choice([1,1,2]),role)
        t,y,occ,z=fill(r,q,'observe'if role is None else 'rare_expose',role)
        obs.append(t);forms.add(z)
        for _,w,k,_ in occ:seen[w].add(k)
    obs=sorted(set(obs));r.shuffle(obs)
    return obs,forms,{w:sorted(z)for w,z in seen.items()}
def challenge():
    r=random.Random(KEY+2)
    batch=[]
    for group in ('old','invented','natural','poly','rare','multi','compound','shift'):
        for i in range(320):
            k=None if group=='old'else CODE[i%10]
            q=draw(r,r.choice([3,4])if group in ('multi','compound')else r.choice([1,1,2]),k)
            batch.append((group,*fill(r,q,group,k)))
    # Identical observed strings, incompatible meanings. No change to the adaptation set.
    for i in range(128):
        prefix=r.choice(['please bring','please send','please get','kindly deliver'])
        number=r.choice(WORDS[1]);size=r.choice(WORDS[2]);topping=r.choice(WORDS[4])
        a=POOL['poly'][0][0]
        for k in (0,10):
            q=('ORDER',[prefix,('PIZZAORDER',[1,2,'pizzas with',k,('NOT',[4])if k else 4]),'today'])
            batch.append(('twins',*surface(q,[(number,''),(size,''),(a,'poly'),(topping,'')])))
    r.shuffle(batch)
    return batch

def sha(raw):return hashlib.sha256(raw).hexdigest()
def pack(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
def write(path,obj):
    raw=pack(obj)
    with path.open('xb')as f:f.write(raw)
    return sha(raw)
def make(folder):
    work=folder/'private'
    work.mkdir(parents=True)
    blind=folder/'blind'
    blind.mkdir()
    obs,forms,target=corpus()
    tasks=challenge()
    records={'observe':write(blind/'observe.json',obs),'query':write(blind/'query.json',[z[1]for z in tasks]),
             'answer':write(work/'scoring.json',[tasks,sorted(forms),target]),'n':len(obs),'m':len(tasks),
             'generator':sha(Path(__file__).read_bytes())}
    dev_raw=(folder/'corpus/data/PIZZA_dev.json').read_bytes()
    pin,n=next((g,l)for p,g,l in json.loads((folder/'pizza_blobs.json').read_text())['blobs']if p=='data/PIZZA_dev.json')
    if len(dev_raw)!=n or hashlib.sha1(b'blob '+str(n).encode()+b'\0'+dev_raw).hexdigest()!=pin:raise RuntimeError('dev corpus')
    old=[json.loads(v)['dev.SRC']for v in dev_raw.decode().splitlines()]
    if len(old)!=348:raise RuntimeError('old')
    records['protected']=write(blind/'protected.json',old)
    print(write(folder/'pizza_auto_inputs.json',records),records)
if __name__=='__main__':make(Path(sys.argv[1]))
