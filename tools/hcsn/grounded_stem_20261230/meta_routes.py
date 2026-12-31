"""One checkpoint, streamed HIA query, cold typed lookup, separate read/undo paths."""
from pathlib import Path
from hashlib import sha256
import numpy as np
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_physical import SOURCE,h,need,event_checks,counter,bits
from meta_hybrid import base,program
from meta_ready import add_ready
from meta_scope import scoped
from meta_routes_vm import bind,control,wire,U
from joint_fields import load_vm,unpack77,encode,emit77

def packet(cell,ids,call):
    words=np.array([wire(i) for i in ids])
    raw=(words[:,:,None]>>np.arange(5))&1
    x=np.zeros((len(words),4,32),dtype='f4')
    x[:,:,:5]=(2*raw-1)/np.sqrt(5)
    output=[]
    for j in range(0,len(x),64):
        z=h.m.dense_history(cell.w,cell.cfg,x[j:j+64])
        def head(k):
            return z@cell.w['heads.'+k+'.weight'].T+cell.w['heads.'+k+'.bias']
        output.append(np.concatenate((head('MEM'),head('PRED')[:,:,:2]),2))
    y=np.concatenate(output)
    need(np.all(np.abs(y)<4),'range')
    frame=np.rint(y.astype(float)*U).astype(np.int64)+4*U
    names=[]
    for row in frame:
        call(row[:3].ravel().tolist(),True)
        names.append(call(row[1:].ravel().tolist()))
    need(names==ids,'Q20')
    return names,sha256(frame.astype('<i8').tobytes()).hexdigest()

def update(bank,before,after):
    index=np.nonzero(before!=after)
    changes=[(int(i),int(j),int(before[i,j]),int(after[i,j])) for i,j in zip(*index,strict=True)]
    return scoped(bank,changes)[1]

def run(root,final,typed,plan):
    np.seterr(over='raise',invalid='raise')
    parent,trace,old,ref=base(root,final)
    stem,_=program(parent)
    add_ready(stem)
    pin=stem.digest()
    x=np.fromfile(typed,dtype=np.int8)
    need(sha256(x).hexdigest()==plan['typed'],'typed')
    expected=unpack77(x)
    refdata=old.copy()
    refdata[:,2:29]=encode(expected)
    prior=h.fork(stem)
    undo_all=update(prior,old,refdata)
    checkpoint=prior.digest()
    got,err,z=h.read(prior)
    need(np.array_equal(got,refdata) and prior.actions()==trace['act'],'typed insertion')
    patch=expected.copy()
    for i,k,was,now in plan['edits']:
        need(patch[i-1,k]==was and np.all(patch[i-1]==0),'fresh city')
        patch[i-1,k]=now
    target=refdata.copy()
    target[:,2:29]=encode(patch)
    changed=target!=refdata
    child=h.fork(prior)
    undo_links=update(child,refdata,target)
    new=child.digest()
    read,e,lat=h.read(child)
    need(np.array_equal(read,target) and child.actions()==trace['act'],'joint')
    outside=bits(lat[:,:2],ref[:,:2])+bits(lat[:,29:],ref[:,29:])
    need(outside==0,'other rows')
    probe=event_checks(read)
    need(trace['events']==probe,'draft')
    slices={k:slice(a,a+96) for k,(a,_) in trace['lanes'].items()}
    logits=counter({'meta':read},slices)
    for k in slices:
        q=trace['rounds'][3 if k.startswith('jp') else 5]['results'][k]['q']
        need(logits['q32']['meta_'+k]==q,'prior edit')
    call,log=bind()
    control(call)
    synthetic=dict(log)
    allids,frame=packet(child,list(range(1,1018)),call)
    ids,words=packet(child,plan['ids'],call)
    present=log['good']
    need(present==1017*2+len(ids),'count')
    lookup,report=load_vm(SOURCE.root)
    # Each source address provided by the head stream must match the stored row tag.
    decoded=np.array([lookup(i,read[i-1,2:29].tolist()) for i in allids])
    need(np.array_equal(decoded,patch),'edges')
    need(sha256(emit77(decoded)).hexdigest()==plan['out'],'inverse')
    slots={int(k):v for k,v in plan['reverse'].items()}
    def value(i,t):
        kind,code=slots[i]
        need(kind==t,'type')
        return code
    def rows(source):
        items=[]
        misses=[]
        for name,i in zip(plan['cities'],ids,strict=True):
            country=lookup(i,source[i-1,2:29].tolist())[1]
            if country==0:
                misses.append(name)
                continue
            row=lookup(country,source[country-1,2:29].tolist())
            items.append([name,value(country,'country'),value(row[2],'region'),value(row[3],'money')])
        digest=sha256(''.join(','.join(v)+'\n' for v in items).encode('ascii')).hexdigest()
        return items,misses,digest
    before,missing,raw0=rows(got)
    after,blocked,raw1=rows(read)
    need(len(before)==23 and len(after)==26 and not blocked,'sheet')
    need(raw0==h.frozen('district_pc.json')['body'],'old')
    need(missing==['Pretoria','Cape Town','Bloemfontein'],'failures')
    need(all(v[1:]==['ZA','AF','ZAR'] for v in after if v[0] in missing),'new')
    lookup(ids[1],read[ids[0]-1,2:29].tolist(),True)
    # Revoke first the 3 local links, then the entire typed view. Preserve the temporal branch.
    scoped(child,undo_links)
    need(child.digest()==checkpoint and prior.digest()==checkpoint,'revoke')
    scoped(child,undo_all)
    need(child.digest()==pin and stem.digest()==pin,'parent')
    need(parent.digest()==trace['rounds'][-1]['final'],'ancestry')
    SOURCE.check()
    summary=dict(parent=pin,typed=checkpoint,full=new,control=synthetic,wire=log,read=report,
        frame=frame,cities=words,changed=int(changed.sum()),delta_f32=bits(z,lat),outside=outside,
        old_count=len(before),new_count=len(after),recovered=missing,old_digest=raw0,new_digest=raw1,
        forecasts=512,error=[err,e],draft=probe,undo=True,actions=0)
    return summary,dict(queries=len(ids),rows=after,rejected=[],source=new)

if __name__=='__main__':
    summary,card=run(*map(Path,sys.argv[1:4]),json.load(sys.stdin))
    with Path(sys.argv[4]).open('x') as f:
        print(json.dumps(card,sort_keys=True),file=f)
    print(json.dumps(summary,sort_keys=True))
