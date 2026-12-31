"""Patch 1B layer 34 from two HIA proposals, then re-read the actual disk matrices."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from anchors import E, START, END, FIXED, POLICY, PROGRAM, roster, check, frozen, reject, setup, proposal as approve
W,OUT = setup()
AUTH = roster()
EDITIONS = AUTH['editions']
sys.path.insert(0,str(E/'joint_patch'))
import numpy as np
import six
import intervene
from run import K, project
from read_f32 import from_weight


def field_check(mode,field,old):
    # Use six.extract unchanged on the original. For children, pin their real segment
    # before restoring only that segment on a scratch copy for the five older readers.
    check(mode in EDITIONS,'edition')
    check(field.shape==(2560,28) and field.dtype==np.uint8 and field.max()<=1,'field')
    check(K.sha(field)==EDITIONS[mode]['page'],'full page')
    raw = field.ravel()[START:END].copy()
    check(K.sha(raw)==PROGRAM[mode],'new payload')
    if mode=='parent':
        views = six.extract(field)
    else:
        reject(six.extract,field)
        other = field.copy()
        other.ravel()[START:END] = old.ravel()[START:END]
        check(np.array_equal(other,old),'outside the approved interval')
        check(np.array_equal(raw[:FIXED],old.ravel()[START:START+FIXED]),'non-clock control')
        views = six.extract(other)
    check([K.sha(x) for x in views]==AUTH['old_payloads'],'prior readers')
    return raw


def f32_ok(mode,mat):
    check(mat.shape==(2560,2560) and mat.dtype==np.dtype('<f4'),'dimensions')
    check(K.sha(mat)==EDITIONS[mode]['matrix'],'changed physical bytes')


def reopen(name,mode,obj,old,source,oracle):
    _,b,q,_,c = obj
    actual = OUT/(name+'34.f32')
    f32_ok(mode,source)
    frozen(actual,source.tobytes())
    # No HIA proposal or target signs are passed to from_weight.
    disk = np.fromfile(actual,dtype='<f4').reshape(2560,2560)
    f32_ok(mode,disk)
    scores = from_weight(q,c,disk)
    check(K.sha(scores)==K.sha(oracle) and abs(scores).min()>.9,'projection scores')
    recovered = (scores>0).astype('u1')
    raw = field_check(mode,recovered,old)
    complete = b.copy()
    complete[34] = recovered
    check(K.sha(complete)==EDITIONS[mode]['image'],'logical stream')
    frozen(OUT/(name+'34.u8'),recovered.tobytes())
    frozen(OUT/(name+'.u8'),raw.tobytes())
    return disk,recovered,scores


def summarize(mode,weights,bits,scores):
    return dict(edition=mode,matrix=K.sha(weights),page=K.sha(bits),image=EDITIONS[mode]['image'],
                events=K.sha(bits.ravel()[START:END]),minimum=float(abs(scores).min()),
                scores=K.sha(scores),projection_rows=len(scores),bytes=weights.nbytes)


def child(mode,obj,parent,old,base):
    _,b,q,_,c = obj
    check(K.sha(b)==EDITIONS['parent']['image'],'start from the parent')
    events = (OUT/(mode+'.proposal')).read_bytes()
    policy = (OUT/(mode+'.policy')).read_bytes()
    approve(mode,events,policy)
    reject(approve,mode,events,(OUT/('resident.policy' if mode=='learned' else 'learned.policy')).read_bytes())
    target = old.copy()
    target.ravel()[START:END] = np.frombuffer(events,'u1')
    field_check(mode,target,old)
    changed = target!=old
    positions = np.flatnonzero(changed)
    check(START+FIXED<=positions.min()<=positions.max()<END,'write range')
    cols,delta = intervene.sparse(obj,old,target)
    result = parent.copy()
    result[:,cols] = delta
    f32_ok(mode,result)
    expected = np.unique((positions//28)%128)
    check(np.array_equal(cols,(128*np.arange(20)[:,None]+expected).ravel()),'affected groups')
    b[34] = target
    ref,score = project(obj,None,34)
    check(K.sha(b)==EDITIONS[mode]['image'] and K.sha(result)==K.sha(ref),'full reconstruction')
    del ref,delta
    disk,recovered,scores = reopen(mode,mode,obj,old,result,score)
    check(np.array_equal(recovered,target),'sign mismatch')
    del result
    changed_fp = disk.view('<u4')!=parent.view('<u4')
    drift = abs(base-scores)
    untouched = np.ones(2560,dtype=bool)
    untouched[cols] = False
    check(not changed_fp[:,untouched].any(),'physical spill outside assigned columns')
    # A change of one least-significant F32 bit can survive logical-only validation.
    bad = disk.copy()
    bad.view('<u4')[0,0] ^= np.uint32(1)
    unchanged = from_weight(q,c,bad)
    check(np.array_equal(unchanged>0,recovered),'negative control did not preserve signs')
    reject(f32_ok,mode,bad)
    reject(f32_ok,'parent',disk)
    reject(field_check,'parent',recovered,old)
    reject(field_check,mode,old,old)
    # An intentionally missing group is not a valid incremental write.
    torn = disk.copy()
    torn[:,cols[::len(expected)]] = parent[:,cols[::len(expected)]]
    partial = from_weight(q,c,torn)
    mistakes = int(np.count_nonzero((partial>0)!=recovered))
    check(mistakes>0,'missing column group invisible')
    reject(f32_ok,mode,torn)
    reject(field_check,mode,(partial>0).astype('u1'),old)
    del bad,torn
    row = summarize(mode,disk,recovered,scores)
    row.update(changed_bits=int(changed.sum()),first=int(positions[0]),last=int(positions[-1]),
               changed_words=int(changed.any(axis=1).sum()),lanes=len(expected),columns=len(cols),
               patch_value_bytes=int(2560*len(cols)*4),column_index_bytes=cols.nbytes,
               changed_f32=int(changed_fp.sum()),changed_physical_rows=int(changed_fp.any(axis=1).sum()),
               changed_scores_off_bits=int(((drift!=0)&~changed).sum()),
               peak_drift_off_bits=float(drift[~changed].max()),
               changed_scores_outside_event=int(np.count_nonzero(drift.ravel()[:START])+
                                                 np.count_nonzero(drift.ravel()[END:])),
               peak_drift_outside_event=float(max(drift.ravel()[:START].max(),drift.ravel()[END:].max())),
               unchanged_score_sign_errors=int(((recovered!=old)&~changed).sum()),
               torn_errors=mistakes,ulp_alteration_sign_errors=0,old_api_rejected=True)
    # A reverse sparse edit on the disk-read child, not assignment of the saved parent.
    rev,undo = intervene.sparse(obj,recovered,old)
    check(np.array_equal(rev,cols),'reverse lanes')
    disk[:,rev] = undo
    b[34] = old
    f32_ok('parent',disk)
    back,restored,val = reopen(mode+'_undo','parent',obj,old,disk,base)
    check(np.array_equal(restored,old) and K.sha(b)==EDITIONS['parent']['image'],'rollback')
    row['reverted'] = summarize('parent',back,restored,val)
    return row


def run():
    obj = six.restore()[0]
    prior = six.append(obj)
    _,b,_,_,_ = obj
    check(K.sha(b)==EDITIONS['parent']['image']==prior['image'],'parent image')
    check(K.sha(b[33])==POLICY['resident'],'resident page')
    parent,base = project(obj,None,34)
    before = b[34].copy()
    physical,old,scores = reopen('parent','parent',obj,before,parent,base)
    check(K.sha(physical)==prior['matrix'] and K.sha(old)==prior['page'],'parent')
    check(np.array_equal(old,before),'parent readback')
    del parent
    history = {}
    for mode in ('learned','resident'):
        history[mode] = child(mode,obj,physical,old,scores)
        check(K.sha(b[33])==POLICY['resident'],'changed resident layer')
    return dict(parent=summarize('parent',physical,old,scores),edits=history,
                final_image=K.sha(b),resident_policy=K.sha(b[33]),dense_performed=False)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
