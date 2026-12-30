"""Read-only source archive, memory-backed shadow NPZ, compare-and-swap, byte rollback."""
from frontier import recover
from reference import *
from score import sealed
from io import BytesIO
from zipfile import ZipFile
from copy import copy
import struct
ALLOWED={'gate_0','gate_1','odd_1'}
def digest(u):return hashlib.sha256(u).hexdigest()
def journal(w,axes=(3,)):
    items=[];origin=parent()
    assert set(w)==set(origin)
    for name,base in origin.items():
        a=w[name]
        assert a.dtype==base.dtype==np.dtype('<f8') and a.shape==base.shape and np.isfinite(a).all()
        b=base.reshape(-1).view('<u8');c=a.reshape(-1).view('<u8')
        for i in np.flatnonzero(b!=c):
            assert name in ALLOWED and (name!='odd_1'or i in axes)
            items.append(dict(tensor=name,index=int(i),before=struct.pack('<Q',int(b[i])).hex(),
                              after=struct.pack('<Q',int(c[i])).hex()))
    return dict(archive=PINS[WEIGHTS],edits=items)
def apply(raw,rec,axes=(3,)):
    if digest(raw)!=rec['archive']:raise ValueError('origin')
    target={};seen=set()
    with ZipFile(BytesIO(raw))as z:
        for p in rec['edits']:
            name=p['tensor'];i=p['index']
            if name not in ALLOWED or (name=='odd_1'and i not in axes):raise ValueError('protected')
            if (name,i)in seen:raise ValueError('duplicate')
            seen.add((name,i))
            key='edit_'+name+'.npy'
            if key not in target:target[key]=bytearray(z.read(key))
            view=target[key];a=np.load(BytesIO(view),allow_pickle=False);size=a.size
            if a.dtype!=np.dtype('<f8')or i<0 or i>=size:raise ValueError('type_or_index')
            offset=len(view)-a.nbytes+8*i
            if view[offset:offset+8].hex()!=p['before']:raise ValueError('preimage')
            new=bytes.fromhex(p['after'])
            if len(new)!=8 or not np.isfinite(struct.unpack('<d',new)[0]):raise ValueError('nonfinite')
            view[offset:offset+8]=new
        out=BytesIO()
        with ZipFile(out,'w')as q:
            for item in z.infolist():
                key=item.filename
                q.writestr(copy(item),target[key] if key in target else z.read(key))
    return out.getvalue()
def rebuild(raw):
    with np.load(BytesIO(raw),allow_pickle=False)as f:
        return {k[5:]:f[k] for k in f if k.startswith('edit_')}
def assess(w,actual):
    assert all(w[k].tobytes()==actual[k].tobytes()for k in w)
    passed=[];edits=[]
    for k in ALL:
        x=read(k);x=encode(x,parent(),mids(x)[0]);y=payments(x)
        a=walk(x,forward(x,actual)[0][None]);assert np.array_equal(a[0],evaluate(x,w)[1])
        edits.append(int(abs(a).sum()));ok=0
        for fee in FEES:
            q=literal(x,y,a,fee)[0];good=q[:,:,3].sum(0)==0
            for n in range(3):
                for dates in combinations(x.days,n):
                    good&=(q[~np.isin(x.days,dates),:,:2].sum(0)>0).all(1)
            ok+=int(good.sum())
        passed.append(ok)
    return passed,edits
def main():
    sealed();raw=WEIGHTS.read_bytes();base=parent()
    r=get('parent_surgery.json');ext=get('frontier22.json')
    plans={'hindsight21_min_words_tested':recover(dict(applied=r['applied'],**r['models']['gate_sparse'])),
           'hindsight21_high_floor':recover(dict(applied=r['applied'],**r['models']['return_sparse'])),
           'hindsight22_lower_odd':recover(dict(applied=ext['applied'],solution=ext['sparse']))}
    with np.load(O/'dual_weights.npz',allow_pickle=False)as f:
        plans['T_only']={k.split('__')[1]:f[k]for k in f if k.startswith('dual_min_l1__')}
    allow={n:(3,) for n in plans}
    curve=get('sparse_curve.json')
    for k,n,axes in [('2','return_sparse',(0,3)),('3','gate_sparse',(0,3,11)),('60','return_bounded',tuple(range(60)))]:
        name='hindsight21_k'+k;allow[name]=axes
        w=parent();w['odd_1'][:,0]+=np.array(curve[k]['odd'])
        b=np.array(curve[k]['programs'][n]['gate'])
        w['gate_0']+=b[:1];w['gate_1'][:,0]+=b[1:]
        plans[name]=w
    rec={n:journal(w,allow[n])for n,w in plans.items()};results={}
    for n,w in plans.items():
        shadow=raw;committed=False
        try:
            shadow=apply(raw,rec[n],allow[n]);saved=digest(shadow)
            with ZipFile(BytesIO(raw))as z,ZipFile(BytesIO(shadow))as q:
                assert z.namelist()==q.namelist()
                changed=[k for k in z.namelist()if z.read(k)!=q.read(k)]
                assert set(changed)=={'edit_'+p['tensor']+'.npy'for p in rec[n]['edits']}
            passes,trades=assess(w,rebuild(shadow))
            # Neither hindsight qualification nor less than all six complete panels can authorize retention.
            committed=n=='T_only' and sum(passes[1:])==72
            assert not committed
        finally:
            if not committed:shadow=raw
        assert shadow==raw and digest(shadow)==PINS[WEIGHTS] and sha(WEIGHTS)==PINS[WEIGHTS]
        results[n]=dict(words=len(rec[n]['edits']),changed=changed,members=len(z.namelist()),shadow=saved,restored=digest(shadow),
                        passes=passes,trades=trades,committed=committed)
    tests=[];entry=rec['T_only'];edit=entry['edits'][0]
    for code,bad in [('origin',dict(entry,archive='0'*64)),('protected',dict(entry,edits=[dict(edit,tensor='sign_1')])),
            ('protected',dict(entry,edits=[dict(edit,tensor='odd_1',index=2)])),('duplicate',dict(entry,edits=[edit,edit])),('preimage',dict(entry,edits=[dict(edit,before=edit['after'])])),
            ('nonfinite',dict(entry,edits=[dict(edit,after=struct.pack('<d',float('inf')).hex())])),
            ('type_or_index',dict(entry,edits=[dict(edit,index=-1)]))]:
        try:apply(raw,bad)
        except ValueError as err:assert str(err)==code;tests.append(code)
        else:raise AssertionError('accepted invalid edit')
    js('archive_patches.json',rec);js('archive_tx.json',dict(results=results,rejected=tests))
    print({n:(v['words'],len(v['changed']),v['passes']) for n,v in results.items()},tests)
if __name__=='__main__':main()
