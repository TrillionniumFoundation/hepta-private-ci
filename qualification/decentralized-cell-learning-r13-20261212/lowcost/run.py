"""Actual serialized transfers for 20 paired strict folds. Timings are local CPU, not network."""
from protocol import *
import json,time,multiprocessing,os
BITS=(64,16,8)
FRAMES=list(OPS)+[-6]
def begin():
    global h
    h=d.native()
def digest(model,name):
    b=compare.serialize(model,name!='bp')
    return hashlib.sha256(b).hexdigest()
def direct_ref(reg,ids):
    # Independent batch recomputation on the remaining original rows.
    model=[]
    for i in range(4):
        rows=reg[groups(X[reg])==i]
        U=d.feat(X[rows],ids)
        model.append((ids,solve(U.T@U,U.T@Y[rows],16)))
    return model
def zero16(z):
    out=[]
    for row in z:
        c=row[d.S:].reshape(d.P,27)
        ids=d.choose(c,256)
        H=np.empty((len(ids),len(ids)))
        h.gram(row.ctypes.data,ids.ctypes.data,len(ids),H.ctypes.data)
        out.append((ids,solve(H,c[ids],16)))
    return out
def run(trial):
    fid,blocks,te=trial
    old=json.loads((d.D/'purged.json').read_bytes())['events']
    registry={tag:Registry(tag,fid) for tag in UPLINK}
    anchor=Anchor()
    active=np.zeros(len(y),bool)
    outputs=np.empty((len(FRAMES),len(METHODS),len(BITS),len(te)),dtype='u1')
    rank=[]
    trace=[]
    initial={}
    rng=np.random.default_rng(7573+fid)
    original=blocks[0]
    revoked=rng.choice(np.unique(owner[original]))
    rows=original[owner[original]==revoked]
    blocks=list(blocks)+[rows]
    for j,step in enumerate(FRAMES):
        record={'fold':fid,'step':j,'methods':{},'wire':{}}
        changed=blocks[abs(step)]
        active[changed]=step>=0
        tr=np.flatnonzero(active)
        record.update(remaining=len(tr),changed=len(changed),test=len(te))
        for tag in UPLINK:
            reg=registry[tag]
            inputs=[]
            for o in sorted(map(int,np.unique(owner[changed]))):
                r=changed[owner[changed]==o] if step>=0 else np.array([],dtype='i4')
                inputs.append((o,r))
            start=time.process_time_ns()
            btc=0
            for o,r in inputs:
                payload=encode(tag,r,h) if len(r) else b''
                msg=frame(UPLINK.index(tag),fid,j,o,len(r),payload)
                reg.update(msg,j)
                btc+=len(msg)+ACK
            dt=time.process_time_ns()-start
            assert set(reg.packets)==set(map(int,np.unique(owner[tr])))
            record['wire'][tag]=[btc,reg.size(),dt,len(inputs)]
            if step>=0 and tag=='pair':
                for o,r in inputs:
                    _,_,_,_,n,b=parse(reg.packets[o])
                    rank.extend(rank_info(decode(tag,b,n)[1]))
        models={}
        for name in METHODS:
            k=METHODS.index(name)
            tag=CHANNEL[name];reg=registry[tag]
            start=time.process_time_ns()
            if name=='moments':model,z=moments(reg,h)
            elif name=='bp':model=anchor.fit(reg)
            elif name in IDS:model=fixed(reg)
            else:model=compressed(reg,4 if name=='pair4' else 16)
            dt=time.process_time_ns()-start
            identity=digest(model,name)
            if j==0:initial[name]=identity
            if j==10:assert initial[name]==identity
            if j<11 and name in ('moments','bp'):
                row=old[11*fid+j]
                assert row['fold']==fid and row['step']==j
                key='anchor' if name=='bp' else 'direct'
                assert identity==row['digest'][key],(name,fid,j)
            if name=='moments':
                ed=d.Editor(h);ed.change(tr,1)
                assert np.array_equal(z,ed.z)
                if j==11:assert identity==digest(d.rebuild(tr),name)
                target16=digest(zero16(z),name)
            if name=='pair4':assert identity==models['moments']
            if name in ('pair16','hist16'):assert identity==target16
            if name in IDS:assert identity==digest(direct_ref(tr,IDS[name]),name)
            if name=='bp' and j==11:
                original_bp=compare.bp(compare.bpx(tr),Y[tr],8)
                assert identity==digest(original_bp,name)
            models[name]=identity
            installs=[]
            for b,bits in enumerate(BITS):
                start=time.process_time_ns()
                wire=pack_model(model,name,bits)
                packet=frame(32+k*3+b,fid,j,65535,len(te),wire)
                key,q,t,a,n,body=parse(packet)
                assert (key,q,t,a,n)==(32+k*3+b,fid,j,65535,len(te))
                p=receive(body,name,bits,te)
                elapsed=time.process_time_ns()-start
                outputs[j,k,b]=p
                installs.append([len(packet)+ACK,int(np.sum(p==y[te])),int(np.sum((p>0)&(y[te]==0))),
                                 int(np.sum(p!=outputs[j,k,0])),elapsed])
            if name=='bp':
                # Exact seed plus ordered founder IDs in the persistent BP trainer.
                s=anchor.size()
                backup=frame(61,fid,j,65535,len(anchor.ids),anchor.ids.astype('<u2').tobytes()+compare.serialize(anchor.seed,False))
                migration=len(backup)+ACK
            else:s=migration=0
            record['methods'][name]=[identity,dt,s,migration,installs]
        trace.append(record)
    print('completed',fid,flush=True)
    return fid,trace,rank,te,outputs
def launch(workers=2):
    allr=[]
    ranks=[]
    out=np.empty((len(FRAMES),len(METHODS),len(BITS),len(y)),dtype='u1')
    with multiprocessing.Pool(workers,initializer=begin) as pool:
        for fid,rows,r,te,p in pool.imap(run,d.splits(True)):
            out[:,:,:,te]=p
            allr+=rows
            ranks+=r
    assert np.all(out<27)
    old=np.load(d.D/'purged.npz')
    assert np.array_equal(out[:11,METHODS.index('bp'),0],old['anchor'])
    assert np.array_equal(out[:11,METHODS.index('moments'),0],old['direct'])
    def save(prefix,obj):
        (HERE/(prefix+'.json')).write_text(json.dumps(obj,separators=(',',':'))+'\n')
    for group in range(4):
        save('folds_'+str(group),allr[group*60:(group+1)*60])
    save('ranks',ranks)
    for j,name in enumerate(METHODS):
        np.savez_compressed(HERE/(name+'.npz'),p=out[:,j])
if __name__=='__main__':launch(int(os.environ.get('WORKERS','2')))
