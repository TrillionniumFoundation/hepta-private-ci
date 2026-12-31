"""One dense post-ReDial bank, host-side decoders and reversible physical field edits."""
from pathlib import Path
from hashlib import sha256
from copy import copy
import base64,sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from feedback_bank import a,r,h,c,need
from compose_physical import SOURCE
import joinrun_bank as j
import feedback_bank as z
import pair_physical as d
import vision_physical as v
import qg_physical as typed
import qs_hia as sets
import bp_hia as packed
import bc_hia as lookup

def saved(name):
    return json.loads((HERE/name).read_bytes())

def reward(m,rows):
    prior=j.verifier.review((HERE/'joinrun_example.json').read_bytes(),
            '2a0c84eed3c67d4944b90f107a1b280a7563f1e990562a07c0fbe11e91c07773')
    task=saved('joinrun_reward_tasks.json')
    labels=j.jr.simulated(task,prior['review']['source'])
    need(j.digest(j.jr.key(labels)+b'\n')==prior['labels'],'feedback')
    step,_,log=j.live.build()
    empty,_=j.read(m,rows)
    need(not empty.any(),'clean start')
    head=empty.copy()
    for e in labels['events']:
        for k in (e['address']-1,1017+task['regions'].index(e['region'])):
            s,f=head[k].tolist()
            head[k]=step(s,f,int(e['reward']==1),int(s+f==0))
    child,n,err=j.edit(m,rows,empty,head)
    need(child.digest()==saved('joinrun_bank_learned.json')['child'] and n==21,'lineage')
    return child,head,log

def layout(m,b,groups):
    rw,_=j.select(m,groups,b['leak'])
    eye,_=v.rows_for(m,b,groups)
    gate,_=d.select(m,b,groups)
    qrows,_=typed.select(m,b,groups)
    taken=np.r_[a.ROW,r.ROWS,c.f.OUT,z.ROWS,rw,eye,gate,qrows]
    extra=np.setdiff1d(np.flatnonzero(~m.w[c.KEY].any(axis=1)),taken)
    gap=abs(np.vstack(groups).astype(float)@m.w['input_projection.weight'][extra].astype(float).T).min(axis=0)
    idx=np.flatnonzero(gap>2**-18)
    need(len(idx)>=48,'workspace')
    return rw,eye,gate,qrows,extra[idx[:48]],float(gap[idx[:48]].min()),len(idx)

def embed(m,rows,words):
    w=np.hstack(words)
    need(w.shape==(8,len(rows)) and w.dtype.kind in 'iu' and 0<=w.min() and w.max()<=15,'four bit')
    child=copy(m)
    child.w=dict(m.w)
    layer=child.w[c.KEY]=m.w[c.KEY].copy()
    layer[np.ix_(rows,c.COLS)]=w.T.astype('<f4')*(c.gain(m)/np.float32(64))
    layer.flags.writeable=False
    return child

def read(m,rows):
    x=c.keys()
    y=h.m.dense_history(m.w,m.cfg,x[:,None])[:,0]
    val=(y[:,rows].astype(float)-x.astype(float)@m.w['input_projection.weight'][rows].astype(float).T)*64/r.UNIT
    near=np.rint(val)
    err=float(abs(near-val).max())
    need(err<.25 and near.min()>=0 and near.max()<16,'read error')
    return [w.tolist() for w in np.hsplit(near.astype('i8'),len(rows)//16)],err

def diff(m,t):
    return int(np.count_nonzero(m.w[c.KEY].view('<u4')!=t.w[c.KEY].view('<u4')))

def capsule(base,child):
    offset=0
    blocks=[]
    pieces=[]
    allowed={c.KEY,'blocks.0.gate.weight','blocks.0.gate.bias','blocks.0.drive.bias'}
    for spec in base.prog.specs:
        name=spec.name
        count=int(np.prod(spec.shape))
        if base.w[name] is not child.w[name]:
            need(name in allowed,'unexpected tensor')
            old=base.w[name].view('<u4').ravel()
            new=child.w[name].view('<u4').ravel()
            idx=np.flatnonzero(old!=new)
            shape=base.w[name].shape
            y=np.unravel_index(idx,shape)
            if name==c.KEY:
                need(np.isin(y[1],c.COLS).all(),'output columns')
            else:
                need(np.isin(y[0],c.COLS).all(),'selector rows')
            changes=np.column_stack((offset+idx,old[idx],new[idx])).astype('<u4')
            blocks.append(dict(tensor=name,offset=offset,elements=count,entries=len(idx)))
            pieces.append(changes.tobytes())
        offset+=count
    need({q['tensor'] for q in blocks}==allowed and offset==100824092,'layout')
    sig=b''.join(pieces)
    return dict(origin=base.digest(),child=child.digest(),entries=len(sig)//12,blocks=blocks,
                changes=base64.b64encode(sig).decode('ascii'),sha256=sha256(sig).hexdigest())

def run(path,trial,qdir):
    base,act=r.bind(path)
    mother,pages,groups,b=a.prepare(base)
    z.check_rows(mother,groups,b)
    protected=c.digest(base,groups)
    rw,eye,gate,qr,rows,gap,capacity=layout(mother,b,groups)
    learned,field=j.attach(mother,HERE/'feedback_sv_cpu.json')
    received,head,updates=reward(learned,rw)
    mixed=d.write(v.write(received,eye,[v.I,v.T]),gate,3,True)
    shared,qdata,qerr,qn=typed.install(mixed,qr,typed.q.payload(),typed.q.payload('query'))
    need(qn==148,'two fields')
    wide=embed(shared,rows,[lookup.payload(k) for k in ('taxonomy','order','sets')])
    thin=embed(shared,rows[:16],[packed.payload()])
    zero=[[0]*16 for _ in range(8)]
    def confirm(m):
        need(c.digest(m,groups)==protected and m.actions()==act,'protected')
        nav,e0=a.read(m)
        f,e1=z.read(m)
        w,e2=j.read(m,rw)
        s,k,e3=d.read(m,gate)
        votes,e4=v.read(m,eye)
        q,e5=read(m,qr)
        need(nav==pages and np.array_equal(f,field) and np.array_equal(w,head) and
             s==3 and k==d.CHOICES[s] and votes==[v.I,v.T] and q==qdata,'drift')
        values,e6=read(m,rows)
        need(embed(m,rows,[zero]*3).digest()==shared.digest(),'undo')
        return values,dict(digest=m.digest(),net_output=diff(base,m),edits=diff(shared,m),
                           errors=[e0,e1,e2,e3,e4,e5,e6])
    (t,o,l),wstat=confirm(wide)
    (p,lo,hi),pstat=confirm(thin)
    need(lo==hi==zero,'overrun')
    bc=lookup.verify(trial,saved('bc_seal.json')['prediction'],taxonomy=t,order=o,sets=l)
    qs=sets.verify(weights=l)
    bp=packed.verify(weights=p,path=trial)
    need(np.array(bc['calls']).sum(axis=0).tolist()==bp['private_calls'],'same traces')
    q=read(thin,qr)[0]
    typed_trace=typed.q.verify(qdir/'qg_trial2',saved('qg_panel2.json')['prediction'],
                                weights=q[0],selectors=q[1])
    need(base.digest()==r.PIN,'base')
    SOURCE.check()
    return dict(patch=capsule(base,thin),base=r.PIN,shared=shared.digest(),mother=mother.digest(),
          protected=protected,requests=sum(map(len,groups)),actions=act['count'],prior=received.digest(),
          updates=updates,wide=wstat,compact=pstat,free_eligible=capacity,rows=rows.tolist(),gap=gap,
          qrows=qr.tolist(),typed=typed_trace,bc=bc,bp=bp,qs=qs,devices=0,promoted=False)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
