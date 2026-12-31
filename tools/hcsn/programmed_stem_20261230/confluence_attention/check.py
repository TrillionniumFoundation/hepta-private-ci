"""Deterministic model verification and memory-only edits on the released joint field."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
from pathlib import Path
import numpy as np
import sys,json
from attention import (HERE,DT,L,N,Q,C,R,D,FULL,ABLATE,Transformer,arrays,events,contract,sha,
                       address,need,TIED,DENSE)
from physical import Hcsn,Lookup,reference,PINS


def batches(x,n=128):
    for start in range(0,len(x),n):
        yield x[start:start+n]


def forward(f,x,**kw):
    return np.vstack([f(v,**kw) for v in batches(x)])


def grade(y,truth):
    need(y.dtype==DT and y.shape==truth.shape==(FULL,C) and np.isfinite(y).all())
    ok=abs(y).min(axis=1)>=.9
    direction=y[:R]*np.sign(truth[:R])
    same=(direction>=.9).all(axis=1)
    result=dict(legal_pass=int(same.sum()),legal_refusal=int((~ok[:R]).sum()),
        legal_wrong_accepted=int((~same&ok[:R]).sum()),rejected_invalid=int((~ok[R:]).sum()),
        spurious_invalid=int(ok[R:].sum()),incorrect_or_zero_bits=int((direction<=0).sum()),
        low_magnitude_bits=int((abs(y[:R])<.9).sum()),minimum_signed=float(direction.min()),
        max_invalid=float(abs(y[R:]).max()),max_score_delta=float(abs(y-truth).max()),
        digest=sha(y.tobytes()))
    return result


def checked(y,truth):
    item=grade(y,truth)
    need(item['legal_pass']==R and item['rejected_invalid']==FULL-R)
    return item


def freeze(coeff,tied=False):
    model=Transformer(arrays(coeff))
    if tied:model=model.share()
    buf=model.bytecode()
    new=Transformer.load(buf,sha(buf),tied=tied)
    need(new.bytecode()==buf)
    corrupt=bytearray(buf);corrupt[-1]^=1
    try:Transformer.load(bytes(corrupt),sha(buf),tied=tied)
    except ValueError:pass
    else:raise AssertionError('changed packet admitted')
    return new


def act(model,x,truth):
    values=[];inspection=[]
    for batch in batches(x):
        y,obj=model.forward(batch,inspect=True)
        values.append(y);inspection.append(obj)
    z=np.vstack(values)
    details={k:np.concatenate([m[k] for m in inspection]) for k in inspection[0]}
    need((details['number']==1).all() and (details['first']==0).all())
    need(np.array_equal(details['index'],np.minimum(np.arange(FULL),R)))
    return z,dict(**checked(z,truth),attention_min=float(details['attention'].min()),
        amplitude_min=float(details['amp'].min()),amplitude_max=float(details['amp'].max()),
        all_slots_covered=int(len(np.unique(details['index']))),first_token_activations=0)


def edit(before,after,old,new):
    left=before.w;right=after.w
    assert all(left[k].tobytes()==right[k].tobytes() for k in left if k!='ffout')
    changed=left['ffout'].view('<u4')!=right['ffout'].view('<u4')
    assert not changed[-1].any() and not changed[:,:-C].any()
    local=changed[:R,-C:]
    assert np.array_equal(local,old[:R]!=new[:R])
    output_shift=abs(new-old)
    assert not output_shift[R:].any()
    tmp={k:v.copy() for k,v in left.items()}
    tmp['ffout'][changed]=right['ffout'][changed]
    assert Transformer(tmp).bytecode()==after.bytecode()
    tmp['ffout'][changed]=left['ffout'][changed]
    restored=Transformer(tmp)
    assert restored.bytecode()==before.bytecode()
    spots=np.unique(np.where(changed)[0])
    assert np.array_equal(forward(restored.forward,events(spots))>0,old[spots]>0)
    return dict(coefficients=int(changed.sum()),address_rows=len(spots),
        different_scores=int(np.count_nonzero(output_shift)),changed_signs=int(np.count_nonzero((new>0)!=(old>0))),
        unmodified_rows_max=float(output_shift[:R][~local].max()),restored_weights=True,
        restored_tested_addresses=len(spots))


def bad_inputs(model):
    x=events(np.arange(3))
    arr=[x.astype('f8'),x[:,:1],x[:0],x[:,:,1:],x[:,::-1].copy(),x.tolist()]
    for where,val in [((0,0,0),0),((0,0,2),1),((0,1,20),0),((0,0,0),np.nan),
                      ((0,1,13),np.inf),((0,1,0),1),((0,0,19),1),((0,1,31),1)]:
        m=x.copy();m[where]=val;arr.append(m)
    for item in arr:
        try:model(item)
        except ValueError:continue
        raise AssertionError("malformed input admitted")
    return len(arr)


def histories(model,h,truth):
    # Repeat exactly the no-reset interventions from confluence_hia, independently forwarding 208 tensors.
    tag=np.arange(L)
    i=tag%8
    j=(tag*17+3)%128
    a=(tag*8+i)*128+j
    b=(((tag+7)%24)*8+(i+1)%8)*128+(j^1)
    fresh=events(a);other=events(b)
    incomplete=fresh.copy();incomplete[:,0]=0
    mixed=fresh.copy();mixed[:,0]+=other[:,0]
    def compare(y):
        ok=(abs(y)>=.9).all(1);flip=(y>0)!=(truth[a]>0)
        return dict(accepted=int(ok.sum()),same_and_accepted=int((ok&~flip.any(1)).sum()),
            wrong_accepted=int((ok&flip.any(1)).sum()),different_signs=int(flip.sum()),
            weak_bits=int((abs(y)<.9).sum()))
    def group(data):
        return {k:compare(fn(data)) for k,fn in [
            ('dense_child',h.full),('causal',model.forward),
            ('position_bias',lambda x:model.forward(x,age=True))]}
    results={}
    for name,arr in [('fresh',fresh),('repeat',np.concatenate((fresh,fresh),1)),
        ('different_before',np.concatenate((other,fresh),1)),('no_source',incomplete),('two_sources',mixed)]:
        results[name]=group(arr)
    return results


def evaluate(root):
    folder=root/'confluence'
    h=Hcsn(folder,'child')
    signed=h.content()
    signed_model=freeze(signed)
    tied=freeze(signed,True)
    continuous=freeze(h.folded())
    table=Lookup(signed)
    # Targets are opened after all forward weights have been bound.
    target=reference(folder,'child')
    x=events(np.arange(FULL));contract(x)
    assert np.array_equal(address(x),np.arange(FULL))
    y,report=act(signed_model,x,target)
    z,inspection=act(tied,x,target)
    e,fold=act(continuous,x,target)
    profiles=dict(attention_full=report,attention_tied=inspection,attention_continuous=fold)
    profiles['attention_tied']['max_vs_full']=float(abs(y-z).max())
    for name,fn in [('last',lambda b:signed_model.forward(b,last=True)),('collapsed',signed_model.collapsed),
                    ('shared_hcsn',h.active),('contracted_hcsn',h.contracted),
                    ('direct',table.direct),('packed',table.bits)]:
        out=forward(fn,x)
        profiles[name]=checked(out,target)
        if name in ('last','collapsed'):profiles[name]['max_vs_full']=float(abs(y-out).max())
    ablations={}
    for remove in ABLATE:
        branch=forward(signed_model.forward,x,remove=remove,last=True)
        ablations[remove]=grade(branch,target)
    # Re-evaluate both old and new models from the parent and child parameters.
    p=Hcsn(folder,'parent')
    prior=reference(folder,'parent')
    child_bytes=(h.p.view('<u4')!=p.p.view('<u4'))
    metadata=dict(changed_hcsn_f32=int(child_bytes.sum()),
        dense_score_drift=int(np.count_nonzero(prior[:R]!=target[:R])),
        dense_changed_signs=int(np.count_nonzero((prior[:R]>0)!=(target[:R]>0))))
    old_signed=freeze(p.content())
    old_fold=freeze(p.folded())
    u=forward(old_signed.forward,x);v=forward(old_fold.forward,x)
    metadata.update(parent_signed=checked(u,prior),parent_continuous=checked(v,prior),
        signed=edit(old_signed,signed_model,u,y),continuous=edit(old_fold,continuous,v,e))
    other=Lookup(p.content())
    metadata.update(packed_changed_bytes=int((other.packed!=table.packed).sum()),
                    direct_changed_bytes=int((other.signed!=table.signed).sum()))
    assert metadata['signed']['changed_signs']==metadata['signed']['coefficients']==13
    assert metadata['continuous']['changed_signs']==13
    details=dict(input_shape=list(x.shape),input=sha(x.tobytes()),manifest=PINS['child'][0],
        dense_child=PINS['child'][1],decoded_child=PINS['child'][2],service_bits=R*C,
        legal=R,unassigned=FULL-R,bad_input_rejections=bad_inputs(signed_model),
        parameters=dict(hcsn=h.budget(),full=signed_model.stats(),tied=tied.stats(),
            continuous=continuous.stats(),table_i8=int(table.signed.nbytes),packed=int(table.packed.nbytes)),
        profiles=profiles,ablations=ablations,edits=metadata,diagnostic=histories(signed_model,h,target))
    return details


if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1]).resolve()),indent=1,sort_keys=True))
