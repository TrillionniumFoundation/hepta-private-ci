"""Fresh controlled meanings. Only this local process sees the hidden role at prediction time."""
from pathlib import Path
import sys,json,subprocess,random,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_ask_source import SITUATIONS,LABEL,phrase,require,raw,sha,write
MODES=SITUATIONS+('agree_to_wrong',)
def tasks():
    r=random.Random(477031+100003)
    words=set()
    while len(words)<96:
        words.add(''.join(r.choice('aeiou')+r.choice('bcdfghkmnprstvy')for _ in range(4)))
    pairs=list(itertools.combinations(range(4),2))
    examples=[]
    for i,w in enumerate(sorted(words)):
        for grp in [pairs[i%6],range(4)]:
            x=dict(focus=w,revision=9,text=r.choice(['kindly send ','please bring ','please get '])+w+' for my group',
                   possible=sum(1<<k for k in grp))
            for j,k in enumerate(grp):
                examples.append((x,k,grp[(j+1)%len(grp)],i))
    r.shuffle(examples)
    return examples
def answer(row,condition,request,first):
    x,z,alt,i=row
    word,v,t,query=request
    require(word==x['focus']and v==9 and t in (1,2))
    if condition=='silent'or condition=='miss'+str(t)or(condition=='quarter'and(i//(4**(t-1)))%4==0):return None
    if condition=='replay'and t==2:return first
    if condition=='joint':z=alt
    if condition=='stale':v-=1
    if condition=='other_word':word='otherword'
    if condition=='vague':text='uncertain'
    elif t==1:
        corrupt=condition in ('flip1','agree_to_wrong')
        if query=='example'and corrupt:z=alt
        text=phrase(word,query,z,corrupt,1)
    else:
        require(query.startswith('confirm/'))
        yes=int(query.split('/')[1])==LABEL[z]
        if condition=='flip2':yes=not yes
        if condition=='agree_to_wrong':yes=True
        text='yes use '+word+' in that sense'if yes else 'no reject that sense for '+word
    return [word,v,t,query,text]
def prepare(d,actor):
    rows=tasks()
    rec=dict(implementation=sha(Path(__file__).read_bytes()),actor=sha((actor/'pizza_confirm.py').read_bytes()),
             visible=write(d/'confirm_inputs.json',[x[0]for x in rows]),keys=write(d/'private/confirm_keys.json',rows),modes=MODES)
    print(write(d/'pizza_confirm_plan.json',rec))
def stage(d,actor,deps,pin):
    meta=(d/'pizza_confirm_plan.json').read_bytes()
    rows=tasks()
    require(sha(meta)==pin and sha(raw(rows))==json.loads(meta)['keys'])
    require(sha(Path(__file__).read_bytes())==json.loads(meta)['implementation'])
    require(sha((actor/'pizza_confirm.py').read_bytes())==json.loads(meta)['actor'])
    with subprocess.Popen([sys.executable,'-I','-B',str(actor/'pizza_confirm.py'),str(deps)],cwd=actor,
                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)as p:
        out={}
        for mode in MODES:
            records=[]
            for row in rows:
                p.stdin.write(raw(row[0]))
                n=0;first=None
                while True:
                    kind,x=json.loads(p.stdout.readline())
                    if kind=='finish':
                        require(x[1]==n);records.append(x);break
                    n+=1;require(n<=2 and x[2]==n and kind=='ask')
                    response=answer(row,mode,x,first)
                    if n==1:first=response
                    p.stdin.write(raw(response))
            out[mode]=records
        p.stdin.write(raw(None))
        cert=json.loads(p.stdout.readline())
        require(p.wait(timeout=10)==0)
    rec=dict(plan=pin,forecasts=write(d/'private/confirm_outputs.json',out),trace=cert)
    print(write(d/'pizza_confirm_seal.json',rec))
if __name__=='__main__':
    d=Path(sys.argv[2]);actor=Path(sys.argv[3])
    if sys.argv[1]=='prepare':prepare(d,actor)
    else:stage(d,actor,*sys.argv[4:])
