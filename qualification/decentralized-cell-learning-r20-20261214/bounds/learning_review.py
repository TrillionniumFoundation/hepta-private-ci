"""Independent finite-class and retained shift accounting checks; no retraining."""
import argparse
from collections import Counter
import hashlib
from itertools import combinations, product
import json
from pathlib import Path
import sys


def encoded(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':')).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def truth_mask(values):
    return sum(int(v)<<i for i,v in enumerate(values))


def independent_families():
    rows = [tuple((i>>j)&1 for j in range(3)) for i in range(8)]
    base = {0,255}
    literals = {(j,b):tuple(int(row[j]==b) for row in rows) for j in range(3) for b in (0,1)}
    base |= {truth_mask(v) for v in literals.values()}
    for a,b in combinations(literals,2):
        if a[0] != b[0]:
            base |= {truth_mask([u and v for u,v in zip(literals[a],literals[b])]),
                     truth_mask([u or v for u,v in zip(literals[a],literals[b])])}
    common, extra = set(base), set()
    for signs in product((0,1),repeat=3):
        vals = [[int(row[j]==signs[j]) for j in range(3)] for row in rows]
        common.add(truth_mask([sum(v)>=2 for v in vals]))
        extra |= {truth_mask([all(v) for v in vals]),truth_mask([any(v) for v in vals])}
        for j in range(3):
            other = [i for i in range(3) if i!=j]
            common |= {truth_mask([v[j] or (v[other[0]] and v[other[1]]) for v in vals]),
                       truth_mask([v[j] and (v[other[0]] or v[other[1]]) for v in vals])}
    assert len(base)==32 and len(common)==88 and len(extra-common)==16
    return rows, common, common|extra


def main(args):
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(args.telecom))
    import consensus, sieve
    import numpy as np
    sources = {n:sha((args.telecom/n).read_bytes()) for n in
               ('consensus.py','sieve.py','bitfit.py','shift.py','repair.py','learn.py','compare.py')}
    rows, common, full = independent_families()
    x = np.asarray(rows,np.int64)
    y = np.asarray([[(target>>i)&1 for target in range(256)] for i in range(8)],np.int64)
    exact = sieve.train(x,y)
    predicted = x@exact[:-1]+exact[-1]>0
    feasible = set()
    nearest_histogram = Counter()
    for target in range(256):
        packet = consensus.summary(x,y[:,[target]])
        head = consensus.materialize(packet,3,1)
        if head is not None:
            assert truth_mask((x@head[:-1]+head[-1]>0).ravel())==target
            feasible.add(target)
        minimum = min((target^f).bit_count() for f in full)
        assert np.count_nonzero(predicted[:,target]!=y[:,target])==minimum
        nearest_histogram[minimum]+=1
    assert feasible==common

    # Existence-only summaries cannot identify minimum empirical disagreement.
    rows_a, labels_a = [],[]
    rows_b, labels_b = [],[]
    for bit in (0,1):
        for label,mass in ((0,5),(1,1)):
            rows_a += [[bit,bit,bit]]*mass
            labels_a += [label]*mass
            rows_b += [[bit,bit,bit]]*mass
            labels_b += [1-label]*mass
    xa,xb = np.asarray(rows_a,np.int64),np.asarray(rows_b,np.int64)
    ya,yb = np.asarray(labels_a,np.int64)[:,None],np.asarray(labels_b,np.int64)[:,None]
    packets = consensus.summary(xa,ya),consensus.summary(xb,yb)
    assert packets[0]==packets[1] and consensus.materialize(packets[0],3,1) is None
    wa,wb = sieve.train(xa,ya),sieve.train(xb,yb)
    pa,pb = (xa@wa[:-1]+wa[-1]>0).ravel(),(xb@wb[:-1]+wb[-1]>0).ravel()
    assert not pa.any() and pb.all()
    assert np.count_nonzero(pa!=ya.ravel())==np.count_nonzero(pb!=yb.ravel())==2

    saved = {}
    for name in ('consensus','speed','shift'):
        raw=(args.telecom/'evidence'/(name+'.json')).read_bytes()
        sources['evidence/'+name+'.json']=sha(raw)
        saved[name]=json.loads(raw)
    pooled = np.asarray(saved['consensus']['full'],np.int64)
    screened = np.asarray(saved['speed']['doubled_weights'],np.int64)
    assert pooled.shape==screened.shape==(22,14) and np.array_equal(pooled,screened)

    shift = saved['shift']
    assert shift['training']['clean']['usable']==47
    assert shift['training']['extension']['attempts']==shift['training']['extension']['kept']==158
    assert shift['models']['nominal']['n']==47 and shift['models']['augmented']['n']==47+158
    assert shift['unique']==205
    shift_checks = 0
    tradeoffs = {}
    for split,n in (('test',40),('extra',2171)):
        panel=shift[split]
        for mode in ('original','joint'):
            paired = {k.split('/')[1]:v for k,v in panel['paired'].items() if k.startswith(mode+'/')}
            assert sum(paired.values())==n and all(len(k)==4 and set(k)<={'0','1'} for k in paired)
            for label in ('nominal','augmented','reference'):
                whole=panel['counts'][mode+'/all/'+label]
                assert whole['n']==n and whole['clean']<=whole['success']<=n and whole['preserved']<=whole['success']
                if mode=='original':
                    assert whole['changed']==0 and whole['preserved']==whole['success']
                for categories in (('mms','data','service'),('new','seen')):
                    merged=Counter()
                    for category in categories:
                        merged.update(panel['counts'].get(mode+'/'+category+'/'+label,{}))
                    assert dict(merged)==whole
                    shift_checks+=1
                if label!='reference':
                    offset=0 if label=='nominal' else 2
                    assert sum(v*int(k[offset]) for k,v in paired.items())==whole['success']
                    assert sum(v*int(k[offset+1]) for k,v in paired.items())==whole['clean']
                    shift_checks+=2
            old=panel['counts'][mode+'/all/nominal']
            new=panel['counts'][mode+'/all/augmented']
            tradeoffs[split+'/'+mode]={k:new[k]-old[k] for k in ('success','clean','preserved','writes','extra','changed')}
    result=dict(schema='r20-independent-support-sieve-shift-review-v1',passed=True,sources=sources,
        reviewer_source_sha256=sha(Path(__file__).read_bytes()),numpy=np.__version__,
        independent_three_bit_common_functions=len(common),independent_three_bit_full_functions=len(full),
        all_three_bit_targets=256,consensus_exact_functions=len(feasible),sieve_nearest_error_histogram=dict(nearest_histogram),
        common_support_different_erm=dict(rows_per_panel=12,identical_packet_sha256=sha(packets[0]),
             minimum_disagreements=2,prediction_a='all-zero',prediction_b='all-one',consensus_zero_error_result=None),
        retained_heads_exact_equal=True,retained_head_shape=list(pooled.shape),
        retained_head_i64le_sha256=sha(pooled.astype('<i8').tobytes()),
        retained_shift_partition_and_pair_checks=shift_checks,retained_shift_tradeoffs=tradeoffs,
        data_isolation_method='source-review-and-retained-statistic-reconstruction',
        new_teacher_or_task_data=0,new_simulator_rollouts=0,new_native_compilations=0,
        general_algorithm_equivalence=False,global_node_consensus_proven=False)
    with args.output.open('xb') as stream:
        stream.write(encoded(result)+b'\n')
    print(json.dumps({k:result[k] for k in ('passed','independent_three_bit_common_functions',
                      'independent_three_bit_full_functions','sieve_nearest_error_histogram',
                      'retained_heads_exact_equal','retained_shift_partition_and_pair_checks','retained_shift_tradeoffs')}))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--telecom',type=lambda x:Path(x).resolve(),required=True)
    p.add_argument('--output',type=lambda x:Path(x).resolve(),required=True)
    main(p.parse_args())
