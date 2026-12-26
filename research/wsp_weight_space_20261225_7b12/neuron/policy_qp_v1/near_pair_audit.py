"""Post-query read-only two-row certificates; one predeclared posterior coordinate."""
import os
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name] = '1'
import io
import json
import math
import resource
import sys
import time
import zipfile
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def freeze():
    build = c.load(HERE/'BUILD_RECEIPT.json')
    p = dict(schema='hepta-policy159-near-pair-audit-contract-v1',source=c.pin(c.read(Path(__file__))),
        query_verification=c.pin(c.read(HERE/'INDEPENDENT_VERIFICATION.json')),input=build['input'],
        input_path=build['input_local_path'],selection='all opposite orientations of each unordered variable-block pair; top64 floating distance screens, exact verification of each retained pair',
        coefficient_weights='one for each of two inequalities',
        diagnostic_coordinate='RN_F64(2*learned_posterior-1), appended once to each continuation row; no fitting',
        candidate_count=64,chunk=64,source_of_labels='existing learned teacher only',
        new_worlds=0,new_parameters=0,new_QP_or_training=0,new_Actor=0,
        outcome='mechanism diagnostic and exact two-row witnesses, no generalization or promoted weights',
        output='/tmp/wsp-policy159-near-pairs-7b12-v1')
    c.save(HERE,'NEAR_PAIR_PROTOCOL.json',p)


def run():
    start = time.process_time()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(60,70))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    import numpy as np
    p = c.load(HERE/'NEAR_PAIR_PROTOCOL.json')
    c.read(Path(__file__),p['source'])
    c.read(HERE/'INDEPENDENT_VERIFICATION.json',p['query_verification'])
    with zipfile.ZipFile(io.BytesIO(c.read(Path(p['input_path']),p['input']))) as archive:
        metadata = json.loads(archive.read('META.json'))
        with np.load(io.BytesIO(archive.read('ARRAYS.npz')),allow_pickle=False) as z:
            data = {key:z[key] for key in z.files}
    block = lambda action:int(action) if int(action) in (1,2,3) else 0
    groups = {}
    exact_b = []
    for i,(n,a,b) in enumerate(zip(data['row'],data['winner'],data['other'])):
        a,b,n = int(a),int(b),int(n)
        left,right = block(a),block(b)
        assert left != right
        key = tuple(sorted((left,right)))
        orientation = 1 if left > right else -1
        groups.setdefault(key,{1:[],-1:[]})[orientation].append(i)
        exact_b.append(F(float(data['base'][n,b]))-F(float(data['base'][n,a])))
    bfloat = np.asarray([float(x) for x in exact_b])
    screened,retained = 0,[]
    for key,orientations in sorted(groups.items()):
        positive,negative = orientations[1],orientations[-1]
        factor = 1 if key[0] == 0 else 2
        if not positive or not negative:
            continue
        negative = np.asarray(negative,dtype=int)
        right_phi = data['phi'][data['row'][negative]]
        for first in range(0,len(positive),64):
            left_ids = np.asarray(positive[first:first+64],dtype=int)
            difference = data['phi'][data['row'][left_ids]][:,None,:]-right_phi[None,:,:]
            norm = factor*np.sum(difference*difference,axis=2)
            rhs = bfloat[left_ids,None]+bfloat[negative][None,:]
            valid = rhs > 0
            score = np.full_like(rhs,-np.inf)
            np.divide(rhs*rhs,norm,out=score,where=valid&(norm>0))
            score[valid&(norm==0)] = np.inf
            screened += score.size
            flat = score.ravel()
            best = np.argpartition(flat,-min(64,len(flat)))[-min(64,len(flat)):]
            for at in best:
                if flat[at] > 0:
                    ii,jj = np.unravel_index(int(at),score.shape)
                    retained.append((float(flat[at]),int(left_ids[ii]),int(negative[jj]),key,factor))
            retained = sorted(retained,key=lambda x:(-x[0],x[1],x[2]))[:64]
    radius = F(metadata['risk_protocol']['fit']['radius'])
    witnesses = []
    for screened_score,left,right,key,factor in retained:
        i,j = int(data['row'][left]),int(data['row'][right])
        difference = [F(float(a))-F(float(b)) for a,b in zip(data['phi'][i],data['phi'][j])]
        norm2 = factor*sum((x*x for x in difference),F(0))
        beta = exact_b[left]+exact_b[right]
        assert beta > 0
        old_excluded = beta*beta > radius*radius*norm2
        contrast_i = F(float(2*F(metadata['posterior'][i])-1))
        contrast_j = F(float(2*F(metadata['posterior'][j])-1))
        augmented_norm2 = norm2+factor*(contrast_i-contrast_j)**2
        next_excluded = beta*beta > radius*radius*augmented_norm2
        required2 = None if norm2 == 0 else beta*beta/norm2
        post_required2 = None if augmented_norm2 == 0 else beta*beta/augmented_norm2
        witnesses.append(dict(constraints=[left,right],source_rows=[i,j],origins=[metadata['origins'][i],metadata['origins'][j]],
            variable_pair=key,teacher=[int(data['teacher'][i]),int(data['teacher'][j])],
            beta=str(beta),coefficient_norm_squared=str(norm2),original_radius_excluded=old_excluded,
            required_radius_squared=None if required2 is None else str(required2),
            posterior_contrast_coordinate_radius_excluded=next_excluded,
            augmented_required_radius_squared=None if post_required2 is None else str(post_required2),
            H48_difference_norm_squared=str(sum((x*x for x in difference[:48]),F(0))),
            fee_difference=str(difference[49]),remaining_difference=str(difference[50]),
            shift_difference=str(difference[51]),scale_difference=str(difference[52]),
            learned_posterior_contrast_difference=str(contrast_i-contrast_j)))
    assert witnesses
    output = Path(p['output']);output.mkdir(parents=True,exist_ok=False)
    witness_pin = c.save(output,'PAIRS.private.json.gz',witnesses)
    maximum = max((F(x['required_radius_squared']) for x in witnesses if x['required_radius_squared'] is not None),default=F(0))
    report = dict(schema='hepta-policy159-near-pair-audit-v1',completed=True,
        protocol=c.pin(c.read(HERE/'NEAR_PAIR_PROTOCOL.json')),pairs_screened=screened,
        exact_pairs_verified=len(witnesses),pairs_excluding_original_radius=sum(x['original_radius_excluded'] for x in witnesses),
        same_pairs_still_excluding_after_one_posterior_contrast_coordinate=sum(x['posterior_contrast_coordinate_radius_excluded'] for x in witnesses),
        maximum_certified_required_radius_display=math.sqrt(float(maximum)),
        maximum_certified_required_radius_squared=str(maximum),private_witnesses=witness_pin,
        pair_variable_blocks=[list(key) for key in sorted(set(tuple(x['variable_pair']) for x in witnesses))],
        all_selected_pairs_same_fee=all(F(x['fee_difference'])==0 for x in witnesses),
        all_selected_pairs_same_remaining_horizon=all(F(x['remaining_difference'])==0 for x in witnesses),
        all_selected_pairs_same_risk_shift=all(F(x['shift_difference'])==0 for x in witnesses),
        all_selected_pairs_same_risk_scale=all(F(x['scale_difference'])==0 for x in witnesses),
        new_QP_queries=0,new_model_parameters=0,new_Actor_calls=0,new_head_forwards=0,
        new_gradients=0,new_worlds=0,CPU_seconds=time.process_time()-start,
        limitation='Adding one coordinate is only a per-witness algebraic diagnostic; no joint feasibility or model quality claim.')
    c.save(HERE,'NEAR_PAIR_RESULT.json',report)
    print(c.encoded(report).decode())


if __name__ == '__main__':
    if sys.argv[1:] == ['--freeze']:
        freeze()
    elif sys.argv[1:] == ['--run']:
        run()
    else:
        raise SystemExit('choose --freeze or --run')
