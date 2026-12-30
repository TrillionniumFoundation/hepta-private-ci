"""Check Q24 and exact multi-head HCSQ readouts against the frozen HIA weight bank."""
from pathlib import Path
import base64
import json
import sys
import tempfile
import zlib

import numpy as np

from compile import HERE, MODES, Q, REF, compile_reader, digest, prepare, require

DATA=HERE.parent/'knowledge_distill'
LOCK='17a93ec55ffdb3a55d7091f4dd1e7c0c9ada1a9e6434a5eeebd896cef47ee133'
TRUTH='8e57ad4702544625dd9894e9184d58bd8047b4b0349d959c0ed72959388cb7bf'
KEYS='9ed739d908da806c021146b0e6eff25644555d5ca663f5b27ef481e04b884ab5'
TEST='aa1449ca4c175d848ae963223b3f4d83dfd3f5a8549c902dbf7f301d7a63872d'


def tensor(name,shape,pin):
    b=(DATA/(name+'.i32.z.base64')).read_bytes()
    out=zlib.decompress(base64.b64decode(b''.join(b.split()),validate=True))
    require(digest(out)==pin)
    a=np.frombuffer(out,dtype='<i4').astype(np.int64).reshape(shape)
    require(np.max(abs(a))<=Q and np.max((a*a).sum(-1))*63<=64*Q**2)
    return a


def contract(name,pin):
    raw=(DATA/(name+'.json')).read_bytes()
    require(digest(raw)==pin)
    return json.loads(raw)


def round24(q48):
    z=abs(q48)
    h,r=z//Q,z%Q
    return np.sign(q48)*(h+((r>Q//2)|((r==Q//2)&((h&1)==1))))


def aggregate(scores):
    # [samples,template] -> [k,samples,10]
    return np.maximum.accumulate(scores.reshape(-1,4,10),axis=1).transpose(1,0,2)


def predict(v):
    leaders=v.argmax(-1)
    return np.where((v==v.max(-1,keepdims=True)).sum(-1)==1,leaders,-1)


def as_list(x):
    return np.asarray(x).tolist()


def summary(pred):
    correct=pred==np.arange(10)
    return dict(correct_per_k=as_list(correct.sum(-1)),rejected=as_list((pred<0).sum(-1)),
                wrong_k4=[[i,int(t)] for i,t in enumerate(pred[3]) if i!=t])


def check_mode(work,executable,mode,keys,x):
    bank=prepare(work,mode,keys)
    # The first export checks the 8x48 -> 1x384 shape transition only.
    # Shuffle all other inputs by content, with no class/index in the Rust inputs.
    shifted=np.roll(x[1].reshape(10,8,48),1,axis=1).reshape(10,384)
    boundary=(2**np.arange(1,9))[:,None]*np.eye(1,384,dtype=np.int64)
    tests=np.vstack([x.reshape(20,384),shifted,boundary,np.zeros((1,384),np.int64),np.eye(1,384,dtype=np.int64)])
    permutation=sorted(range(len(tests)),key=lambda i:digest(tests[i].astype('>i4').tobytes()))
    bank['samples'].extend(tests[permutation].tolist())
    report=executable(bank)
    records=report['results']
    require(len(records)==len(bank['samples']))
    # Confirm arithmetic on every template, independently of any expected class.
    rows=np.asarray(bank['samples'],dtype=np.int64)
    q48=rows@keys.reshape(40,384).T
    q24=round24(q48)
    require(np.max(abs(q24))<8*Q)
    def observed(k):
        return np.asarray([r[k] for r in records],dtype=np.int64)
    require(np.array_equal(observed('q48'),q48))
    require(np.array_equal(observed('direct'),q24))
    require(np.array_equal(observed('top48').T,predict(aggregate(q48))))
    require(np.array_equal(observed('top24').T,predict(aggregate(q24))))
    require(np.array_equal(observed('guarded'),observed('top48')))
    idx=np.argsort(permutation)+1
    full=aggregate(observed('q48')[idx])
    coarse=aggregate(observed('direct')[idx])
    fine_pred,coarse_pred=predict(full),predict(coarse)
    fallback=observed('fallback')[idx]
    require(np.all((fallback>0)==np.any(coarse_pred<0,axis=0)))
    require(np.all(fine_pred[:,-2]==-1) and np.all(coarse_pred[:,-1]==-1))
    require(np.any(fine_pred[:,-1]!=coarse_pred[:,-1]))
    require(len(set(row.tobytes() for row in x[1]))==10)
    refs=set(t.tobytes() for t in keys.reshape(40,384))
    intersections=[sum(t.tobytes() in refs for t in group) for group in x]
    require(not intersections[1] and (x[1]!=x[0]).any(-1).all())
    margin=np.diff(np.sort(full[:,:20],axis=-1)[:,:,-2:],axis=-1)
    count=report['planes']
    require(count<report['binary'])
    raw_miss=np.sum(fine_pred[:,:20]!=coarse_pred[:,:20])
    r=dict(profile_1x384=bank['profile'],artifact_set_sha256=digest(b''.join(bytes.fromhex(s) for s in bank['pins'])),
        legacy_wire_sha256=bank['old_wire'],same_values_flat_wire_sha256=records[0]['wire'],
        same_values_flat_identity_sha256=records[0]['identity'],legacy_export_predictions=records[0]['top48'],
        observations_sha256=report['observations'],heads_per_exact_pass=count,
        binary_heads_per_exact_pass=report['binary'],binary_batches_per_input=(report['binary']+31)//32,
        exact_batches_per_input=(count+31)//32,exact_parameter_i64_bytes=count*(4*384+1)*8,
        direct_parameter_i64_bytes=40*(4*384+1)*8,overlap_with_any_of_40_keys=intersections,
        authored=summary(fine_pred[:,:10]),nonidentical_variant=summary(fine_pred[:,10:20]),
        variant_shifted_one_row=summary(fine_pred[:,20:30]),
        variant_permuted_output_k4_correct=int(np.sum((fine_pred[3,10:20]>=0)&
            ((fine_pred[3,10:20]+1)%10==np.arange(10)))),
        q24_vs_q48_prefix_disagreements_first_20=int(raw_miss),
        fallback_heads_first_20=int(fallback[:20].sum()),min_q48_margin_first_20=int(margin.min()),
        max_abs_q48_residual_first_20=int(abs(full[:,:20]-Q*coarse[:,:20]).max()),
        boundary_powers_1_to_8_fallback=as_list(fallback[30:38]),
        boundary_powers_1_to_8_top1_disagreements=int((fine_pred[:,30:38]!=coarse_pred[:,30:38]).sum()),
        one_lsb=dict(direct=as_list(coarse_pred[:,-1]),exact=as_list(fine_pred[:,-1]),
                     fallback_heads=int(fallback[-1])),
        zero=dict(predictions=as_list(fine_pred[:,-2]),fallback_heads=int(fallback[-2])))
    return r,full[:,:20].reshape(4,2,10,10)


def run(root):
    keys=tensor('KEYS',(3,4,10,384),KEYS)
    test=tensor('TEST',(2,3,10,384),TEST)
    results={}
    scores=[]
    with tempfile.TemporaryDirectory(dir=HERE) as directory:
        work=Path(directory)
        probe,lock=compile_reader(work,root)
        for i,mode in enumerate(MODES):
            r,v=check_mode(work,probe,mode,keys[i],test[:,i])
            results[mode]=r
            scores.append(v)
    # Ground truth and prior outputs are opened only after every numerical call ends.
    expected=contract('TEST',TRUTH)
    info=contract('LOCK',LOCK)
    require(expected['lock_sha256']==LOCK and info['raw_sha256']==KEYS and expected['raw_sha256']==TEST)
    require(tuple(expected['mode_order'])==tuple(info['mode_order'])==MODES)
    require(info['representation']=='gain' and info['authority']==expected['authority']=='DENY_ALL')
    all_scores=np.stack(scores,axis=2).astype('<i8')
    pts=digest(all_scores.tobytes())
    require(pts==expected['scores_sha256'])
    require([[digest(v.tobytes()) for v in by_group] for by_group in all_scores]==expected['scores_by_k_group_sha256'])
    require(predict(all_scores).tolist()==expected['leaders'])
    return dict(schema='hepta.lab.hcsq-digits.v1',authority='DENY_ALL',authorized_dispatches=0,external_actions=0,
        main=REF,bridge_lock=digest((HERE.parent/'hcsq_bridge/SOURCES.json').read_bytes()),
        cargo_lock_sha256=lock,distill_lock_sha256=LOCK,test_lock_sha256=TRUTH,
        input_shape=[1,384],legacy_shape=[8,48],templates_per_digit=[1,2,3,4],
        prefix_scores_sha256=pts,reference_prefix_scores_equal=int(all_scores.size),
        all_template_inner_products_checked=41*3*40,all_guarded_top1_checked=41*3*4,
        original_wire_bytes=3228,flat_wire_bytes=3137,old_frames_rejected=3,old_heads_rejected=3,
        width48_correct_identity_rejected=3,width512_constructed=3,width513_rejected=3,
        max_batch=32,groups_32_8_equal_groups_10_10_10_10=True,batch33_rejected=3,
        duplicate_heads_rejected=3,insufficient_budget_rejected=3,details=results)


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('python3 -B check.py UPSTREAM_REPOSITORY_ROOT')
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
