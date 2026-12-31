"""Assemble one 0.1B copy with five domain planes, a relation field and legacy cells."""
from hashlib import sha256
from pathlib import Path
import json,sys
import numpy as np
from tools.hcsn.grounded_stem_20261230 import hia_child as h
import late_optic as late
import progress_physical as prog
import dogo_physical as dog
import dogo_native as native
import joint_fields as j

def digest(a):
    return sha256(a.tobytes()).hexdigest()

def readcounts(rows):
    h.need(rows.shape==(96,5) and np.all((rows>=0)&(rows<=12)),'digit')
    return (rows@np.array([13**i for i in range(5)],np.int64)).tolist()

def run(root,vm,field,dest):
    read,log=j.load_vm(vm)
    x=np.fromfile(field,dtype=np.int8)
    h.need(digest(x)==h.frozen('knowledge_physical.json')['source'],'relation source')
    y=j.unpack77(x)
    packed=j.encode(y)
    source=h.frozen('dogo_first.json')
    base,protected,hidden,act=prog.restore(root)
    prior=base.digest()
    del base
    blank=np.c_[np.zeros((1017,32),np.int64),protected]
    bank=h.m.Bank(root,h.SCALE,blank)
    h.need(bank.out.indices(1024)==(2,1017,1),'partition')
    parent=bank.digest()
    child=h.fork(bank)
    rows=child.writable
    slices={k:slice(176+96*i,272+96*i) for i,k in enumerate(sorted(source))}
    h.need(len(slices)==5,'scope')
    for k,s in slices.items():
        rows[s,27:32]=dog.installable(source[k]['train']['state']['position'])[1]
    rows[:,:27]=packed
    full=child.digest()
    got,e,latent=h.read(child)
    h.need(np.array_equal(got[:,32:],protected) and child.actions()==act,'protected')
    h.need(late.bits(hidden[:,34:],latent[:,34:])==0,'protected F32')
    h.need(np.array_equal(got[:,:27],packed),'digits')
    out=dict(numpy=np.__version__,donor=prior,blank=parent,full=full,layers=child.cfg.layers,
             shape=list(got.shape),error=e,act=act,protected=int(protected.size),vm=log,
             knowledge_writes=int(np.count_nonzero(packed)),progress_writes=int(np.count_nonzero(rows[:,27:32])),
             old_drift=0,free_drift=late.bits(hidden[:,:2],latent[:,:2]),audit=j.audit(),device_actions=0)
    # HIA graph gets only measured row and expected address.
    restored=np.array([read(i,r.tolist()) for i,r in enumerate(got[:,:27],1)],np.int64)
    h.need(np.array_equal(restored,y),'VM')
    raw=j.emit77(restored)
    h.need(digest(raw)==digest(x),'inverse')
    out['read']=digest(raw)
    j.controls(read,got[:,:27])
    ids=[int(i) for i in restored[:,1] if 1<=i<=1017]
    second,eb=child.decode(np.array(ids)-1)
    hops=[read(i,r[:27].tolist())[2:5] for i,r in zip(ids,second,strict=True)]
    join=sha256(json.dumps([ids,hops],separators=(',',':')).encode()).hexdigest()
    h.need(join==h.frozen('knowledge_physical.json')['two_hops']['digest'],'second hop')
    out['revisits']=dict(count=len(ids),digest=join,error=eb)
    data=dict(donor=got[160:176,32:44].tolist(),
              siblings={k:dict(counts=readcounts(got[s,27:32])) for k,s in slices.items()})
    past=h.frozen('dogo_physical.json')
    for k,row in data['siblings'].items():
        h.need(row['counts']==past['siblings'][k]['counts'],'progress')
    compiled=native.exercise(vm.resolve(),data)
    h.need(compiled==h.frozen('dogo_native.json'),'HIA predictions')
    out['progress']=compiled
    optic=got[144:160,44:55].T
    h.need(optic.tolist()==late.source()['opt'],'optical')
    out['optic_hash']=digest(optic.astype('<i8'))
    # Edit just one feedback lineage and test isolation in the same tensor.
    name='media'
    edit=h.fork(child)
    past_v=np.array(source[name]['train']['state']['position'],np.int64)
    feedback=np.array(h.frozen('dogo_scores.json')['domains'][name]['by'],np.int64)
    new=dog.installable(past_v//2+feedback)[1]
    tile=edit.writable[slices[name],27:32]
    touched=tile!=new
    before=tile.copy()
    tile[touched]=new[touched]
    changed=edit.digest()
    nxt,ea,a=h.read(edit)
    expected=got.copy()
    expected[slices[name],27:32]=new
    h.need(np.array_equal(expected,nxt) and edit.actions()==act,'coexistence')
    sub=nxt[slices[name],27:32].ravel().tolist()
    digit=sha256(json.dumps(sub,separators=(',',':')).encode()).hexdigest()
    window=h.frozen('progress_first.json')[name]['outcomes'][0]['arms']['half']
    h.need(digit==window['physicalDigits'] and touched.sum()==window['changed'],'window')
    out['edit']=dict(name=name,full=changed,error=ea,digits=digit,changes=int(touched.sum()),
         external_drift=late.bits(latent[:,34:],a[:,34:])+late.bits(latent[:,2:29],a[:,2:29]),
         same_rows_other_events=late.bits(np.delete(latent[:,29:34],slices[name],axis=0),
                                         np.delete(a[:,29:34],slices[name],axis=0)))
    tile[:]=before
    h.need(edit.digest()==full and child.digest()==full,'edit rollback')
    tile[touched]=new[touched]
    h.need(edit.digest()==changed and child.digest()==full,'edit redo')
    rows[:,:32]=0
    h.need(child.digest()==parent and bank.digest()==parent and edit.digest()==changed,'child rollback')
    rows[:,:32]=got[:,:32]
    h.need(child.digest()==full and bank.digest()==parent,'child redo')
    with dest.open('xb') as f:
        f.write(raw.tobytes())
    return out

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
