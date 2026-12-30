"""Audio-only prototype memory. No test question words, topics, hop IDs or answers."""
from pathlib import Path
import sys,json,hashlib,os,time
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from film_graph import Cinema,mm,slot,key,number
from film_predict import Roles,file
from film_predict import body,read,project,check,dump
from core_small import step
HERE=Path(__file__).resolve().parent
PINS={'train_questions.jsonl':'618b143fcc651426bab082fd783d2bf8320b5d8067c60fe20c1d6987253485f0',
      'train.npz':'06ebe04df9f9d57a8bf35fa0cfda995e994c8e631d7f6e0a36a96e0d9872343f',
      'test.npz':'bd5cd0072697a494732bf66231bc4d4b075d7bef44f0cc317b0ebd8a750adfe3'}
L=40
SCALE=np.array([110,90,60,50,42,38,35,33,32,30,29,27,25,25,23,22,20,20,19,18],dtype='f4')
ARMS=('renewal','raw','clock','shuffled')
def audio(folder,name):
    p=folder/name
    check(file(p)==PINS[name],name)
    with np.load(p,allow_pickle=False) as z:
        check(len(z.files)==288,'size')
        rows=[z['row_%06d'%i] for i in range(288)]
    check(all(v.ndim==2 and v.shape[1]==20 and np.isfinite(v).all() for v in rows),'shape')
    return rows
def sample(x):
    x=x.astype('f4')
    idx=np.where(x[:,0]>x[:,0].min()+.16*np.ptp(x[:,0]))[0]
    check(len(idx)>=8,'short utterance')
    a=x[idx[0]:idx[-1]+1].copy()
    a[:,0]-=np.median(a[:,0])
    a=(a/SCALE).clip(-3,3)
    return a
def unit(a):
    return a/(np.sqrt((a*a).sum(-1,keepdims=True))+np.float32(.001))
def pool(a):
    # Area average at an absolute 5-frame period on both boundaries, or 40 relative bins.
    n=len(a)
    cuts=np.linspace(0,n,L+1).astype(int)
    rel=np.stack([a[i:max(i+1,j)].mean(0) for i,j in zip(cuts,cuts[1:])])
    fixed=np.minimum(np.arange(60),n-1)
    front=a[fixed].reshape(12,5,-1).mean(1)
    tail=a[n-1-fixed].reshape(12,5,-1).mean(1)
    return np.concatenate((rel,front,tail),axis=0)
def embed(rows):
    trimmed=[sample(x) for x in rows]
    lengths=np.array([len(a) for a in trimmed])
    T=int(max(lengths))
    mat=np.zeros((len(rows),T,20),dtype='f4')
    for i,x in enumerate(trimmed):mat[i,:len(x)]=x
    # Direct, opposing drives on the 20 MFCCs. Common initial state.
    b=r=np.full((len(rows),40),.5,dtype='f4')
    contrast=np.empty_like(mat)
    for i in range(T):
        x=mat[:,i]
        b,r=step(b,r,np.float32(.825)+np.concatenate((x,-x),axis=-1))
        contrast[:,i]=r[:,20:]-r[:,:20]
    raw=unit(np.stack([pool(t)for t in trimmed]))
    renewal=unit(np.stack([pool(contrast[i,:n])for i,n in enumerate(lengths)]))
    return lengths,raw,renewal

def distance(x,bank,a,bs):
    # Grid alignment, meeting endpoints, with a fixed eight-slot band.
    sim=(bank[:,:L]@x[:L].T)
    prev=np.full((L+1,len(bank)),np.inf,dtype='f4');prev[0]=0
    for i in range(1,L+1):
        row=np.full_like(prev,np.inf)
        for j in range(max(1,i-8),min(L,i+8)+1):
            row[j]=(1-sim[:,i-1,j-1])+np.minimum(
                 prev[j-1],np.minimum(prev[j],row[j-1])+.12)
        prev=row
    edge=1-(bank[:,L:]*x[None,L:]).sum(-1).mean(1)
    return prev[L]/L+.55*edge+.14*np.abs(np.log(a/bs))
def choose(values):
    check(np.isfinite(values).all(),'nonfinite')
    return int(np.argmin(values))

def ranks(source,target,loo=False):
    n,raw,h=source
    nt,yt,ht=target
    winners={arm:[] for arm in ARMS}
    for j,(duration,x,y) in enumerate(zip(nt,yt,ht,strict=True)):
        pair={'renewal':distance(y,h,duration,n),'raw':distance(x,raw,duration,n),
              'clock':np.abs(np.log(duration/n))}
        for arm,v in pair.items():
            if loo:v[j]=1e9
            winners[arm].append(choose(v))
    winners['shuffled']=[(v+1)%len(n) for v in winners['renewal']]
    return winners
def tag_for(templates,questions,engine):
    check(file(questions)==PINS['train_questions.jsonl'],'templates')
    model=Roles(templates,(HERE/'film_routes.txt').read_text(),HERE/'weights'/'mq_synapse.json')
    codes=[None]+sorted(set(model.exact.values()))
    bank=mm.Parent({},engine)
    topics=[]
    programs=[]
    for i,line in enumerate(questions.read_bytes().splitlines(),1):
        subject,template=project(json.loads(line))
        path=model.exact[template]
        slot(bank,(key(i),'P123'),codes.index(path))
        topics.append(subject)
        programs.append(path)
    labels=[codes[number(bank.get((key(j+1),'P123')))] for j in range(len(topics))]
    check(labels==programs and len(labels)==288,'readback')
    return topics,labels,bank.fingerprint()
def encode(items,dest):
    with dest.open('xb') as f:
        for s in items:f.write((json.dumps(s,ensure_ascii=False,separators=(',',':'))+'\n').encode())
    return file(dest)
def main(d,layout,out,smoke):
    start=time.monotonic()
    check(body()[0]=='755e84ff50a49a58d370d2e0de679135182941cb1024a0a20aa8f509e541a7c4','prior')
    engine=mm.CarryNative()
    topics,labels,identity=tag_for(read(layout,'vanilla_train_templates.txt'),d/'train_questions.jsonl',engine)
    bank=embed(audio(d,'train.npz'))
    hashes=[hashlib.sha256(a.tobytes()).hexdigest() for a in bank]
    if smoke:
        w=ranks(bank,bank,True)
        return dict(program=file(Path(__file__)),armed=identity,prototypes=hashes,
            n=288,topics=len(set(topics)),relations=len(set(labels)),
            loo={k:sum(labels[j]==labels[i] for i,j in enumerate(v)) for k,v in w.items()},
            seconds=time.monotonic()-start)
    out.mkdir(mode=0o700)
    trials=ranks(bank,embed(audio(d,'test.npz')))
    graph=Cinema(read(layout,'kb.txt'),engine)
    arms={}
    for arm,order in trials.items():
        codes=[labels[v] for v in order]
        replies=[graph.read(topics[v],labels[v]) for v in order]
        arms[arm]=dict(paths=encode(codes,out/(arm+'_relations.jsonl')),
                       guesses=encode(replies,out/(arm+'_answers.jsonl')),
                       unique_examples=len(set(order)),empty=sum(not x for x in replies))
    info=dict(program=file(Path(__file__)),n=288,engine_calls=engine.calls,graph=graph.info,
         inputs=PINS,armed=identity,prototypes=hashes,outputs=arms,gpu=False,seconds=time.monotonic()-start)
    return dict(capture=info,seal=dump(out/'receipt.json',info))
if __name__=='__main__':
    d,layout,out=sys.argv[1:]
    print(json.dumps(main(Path(d),Path(layout),Path(out),out=='--smoke'),sort_keys=True,indent=1))
