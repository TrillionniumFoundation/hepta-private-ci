"""Aggregate-only replay. No model package, network or training file needed."""
import argparse
from collections import Counter
import csv
from hashlib import sha1,sha256
import io
import json
from math import log2
from pathlib import Path
import numpy as np

if __package__:
    from .field_check import Field,SIZES,Q,affine_grid,check,digest,expanded,tokens,pair,compute29,replay
    from .certificate import run,old_task
else:
    from field_check import Field,SIZES,Q,affine_grid,check,digest,expanded,tokens,pair,compute29,replay
    from certificate import run,old_task

PINS = {'categories.json':'cdd2a5c77a4079a455f8fb7e751d1ecee0e2a5a4',
        'test.csv':'799687a8367359432985b8b13d85a2baf73f92dd'}
REPORTS = {'installed.json':'39bb90c22f492cebbeb1739e70aad29f3c3566f96fd6e8f7e035d5f4987ff33c',
           'scored.json':'0eea6f185794af086ed68b1a4a0695a3382ee5677ae57245131cc226dfa47874',
           'native.json':'eda0f20ceffe2e0c0e92e6f9ea5da2e2feff26d72331bdb3d37fa37506a25727',
           'grid.json':'9a55f4989bfea6cf1ae308e557aa5f919ccb7058a6402d9b4abe2aa10daea0ca',
           'retention.jsonl':'34030d605e04927a99a8640b201200a36182f57c499e85708db642ca8ed06847'}
GAP = 1.e-4
HERE = Path(__file__).resolve().parent


def report(folder,key):
    value = (folder/key).read_bytes()
    check(sha256(value).hexdigest()==REPORTS[key],'result binding')
    if key.endswith('.jsonl'):
        return [json.loads(v) for v in value.splitlines()]
    return json.loads(value)


def public(folder):
    def fetch(name):
        data = (folder/name).read_bytes()
        check(sha1(('blob %d\0'%len(data)).encode()+data).hexdigest()==PINS[name],'source binding')
        return data.decode('utf-8-sig')
    names = json.loads(fetch('categories.json'))
    queries = list(csv.reader(io.StringIO(fetch('test.csv'))))
    check(len(queries)==3081 and queries[0][0].lower()=='text' and len(set(names))==77,'shape')
    return [row[0] for row in queries[1:]], [names.index(row[1]) for row in queries[1:]]


def group_floor(items,y):
    counts = {}
    for key,label in zip(items,y,strict=True):
        if isinstance(key,np.ndarray):
            key = key.tobytes()
        counts.setdefault(key,Counter())[int(label)] += 1
    mixed = [row for row in counts.values() if len(row)>1]
    errors = sum(sum(row.values())-max(row.values()) for row in mixed)
    loss = sum(v*log2(sum(row.values())/v) for row in mixed for v in row.values())/len(y)
    best3 = sum(sum(row.values())-sum(sorted(row.values(),reverse=True)[:3]) for row in mixed)
    return dict(distinct=len(counts),conflicts=len(mixed),ambiguous_rows=sum(sum(r.values()) for r in mixed),
                empirical_minimum_errors=errors,minimum_top3_errors=best3,conditional_label_bits=round(loss,8))


def rank(s):
    idx = np.arange(len(s))
    order = np.argsort(-s,axis=1,kind='stable')
    top = s[idx,order[:,0]]
    return order,top,top-s[idx,order[:,1]]


def tally(condition):
    return int(np.count_nonzero(condition))


def audit_prediction(score,y,ideal,flags,cores,ref=None):
    n = len(y)
    ids = np.arange(n)
    order,top,gap = rank(score)
    pred = order[:,0]
    good = pred==y
    accepted = (gap>GAP)&(top>GAP)
    tied = gap==0.
    almost = (~tied)&(gap<=GAP)
    exact = ideal==ideal.max(axis=1)[:,None]
    exact_tie = exact.sum(axis=1)>1
    correct_tied = exact[ids,y]&exact_tie
    check(np.all(exact[ids,pred]),'winner outside ideal leading set')
    stable = ideal.argmax(axis=1)
    inactive = flags.sum(axis=1)==0
    true_support = cores[ids,y]
    winner_support = cores[ids,pred]
    def size(mask):
        return dict(rows=tally(mask),correct=tally(mask&good),errors=tally(mask&~good))
    def partition(masks):
        check(np.all(sum(v.astype(np.int32) for v in masks.values())==1),'exhaustive partition')
        return {k:size(v) for k,v in masks.items()}
    profile = partition(dict(tie=tied,near_distinct=almost,
                             clear_not_positive=(gap>GAP)&(top<=GAP),accepted=accepted))
    reason = partition(dict(
        empty=inactive,
        tied_gold=correct_tied&~inactive,
        no_required=~inactive&~correct_tied&(true_support==0),
        partial_required=~inactive&~correct_tied&(true_support==1),
        full_required=~inactive&~correct_tied&(true_support==2)))
    attribution = dict(missed_in_true_highest_tie=tally(~good&exact[ids,y]),
                       below_ideal_leader=tally(~exact[ids,y]),
                       wrong_without_any_core=tally(~good&(winner_support==0)),
                       wrong_with_complete_winning_core=tally(~good&(winner_support==2)),
                       missed_inside_top3=tally(~good&(order[:,:3]==y[:,None]).any(axis=1)))
    check(attribution['missed_in_true_highest_tie']+attribution['below_ideal_leader']==tally(~good),
          'error count')
    stats = dict(n=n,correct=tally(good),errors=tally(~good),top3_count=tally((order[:,:3]==y[:,None]).any(axis=1)),
                 ties=tally(tied),near=tally(tied|almost),accepted=tally(accepted),
                 accepted_correct=tally(accepted&good),accepted_wrong=tally(accepted&~good),
                 strict_vs_ideal=tally(pred!=stable),changes_outside_ideal_tie=tally((pred!=stable)&~exact_tie),
                 new_hits_on_ties=tally(good&(stable!=y)),lost_hits_on_ties=tally(~good&(stable==y)),
                 score_bands=profile,target_conditions=reason,attribution=attribution)
    if ref is not None:
        check(all(stats[k]==ref[k] for k in ('n','correct','ties','near','accepted','accepted_correct')),
              'published counts')
        check(digest(pred.astype('u1'))==ref['output'] and abs(ref['top3']-stats['top3_count']/n)<1.e-13,
              'published decisions')
        check(np.array_equal(np.bincount(y[good],minlength=77),ref['hits']),'per-class agreement')
    return stats


def raw_check(folder,k,ideal_drive,ideal_time,record,native,grid,rebuilt):
    with np.load(folder/(k+'.npz'),allow_pickle=False) as z:
        check(sorted(z.files)==['drive','time'],'runtime fields')
        d,t = z['drive'],z['time']
    src = native['native']
    gaps = {}
    for name,v,expected in [('drive',d,ideal_drive),('time',t,ideal_time)]:
        check(v.shape==expected.shape and v.dtype=='<f4' and np.isfinite(v).all(),'numeric domain')
        check(digest(v)==record[name]==src[name+'_sha256'],'runtime binding')
        check(rebuilt[name].tobytes()==v.tobytes(),'independent reconstruction from patch')
        gaps[name] = float(abs(v-expected).max())
        check(gaps[name]<=GAP,'runtime difference')
        check(digest(expected)==grid[name],'integer grid reference')
    check(np.array_equal(np.rint(d.astype(float)*40),np.rint(ideal_drive.astype(float)*40)) and
          np.array_equal(np.rint((t.astype(float)+2.5)/2),(ideal_time+2.5)/2),'decoded grid')
    fp = pair(d,t)
    check(fp.dtype=='<f4' and digest(fp)==record['scores'],'F32 scores')
    source = folder/(k+'.scores.npy')
    scores = np.load(source,allow_pickle=False)
    check(scores.dtype==fp.dtype and scores.shape==fp.shape and scores.tobytes()==fp.tobytes(),
          'saved float outputs')
    integer = compute29(d,t)
    check(digest(integer)==src['score_words_sha256'] and digest(integer.argmax(axis=1).astype('<i8'))==
          src['winner_sha256'],'Q29 archive')
    return fp,integer/Q,gaps,pair(d.astype(float),t.astype(float))


def retrospective(s,x,z,record,labels):
    # Native diagnostic uses two computed comparison outputs. It is not a deployment gate.
    order,top,margin = rank(s)
    peak = np.zeros(len(s))
    any_difference = np.zeros(len(s),bool)
    raw = record['native']
    for kind,comparison in [('f32',x),('f64',z)]:
        other,_,gap = rank(comparison.astype(float))
        err = np.max(abs(comparison.astype(float)-s),axis=1)
        peak = np.maximum(peak,err)
        different = other[:,0]!=order[:,0]
        any_difference |= different
        check(tally(different)==raw[kind]['changed'] and
              abs(err.max()-raw[kind]['peak'])<1.e-13 and
              abs(abs(margin-gap).max()-raw[kind]['gap_error'])<1.e-13,'comparison reference')
        check(not (different&(margin>2*err)).any(),'separated margin')
    keep = margin>2*peak
    correct = order[:,0]==labels
    check(tally(any_difference)==raw['changed'] and tally(~keep)==raw['critical'] and
          tally(keep)==record['accepted'] and tally(keep&correct)==record['confirmed_correct'] and
          tally(keep&any_difference)==record['observed_missed']==0,'native retrospective reference')
    return dict(accepted=tally(keep),correct=tally(keep&correct),disagreements=tally(any_difference),
                missed=tally(keep&any_difference),overlap_with_fixed_threshold=tally(keep&(margin>GAP)&(top>GAP)))


def tie_ceiling(mask,ideal,y):
    # A posteriori upper bound under any deterministic choice from the current highest set.
    # No changed decision or fitted mapping is constructed or saved.
    _,idx = np.unique(mask,axis=0,return_inverse=True)
    idx = idx.ravel()
    keep = ideal==ideal.max(axis=1,keepdims=True)
    possible = keep[np.arange(len(mask)),y]
    counts = np.zeros((int(idx.max())+1,77),dtype=int)
    np.add.at(counts,(idx[possible],y[possible]),1)
    return dict(rowwise_correct_ceiling=tally(possible),maskwise_correct_ceiling=int(counts.max(axis=1).sum()),
                current_strict_misses=tally(~possible))


def evaluate(bench,program,results):
    program = Field.read(program)
    proof = run(program)
    installed = report(results,'installed.json')
    old = old_task(program,bench/'patch',installed,report(results,'retention.jsonl'))
    scored = report(results,'scored.json')
    native = report(results,'native.json')
    grid = report(results,'grid.json')
    text,labels = public(bench/'banking_data')
    word = [tokens(q) for q in text]
    base = program.encode(word,closed=False)
    mask = program.encode(word)
    check(digest(expanded(mask))==scored['features'],'front end')
    u,c = program.code(mask)
    d,t = affine_grid(u,c)
    ideal = pair(d,t)
    q29 = compute29(d,t)
    check(np.array_equal(rank(ideal)[0],rank(q29)[0]),'integer grid comparison')
    fp = {}
    fixed = {}
    distances = {}
    wide = {}
    for k in SIZES:
        check(digest(q29/Q)==grid[k]['scores'] and digest(q29.argmax(axis=1).astype('<i8'))==
              grid[k]['output'],'reference ordering')
        fp[k],fixed[k],distances[k],wide[k] = raw_check(bench/'runtime',k,d,t,scored['scales'][k],native[k],
                                                    grid[k],replay(bench/'patch',k,mask))
        bound = proof['grid']['smallest_gap_lower_scaled_1e12']/1e12
        for name,s in [('f32',fp[k]),('q29',fixed[k])]:
            # The independently certified real-vs-ideal numerical error is below 1e-6.
            delta = float(abs(s.astype(float)-ideal.astype(float)).max())
            check(2*(delta+1.e-6)<bound,'changed order of distinct ideal scores')
            distances[k][name+'_vs_ideal_f32'] = delta
    # Targets participate only from here on.
    y = np.array(labels,dtype=np.int32)
    check(np.array_equal(np.bincount(y,minlength=77),np.full(77,40)),'balanced labels')
    floors = {k:group_floor(v,y) for k,v in [('source',text),('tokenized',word),('before_links',base),
              ('concepts',mask),('integer_drive',u),('integer_clock',c),('ideal_scores',ideal)]}
    common = floors['concepts']
    check(common['empirical_minimum_errors']==scored['feature_collision_errors'] and
          common['distinct']==scored['unique_features'],'representation grouping')
    check(common==floors['ideal_scores']==floors['integer_drive'],'observed injection')
    ref = audit_prediction(ideal,y,ideal,mask,c,scored['summary']['compact'])
    check(digest(ideal.argmax(axis=1).astype('u1'))==scored['summary']['gate']['output'],
          'published gate match on this sample')
    check(digest(u.argmax(axis=1).astype('u1'))==scored['summary']['linear']['output'],'linear tie order')
    strict = (ideal[np.arange(len(y)),y]<ideal.max(axis=1))
    required = c[np.arange(len(y)),y]
    empty = mask.sum(axis=1)==0
    strict_reasons = dict(empty=tally(strict&empty),
                          no_required=tally(strict&~empty&(required==0)),
                          partial_required=tally(strict&~empty&(required==1)),
                          full_required=tally(strict&~empty&(required==2)))
    check(sum(strict_reasons.values())==tally(strict),'strict error partition')
    support = {}
    for k in SIZES:
        current = audit_prediction(fp[k],y,ideal,mask,c,scored['summary'][k])
        check(current['strict_vs_ideal']==grid[k]['changed_to_compact'] and
              grid[k]['deferred']==len(y)-ref['accepted'] and
              grid[k]['confirmed_correct']==ref['accepted_correct'] and
              grid[k]['correct']==ref['correct'] and grid[k]['near']==ref['near'],'adjusted archive')
        check(group_floor(fp[k],y)==common,'physical group drift')
        check(group_floor(fixed[k],y)==common,'fixed group drift')
        observed = audit_prediction(fixed[k],y,ideal,mask,c)
        check(observed['correct']==native[k]['correct'] and observed['ties']==native[k]['native']['ties']
              and abs(observed['top3_count']/len(y)-native[k]['top3'])<1.e-12,'Q29 counts')
        support[k] = dict(f32=current,q29=observed,maximum_deviation=distances[k],
            native_retrospective=retrospective(fixed[k],fp[k],wide[k],native[k],y),
            f32_vs_raw_q29=tally(fp[k].argmax(1)!=fixed[k].argmax(1)))
    predictions = np.stack([fp[k].argmax(1) for k in SIZES])
    changed = np.any(predictions!=predictions[0],axis=0)
    certain = [(rank(v)[1]>GAP)&(rank(v)[2]>GAP) for v in [ideal,*fp.values(),*fixed.values()]]
    check(all(np.array_equal(z,certain[0]) for z in certain),'accepted subset')
    check(not (changed&certain[0]).any(),'changed accepted winner')
    for v in [*fp.values(),*fixed.values()]:
        check(np.array_equal(rank(v)[2]<=GAP,rank(ideal)[2]==0),'near set differs from ideal ties')
    immediate = (ideal==ideal.max(axis=1,keepdims=True)).sum(axis=1)
    return dict(label_free=proof,protection=old,grouping=floors,ideal=ref,
                strict_reasons=strict_reasons,
                tie_limits=tie_ceiling(mask,ideal,y),
                raw=support,summary=dict(implications_changed_rows=tally(np.any(base!=mask,axis=1)),
                all_concepts_seen=int(tally(mask.sum(axis=0)>0)),no_flags=tally(mask.sum(axis=1)==0),
                ideal_max_tie_size=int(max(immediate)),candidate_ties_gt2=tally(immediate>2),
                disagree_between_scales=tally(changed),
                agree_on_accepted_decisions=tally(certain[0])))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('bench','program','results'):
        p.add_argument(k,type=Path)
    p.add_argument('--write',type=Path)
    args = p.parse_args()
    outcome = evaluate(args.bench,args.program,args.results)
    if args.write:
        args.write.write_text(json.dumps(outcome,allow_nan=False,indent=2,sort_keys=True)+'\n')
    else:
        check(json.loads((HERE/'findings.json').read_bytes())==outcome,'aggregate report')
    print('Verified concept grid, both arithmetic paths, and aggregate error accounting')
