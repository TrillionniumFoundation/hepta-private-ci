"""Frozen, paired role-and-subject proposal with no evaluation rows as class keys."""
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import numpy as np
import sys,json,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from film_fourth import SNAPSHOT,TRAIN,CACHE,apply_extra,geometry,exact_domain,proposals
from film_enroll import roles,BASE,N,views,raw,arrays,MODES
from film_guard598 import pick,assignment,load,OMIT,measure
from ctx598_native import weight,Min,INF,S
from film_ear import mm,Cinema,read,check,file,dump,encode
def patched(op,data,bits,live,seq,bank,key,omit):
    E,D=geometry(data,'raw'if key=='spanraw'else'mixed',seq,omit)
    check(not any(bank[key]['bias']),'sparse only')
    apply_extra(D,data['ids'],bank[key]['extra'])
    W=weight(bits,np.zeros(N,dtype='<i8'),np.ones(N,dtype=bool))
    p=pick(op,E,D,live,W,True,True)
    j=p['who']
    i=np.arange(len(j))
    # Identity of an output is the pair (graph entity, program bit).
    # Duplicated templates or context columns for the same output do not compete.
    best=bits[p['role']]
    legal=(bits.astype('<i8')[None,None,:]&live[:,:,None])!=0
    other=(best[:,None,None]!=bits[None,None,:])|(np.arange(16)[None,:,None]!=j[:,None,None])
    allowed=legal & (D<OMIT)
    total=D+E[:,:,None]
    allbest=np.where(allowed,total,INF).min((1,2))
    changed=np.where(allowed&other,total,INF).min((1,2))
    found=allbest<INF
    check(np.array_equal(p['cost'][found],allbest[found]),'best score')
    check((total[i,j,p['role']][found]==allbest[found]).all(),'selected score')
    check((changed>=allbest).all() and (~found).sum()==p['fallback'],'runner-up')
    p['relative']=[min(F(1),F(int(b)-int(a),max(int(a),S//4)))if hit else F(0)
          for a,b,hit in zip(allbest,changed,found)]
    p['found']=found
    p['bits']=best
    return p
def paired(op,data,bits,live,seq,bank,omit=False):
    check((np.diff(np.sort(data['ids'],axis=1),axis=1)>0).all(),'unique identities')
    a,b=[patched(op,data,bits,live,seq,bank,k,omit)for k in ('spanlocal','spanraw')]
    agree=(a['who']==b['who'])&(a['bits']==b['bits'])&a['found']&b['found']
    scores=[(int(x),min(u,v),u) for x,u,v in zip(agree,a['relative'],b['relative'])]
    return a,scores
def partition(scores):
    n=len(scores)
    # Unique row index breaks ties only. No official row numbers.
    perm=sorted(range(n),key=lambda i:scores[i],reverse=True)
    groups=np.empty(n,dtype='i4')
    for j,i in enumerate(perm):
        groups[i]=sum(8*j>=n*k for k in (4,6,7))
    return groups
def assert_bank(p,graph,tag):
    check(file(p)==SNAPSHOT,'weights')
    d=json.loads(p.read_bytes())
    check(d['graph']==graph.start and d['train']==CACHE and d['table']==tag,'binding')
    return d['patches']
def train(folder,proj,dictionary,cache,ctx,patch):
    t=time.monotonic()
    names,labels,_,truth,allowed,tag=roles(folder,proj,dictionary)
    q=load(cache,CACHE)
    graph=Cinema(read(proj,'kb.txt'),mm.CarryNative())
    bank=assert_bank(patch,graph,tag)
    bits,links=exact_domain(graph,labels,names,q['ids'],allowed)
    seq=assignment()
    op=Min(ctx)
    selected,scores=paired(op,q,bits,links,seq,bank,True)
    groups=partition(scores)
    status=measure(selected,q,labels,truth,seq)
    stages=[]
    for i in range(4):
        ids=np.flatnonzero(groups==i)
        stages.append(dict(n=len(ids),counts=status[ids].sum(0).tolist(),
               agree=sum(scores[j][0]for j in ids)))
    check(status[:,2].sum()==316 and graph.bank.fingerprint()==graph.start,'control')
    return dict(source=file(Path(__file__)),training=CACHE,weights=SNAPSHOT,
                correct=status.sum(0).tolist(),cells=stages,elapsed=time.monotonic()-t)
if __name__=='__main__':print(json.dumps(train(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
