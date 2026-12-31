"""Replay five-symbol packets through full HCSN histories, HIA and typed relation reads."""
from pathlib import Path
import sys,json,itertools
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from packet_vm import compile_decoder,U,T,need
from meta_routes import base,program,add_ready,update,unpack77,encode,h,SOURCE,load_vm

def assemble(root,final,typed,plan):
    parent,z,raw,ref=base(root,final)
    child,_=program(parent)
    add_ready(child)
    pin=h.frozen('meta_routes.json')
    need(child.digest()==pin['parent'],'template')
    values=np.fromfile(typed,dtype='i1')
    need(sha256(values).hexdigest()==plan['typed'],'typed digest')
    table=unpack77(values)
    target=raw.copy()
    target[:,2:29]=encode(table)
    update(child,raw,target)
    need(child.digest()==pin['typed'],'base')
    for i,k,old,new in plan['edits']:
        need(table[i-1,k]==old,'before')
        table[i-1,k]=new
    out=target.copy()
    out[:,2:29]=encode(table)
    update(child,target,out)
    need(child.digest()==pin['full'] and child.actions()==z['act'],'checkpoint')
    got,err,latent=h.read(child)
    need(np.array_equal(got,out),'receipt')
    return child,got,table,z,latent

def wire(i):
    a,b=i%32,i//32
    t=lambda v:((v&15)*2)^((v>>4)*5)
    return [a,b,a^b,a^t(b),a^t(t(b))]

def observe(child,words):
    w=np.array(words)
    b=(w[:,:,None]>>np.arange(5))&1
    x=np.zeros((*w.shape,32),dtype='f4')
    x[:,:,:5]=(2*b-1)/np.sqrt(5)
    out=[]
    batch=max(1,384//w.shape[1])
    for j in range(0,len(w),batch):
        z=h.m.dense_history(child.w,child.cfg,x[j:j+batch])
        def head(k):
            return z@child.w['heads.'+k+'.weight'].T+child.w['heads.'+k+'.bias']
        out.append(np.concatenate([head('MEM'),head('PRED')[:,:,:2]],axis=2))
    raw=np.concatenate(out)
    need(np.all(abs(raw)<4),'range')
    q=np.rint(raw.astype(float)*U).astype(np.int64)
    margin=int(np.min(q[:,1:,:5]*(2*b[:,:-1]-1)))
    need(margin>=T and np.all(q[:,1:,5]>0) and np.all(q[:,0,5]<0),'history')
    return q+4*U,dict(minimum=margin,items=int(w.size),delayed=int(w.size-len(w)),
         ready_min=int(q[:,1:,5].min()),cold_max=int(q[:,0,5].max()),
         sha=sha256(q.astype('<i8').tobytes()).hexdigest())

def run(root,final,typed,plan):
    np.seterr(over='raise',invalid='raise')
    child,got,table,trace,latent=assemble(root,final,typed,plan)
    call,log=compile_decoder()
    read,reads=load_vm(SOURCE.root)
    packets=[]
    expect=[]
    pairs=list(itertools.combinations(range(5),2))
    singles=set()
    doubles=set()
    for i in range(1,1018):
        normal=wire(i)
        one=normal[:]
        a,e=(i-1)%5,(i-1)//5%31+1
        one[a]^=e
        singles.add((a,e))
        two=normal[:]
        j,k=pairs[i%10]
        two[j]^=1+(13*i)%31
        two[k]^=1+(19*i+i//310)%31
        doubles.add((j,k))
        packets.extend([normal+[31],one+[31],two+[31]])
        expect.extend([(i,0),(i,1),None])
    # Explicitly demonstrate that 3 errors can select a different valid address.
    counter=h.frozen('packet_distance.json')['limits']['threeSubstitutions']
    packets.append(counter['received']+[31])
    expect.append((counter['to']['address'],1))
    data,stats=observe(child,packets)
    need(len(singles)==155 and len(doubles)==10,'coverage')
    for j,(row,want) in enumerate(zip(data,expect,strict=True)):
        if j<30:
            need(call(row[:5].ravel().tolist()) is None,'readiness')
        result=call(row[1:].ravel().tolist())
        need(result==want,'mismatch')
        if result is not None and j<len(expect)-1:
            i=result[0]
            if j%3==1:
                need(np.array_equal(read(i,got[i-1,2:29].tolist()),table[i-1]),'repaired address')
    need(counter['from']!=expect[-1][0],'negative')
    # One continuous city stream. There are no resets or flushes between its 26 frames.
    stream=[]
    for j,i in enumerate(plan['ids']):
        v=wire(i)
        v[j%5]^=(j%31)+1
        stream.extend(v)
    cities,s=observe(child,[stream+[31]])
    ids=[call(w.ravel().tolist()) for w in cities[:,1:].reshape(-1,5,6)]
    need(ids==[(i,1) for i in plan['ids']],'aligned cities')
    rows=[]
    for name,(i,_) in zip(plan['cities'],ids,strict=True):
        a=read(i,got[i-1,2:29].tolist())[1]
        b=read(a,got[a-1,2:29].tolist())
        rows.append([name]+[plan['reverse'][str(v)][1] for v in (a,b[2],b[3])])
    raw=sha256(''.join(','.join(r)+'\n' for r in rows).encode('ascii')).hexdigest()
    src=h.frozen('meta_routes.json')
    need(src['new_digest']==raw and child.digest()==src['full'],'identity')
    SOURCE.check()
    return dict(checkpoint=src['full'],body=raw,vm=log,lookup=reads,batch=stats,continuous=s,
         single_types=len(singles),pairs=len(doubles),wrong_address_at_three=expect[-1][0],
         normal=1017,repaired=1017,blocked=1017,cold_rejections=30,cities=len(ids),effects=0)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:]),json.load(sys.stdin)),sort_keys=True))
