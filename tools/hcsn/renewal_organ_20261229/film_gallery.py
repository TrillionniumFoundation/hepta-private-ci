"""Candidate retrieval and time alignment. Test labels are never read."""
from pathlib import Path
from hashlib import sha256
import sys,json,time
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_seek import Search,prepare,frames,response,check,file
from film_ear import audio,project
from film_graph import REL
from film_predict import read
def gallery(root):
    import zipfile,io
    archive,dictionary=root
    check(file(dictionary)=='9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661','entity dictionary')
    check(file(archive)=='c8d5cd7924ed80208be621d8b27f8c1c90d01ec43525c2a5dea3d22f3a16f0fc','gallery')
    raw=dictionary.read_text().splitlines()
    names=[]
    for i,line in enumerate(raw):
        n,label=line.split('\t')
        check(n==str(i) and label,'dict')
        names.append(label)
    check(len(names)==len(set(names))==43234,'size')
    bank=[None]*len(names)
    with zipfile.ZipFile(archive) as z:
        check(len(z.infolist())==len(bank),'cardinality')
        for entry in z.infolist():
            check(entry.filename.endswith('.npy') and entry.file_size<1000000,'entry')
            idx=int(entry.filename[:-4].split('-')[-1])
            check(0<=idx<len(bank) and bank[idx] is None,'entity identifier')
            x=np.load(io.BytesIO(z.read(entry)),allow_pickle=False)
            check(x.dtype.kind=='f' and x.ndim==2 and x.shape[1]==20 and
                  0<len(x)<=4096 and np.isfinite(x).all(),'record')
            bank[idx]=x
    return names,bank
def topics(folder,names):
    raw=(folder/'train_questions.jsonl').read_bytes()
    check(sha256(raw).hexdigest()=='618b143fcc651426bab082fd783d2bf8320b5d8067c60fe20c1d6987253485f0','train')
    ids={s:i for i,s in enumerate(names)}
    return np.array([ids[project(json.loads(q))[0]] for q in raw.splitlines()],dtype='i4')
def domain(folder,names):
    pos={s:i for i,s in enumerate(names)}
    adj=[set() for _ in names]
    for line in read(folder,'kb.txt'):
        a,r,b=line.split('|')
        adj[pos[a]].add(REL[r])
        adj[pos[b]].add(REL[r].lower())
    check(all(adj),'alignment')
    return adj
def candidates(kernel,questions,bank,k=160):
    # First pass uses four-frame blocks. Penalize accidental matches to short names.
    d,a,b=kernel.score(frames(questions,4),frames(bank,4),.14)
    n=np.array([len(x) for x in bank],dtype='f4')
    score=d+np.float32(.56)/np.sqrt(n)
    choice=np.argsort(score,axis=1,kind='stable')[:,:k]
    # Rerank only those full-dictionary proposals with every individual frame.
    s,t,u=kernel.score(frames(questions,1),frames(bank,1),.16,choice)
    return dict(ids=choice.astype('i4'),coarse=np.take_along_axis(d,choice,axis=1),
                lengths=n[choice],score=s,start=t,end=u)
def stats(q,correct):
    c=q['ids']
    a=correct[:,None]==c
    def rank(score):
        order=np.argsort(score,kind='stable')
        same=np.take_along_axis(a,order,axis=1)
        return [int(same[:,:n].sum()) for n in (1,3,10,50,160)]
    out={'coarse':[int(a[:,:n].sum()) for n in (1,3,10,50,160)],'selected':{}}
    for penalty in (0,.25,.5,.75,1.,1.5,2.,3.):
        score=q['score']+np.float32(penalty)/np.sqrt(q['lengths'])
        out['selected'][str(penalty)]=rank(score)
    return out
def train(gal,folder,dest,mode):
    t=time.monotonic()
    names,voice=gallery(gal)
    questions=audio(folder,'train.npz')
    match=topics(folder,names)
    bank=[prepare(x) for x in voice]
    q=[prepare(x) for x in questions]
    tick=time.monotonic()
    kernel=Search()
    if mode=='theta':
        from theta20_native import Native
        kernel_filter=Native(Path(sys.argv[6]))
        bank=kernel_filter.encode(bank)
        q=kernel_filter.encode(q)
    elif mode=='renewal':
        bank=response(bank)
        q=response(q)
    else:check(mode=='raw','mode')
    seek=time.monotonic()
    r=candidates(kernel,q,bank)
    ref=kernel.score(frames(q,1),frames(bank,1),.16,match[:,None])
    with dest.open('xb') as stream:
        np.savez(stream,**r,truth=match,located=np.column_stack([x[:,0] for x in ref]))
    return dict(mode=mode,source=file(Path(__file__)),kernel=file(kernel.source),
         n=len(q),gallery=len(bank),clip_lengths=np.percentile([len(x) for x in bank],[0,5,50,95,100]).tolist(),
         development=stats(r,match),read_s=tick-t,encode_s=seek-tick,seek_s=time.monotonic()-seek,
         seconds=time.monotonic()-t,snapshot=file(dest))
if __name__=='__main__':
    print(json.dumps(train(tuple(map(Path,sys.argv[1:3])),*map(Path,sys.argv[3:5]),sys.argv[5]),sort_keys=True,indent=1))
