"""Verify full-depth readout isolation in the directly edited 0.1B bank."""
from pathlib import Path
import sys, json
import numpy as np
from tools.hcsn.grounded_stem_20261230 import hia_child as h,scale_visit_dense as dense

def source():
    receipt=h.frozen('receipt_physical.json')
    return dict(scope=h.frozen('scope_physical.json')['table'],
        book=h.frozen('booking_physical.json')['table'],
        reg=h.frozen('booking_reg_physical.json')['read']['table'],
        venue=h.frozen('venue_physical.json')['path'][-1]['read'],
        old=receipt['parent'],opt=receipt['edited']['read'],
        pin=receipt['edited']['full'],act=receipt['act'])

def parents(weights,frozen):
    data=h.roles()
    z=np.zeros((1017,960),np.int64)
    for name,(n,lo,hi) in h.PLANS.items():
        if name in data:
            z[:n,20+lo:20+hi]=data[name]
    z[:66,904:]=frozen['scope']
    z[66:83,5:20]=frozen['book']
    z[83:100,1:5]=frozen['reg']
    z[100:100+len(frozen['venue']),0]=frozen['venue']
    a=h.m.Bank(weights,h.SCALE,z)
    h.need(a.digest()==frozen['old'] and a.actions()==frozen['act'],'venue parent')
    opt=np.c_[np.zeros((1017,11),np.int64),z]
    opt[144:160,:11]=np.array(frozen['opt']).T
    b=h.m.Bank(weights,h.SCALE,opt)
    h.need(b.digest()==frozen['pin'] and b.actions()==frozen['act'],'optical child')
    return a,b

def bits(x,y):
    h.need(x.shape==y.shape and x.dtype==y.dtype==np.dtype('<f4'),'F32')
    return int(np.count_nonzero(x.view('<u4')!=y.view('<u4')))

def tap(parent,child,events,owner,support):
    w=parent.w
    shape=(*events.shape[:2],parent.cfg.width)
    hidden=events @ w['input_projection.weight'].T + w['input_projection.bias']
    z=hidden.reshape(-1,parent.cfg.width)
    z=z/np.sqrt((z*z).mean(axis=1,keepdims=True)+parent.cfg.rms_eps)
    def linear(name):
        key='blocks.0.'+name
        return z@w[key+'.weight'].T+w[key+'.bias']
    b=dense.r.flow(linear('drive').reshape(shape),linear('time').reshape(shape))
    phi=dense.r.sigmoid(linear('gate'))*(6*(b.reshape(z.shape)-.375))
    mat=child.w['blocks.0.out.weight']
    bias=child.w['blocks.0.out.bias']
    h.need(np.isfinite(phi).all(),'phi')
    part=mat[owner]
    h.need(np.count_nonzero(part)==np.count_nonzero(part[:,support]),'support')
    whole=(phi@mat.T+bias)[:,owner]
    rows=phi@part.T+bias[owner]
    small=phi[:,support]@part[:,support].T+bias[owner]
    out={}
    for name,field in [('whole',whole),('rows',rows),('small',small)]:
        y=hidden[:,:,owner].copy()
        y+=parent.cfg.effective_residual_scale*field.reshape(y.shape)
        out[name]=y
    return out

def probes(bank):
    act=h.m.act
    k=h.m.c.s.act_inputs()
    for n in range(0,1017,128):
        yield 'cold',bank.x[n:n+128,None],n
    for n in range(0,len(k),128):
        yield 'act',np.stack([act.event(r,x) for r,x in k[n:n+128]])[:,None],n
    yield 'pulse',dense.histories(),0
    i,j=np.indices((15,47))
    idx=(i*79+j*23+i*j*11)%1017
    idx[:5,:]=159-np.arange(5)[:,None]
    idx[5:10,:]=144+(i[5:10,:]+j[5:10,:])%16
    yield 'mixed',bank.x[idx],0

def measure(parent,child,owner,support,table):
    stats={}
    original=parent.digest()
    for mode,events,n in probes(parent):
        q=stats.setdefault(mode,dict(steps=0,outside=0,direct_drift=0,late_drift=0,
                owner=0,wide=0,rows=0,small=0,max_rows=0.,max_small=0.))
        p=dense.dense_history(parent.w,parent.cfg,events)
        c=dense.dense_history(child.w,child.cfg,events)
        a=tap(parent,child,events,owner,support)
        mask=np.ones(parent.cfg.width,dtype=bool)
        mask[owner]=False
        rec=p.copy()
        rec[:,:,owner]=a['whole']
        q['steps']+=p.shape[0]*p.shape[1]
        q['outside']+=int(p[:,:,mask].size)
        q['direct_drift']+=bits(c[:,:,mask],p[:,:,mask])
        q['late_drift']+=bits(rec[:,:,mask],p[:,:,mask])
        ref=c[:,:,owner]
        q['owner']+=int(ref.size)
        q['wide']+=bits(a['whole'],ref)
        for t in ('rows','small'):
            q[t]+=bits(a[t],ref)
            q['max_'+t]=max(q['max_'+t],float(abs(a[t]-ref).max()))
        if mode=='cold':
            for key,f in {**a,'direct':ref}.items():
                y=(f[:,0].astype(float)-child.initial[n:n+len(events),:f.shape[2]])/child.unit
                delta=abs(y-table[n:n+len(events)])
                q[key+'_error']=max(q.get(key+'_error',0.),float(delta.max()))
                q[key+'_wrong']=q.get(key+'_wrong',0)+int(np.count_nonzero(delta>=.25))
        if mode=='mixed' and owner.start==46:
            y=(a['small'][0,15].astype(float)-child.initial[159,:11])/child.unit
            q['repeat159']={'nearest':np.rint(y).astype(int).tolist(),
                    'margin_error':float(abs(y-np.rint(y)).max()),'table':table[159].tolist()}
    h.need(parent.digest()==original,'parent mutated')
    return stats

def run(weights,frozen):
    a,b=parents(weights,frozen)
    summary=measure(a,b,slice(46,57),slice(151,167),b.writable[:,:11])
    return dict(parent=a.digest(),child=b.digest(),numpy=np.__version__,stats=summary,
        act=b.actions()['count'],layers=b.cfg.layers,devices=0)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),source()),sort_keys=True))
