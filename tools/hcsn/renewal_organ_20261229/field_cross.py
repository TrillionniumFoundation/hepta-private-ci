"""Write the preselected minimum-gap probe, evaluate all rows, then reverse it.
The edit uses the runner-up, not a target label. It is diagnostic only.
"""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import argparse
import numpy as np
from sklearn.datasets import load_digits
import hia_readout
from field_radius import scores, digest, Q
from unseen import check, BLOBS

HERE=Path(__file__).resolve().parent


def verify(flag,label):
    if not flag:
        raise ValueError(label)


def quantized(a):
    return np.rint(a.astype('<f8')*Q).astype('<i8')


def change(parent,record,undo=False):
    old,new=record['base_q24'],record['modified_q24']
    if undo:
        old,new=new,old
    verify(digest(parent)==old,'base')
    step=np.array(record['delta'],dtype='<i8')
    verify(step.shape==(320,) and digest(step)==record['delta_sha256'],'step')
    edit=parent.copy()
    for k,s in [(record['old'],-1),(record['new'],1)]:
        verify(type(k) is int and 0<=k<10,'address')
        edit[864*k:864*(k+1)]+=s*(-1 if undo else 1)*step
    verify(abs(edit).max()<=Q and digest(edit)==new,'edit')
    return edit


def write_record(x,w,ref):
    probe=ref['grid_witness'][0]
    j=probe['index']
    verify(j==227 and digest(x)==ref['summary']['xq_sha256'],'fixed sample')
    observed=scores(x[j:j+1],w)[0]
    b,a=map(int,observed.argsort()[-2:])
    r=Fraction(int(observed[a])-int(observed[b]),10*int(x[j]@x[j]))
    verify(str(r)==probe['real_tie_factor'] and a==probe['old'] and b==probe['new'],'runner up')
    delta=np.array([int(Fraction(11,10)*r*int(v)) for v in x[j]],dtype='<i8')
    return dict(kind='signed Q24 row translation',base_q24=digest(w),old=a,new=b,
        index=j,delta=delta.tolist(),delta_sha256=probe['q24_shift_sha256'],
        modified_q24=probe['edited_q24_bank_sha256'],rows_per_digit=864,
        coordinate_scale=Q,status='diagnostic only',automatic_adoption=False)


def experiment(root,field,source,out):
    out.mkdir(parents=True,exist_ok=False)
    old=json.loads((HERE/'results/radius.json').read_text())
    check(source/'optdigits.tra',BLOBS[0])
    first=load_digits()
    second=np.loadtxt(source/'optdigits.tra',delimiter=',',usecols=range(64),dtype='u1')
    rec=out/'translation.json'
    result={}
    with TemporaryDirectory() as temp:
        lib,build=hia_readout.build(Path(temp),'q24')
        for label,images in [('original',first.images/16.),('second',second.reshape(-1,8,8).astype(float)/16.)]:
            v,bank,ids=hia_readout.feature_rows(root,'0.1B',field,images)
            x,w=quantized(v),quantized(bank)
            verify(old[label]['identity']==ids and digest(x)==old[label]['summary']['xq_sha256'],'observations')
            if label=='original':
                rec.write_text(json.dumps(write_record(x,w,old[label]),indent=1)+'\n')
            record=json.loads(rec.read_text())
            edit=change(w,record)
            verify(np.array_equal(change(edit,record,True),w),'rollback')
            for base,undo in [(edit,False),(w,True)]:
                try:
                    change(base,record,undo)
                except ValueError:
                    pass
                else:
                    raise AssertionError('duplicate commit accepted')
            print(label,'projection, write and rollback OK',flush=True)
            qr,pred,proof=hia_readout.q24_head(lib,v,edit.astype('<f8')/Q)
            verify(np.max(abs(qr))<1.5,'score conversion')
            # Reconstruct the integer score numerator and independently
            # verify the resulting byte stream matches the HIA output.
            new_scores=np.rint(qr*(5*Q*Q)).astype('<i8')
            verify(digest(np.column_stack([new_scores,pred]))==proof['q48_output_sha256'],'numerators')
            shift=5*(x@np.array(record['delta'],dtype='<i8'))
            prior=new_scores.copy()
            prior[:,record['old']]+=shift
            prior[:,record['new']]-=shift
            base=prior.argmax(1)
            verify(digest(np.column_stack([prior,base]))==old[label]['summary']['q48_output_sha256'],
                   'exact recovery of old scores')
            y=first.target if label=='original' else np.loadtxt(source/'optdigits.tra',delimiter=',',usecols=64,dtype='u1')
            result[label]=dict(proof=proof,baseline=int((base==y).sum()),correct=int((pred==y).sum()),
                changed=np.flatnonzero(pred!=base).tolist(),
                gained=int(((base!=y)&(pred==y)).sum()),lost=int(((base==y)&(pred!=y)).sum()),
                changed_score_entries=int((new_scores!=prior).sum()),
                rollback_exact=True,repeated_write_and_reversal_rejected=True)
            print(label,result[label]['correct'],len(result[label]['changed']),flush=True)
    (out/'cross.json').write_text(json.dumps(dict(build=build,edit_sha256=sha256(rec.read_bytes()).hexdigest(),
        cohorts=result,production_admission=False),indent=1)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('root','field','source','out'):
        p.add_argument(k,type=Path)
    experiment(**vars(p.parse_args()))
