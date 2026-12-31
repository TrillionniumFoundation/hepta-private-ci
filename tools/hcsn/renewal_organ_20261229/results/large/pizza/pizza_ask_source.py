"""Synthetic responder isolated from the decision process. No network or person is contacted."""
from pathlib import Path
from itertools import combinations
import hashlib,sys,json,os,random,subprocess
SEED=477031
PLAN='ec60c14c3e8190d77c6cef18056ed57d04448d6cecd85cc0c1c433126b98cad9'
SITUATIONS=('clean','silent','miss1','miss2','quarter','stale','other_word','replay','vague','flip1','flip2','joint')
POLICY=('none','fixed','active1','fixed_twice','active2','robust2','one_full','two_full')
LABEL=(5,4,9,7)
def raw(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def write(p,x):
    b=raw(x)
    with p.open('xb')as f:f.write(b)
    return sha(b)
def require(ok):
    if not ok:raise ValueError('protocol')
def problems():
    rand=random.Random(SEED)
    pairs=list(combinations(range(4),2))
    terms=[];rows=[]
    while len(terms)<96:
        w=''.join(rand.choice('bdfghklmnprstvy')+rand.choice('aeiou')for _ in range(4))
        if w not in terms:terms.append(w)
    for i,w in enumerate(terms):
        for group in (pairs[i%6],tuple(range(4))):
            x=dict(text=rand.choice(['please bring','please send','kindly get','please deliver'])+' '+w+' for pickup',
                focus=w,revision=7,possible=sum(1<<k for k in group))
            for k in group:
                # The caller sees the public group mask but not this code or counterfactual.
                r=group[(group.index(k)+1)%len(group)]
                rows.append((x,k,r,i))
    rand.shuffle(rows)
    return rows
def phrase(word,request,z,bad,step):
    if request=='scene':
        beverage=(z>=2)^bad
        term='drink'if beverage else'pizza'
        region='beverage'if beverage else'food'
        return 'use '+word+' for the '+term if step==1 else 'keep '+word+' on the '+region+' side'
    if request=='use':
        content=(z%2==1)^bad
        if content:return 'include '+word+' itself'if step==1 else 'the item should be '+word
        return 'set the option to '+word if step==1 else 'the setting should be '+word
    require(request=='example')
    template=(('make the crust {}','scatter {} on the pizza','send a {} bottle of water','pour me some {}'),
              ('use {} for the crust','please top it with {}','measure out {} of water','bring a glass of {}'))
    return template[step-1][z].format(word)
def reply(row,mode,key,first):
    x,z,alternate,i=row
    w,v,step,request=key
    require(w==x['focus']and v==x['revision']and step in (1,2)and request in ('scene','use','example'))
    if mode in ('silent','miss'+str(step)):return None
    if mode=='quarter' and ((i%4==0)if step==1 else ((i//4)%4==0)):return None
    if mode=='replay'and step==2:return first
    if mode=='other_word':w='mismatchedword'
    if mode=='stale':v-=1
    flip=mode=='flip'+str(step)
    if mode=='joint'or (request=='example'and flip):z=alternate
    text=phrase(w,request,z,flip,step)
    if mode=='vague':text='perhaps '+w+' will work'
    return [w,v,step,request,text]
def prepare(d):
    rows=problems()
    (d/'private').mkdir()
    key=write(d/'private/key.json',[[x,LABEL[z],LABEL[other],i]for x,z,other,i in rows])
    vis=write(d/'visible.json',[x for x,z,other,i in rows])
    rec=dict(oracle=key,visible=vis,n=len(rows),source=sha(Path(__file__).read_bytes()),plan=PLAN,
             policies=POLICY,environments=SITUATIONS)
    print(write(d/'pizza_ask_input.json',rec))
def serve(engine,d,deps,inputpin):
    b=(d/'pizza_ask_input.json').read_bytes()
    require(sha(b)==inputpin and json.loads(b)['source']==sha(Path(__file__).read_bytes()))
    rows=problems()
    require(sha(raw([x[0]for x in rows]))==json.loads(b)['visible'])
    # The actor receives only the public item, strategy, and responses to its actual requests.
    with subprocess.Popen([sys.executable,'-I','-B',str(engine/'pizza_ask_predict.py'),str(deps)],
              stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0,cwd=engine)as p:
        proposals={}
        for event in SITUATIONS:
            proposals[event]={}
            for policy in POLICY:
                out=[]
                for row in rows:
                    p.stdin.write(raw([policy,row[0]]))
                    n=0;first=None
                    while True:
                        kind,val=json.loads(p.stdout.readline())
                        if kind=='finish':
                            require(val[1].get('requests',0)==n)
                            out.append(val);break
                        n+=1;require(kind=='ask'and n<=2 and val[2]==n)
                        text=reply(row,event,val,first)
                        if n==1:first=text
                        p.stdin.write(raw(text))
                proposals[event][policy]=out
        p.stdin.write(raw(None))
        proof=json.loads(p.stdout.readline())
        require(p.wait(timeout=10)==0)
    pin=write(d/'private/predictions.json',proposals)
    receipt=dict(inputs=inputpin,proof=proof,predictions=pin,episodes=sum(len(v)for q in proposals.values()for v in q.values()))
    print(write(d/'pizza_ask_seal.json',receipt),receipt)
if __name__=='__main__':
    if sys.argv[1]=='prepare':prepare(Path(sys.argv[2]))
    else:serve(Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[4]),sys.argv[5])
