"""Complete journal/word-chain/cover audit; no numerical DP or forward replay."""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import time
import numpy as np

ROOT=Path(__file__).resolve().parent
PRIOR=Path('/tmp/hepta_affine_ray_bound_20261130')
sys.path.insert(0,str(PRIOR))
from pairwise_readback import owner,enc,pin
sys.path.insert(0,str(ROOT/'source'))
import read_inputs as R
import read_originals as I
import events as E

def word(v):return struct.pack('<d',float(v)).hex()
def unword(w):
    if type(w) is not str or len(w)!=16:raise ValueError('one complete binary64 word')
    raw=bytes.fromhex(w)
    if len(raw)!=8 or raw.hex()!=w:raise ValueError('canonical little-endian hex')
    value=struct.unpack('<d',raw)[0]
    if not math.isfinite(value):raise ValueError('finite saved value word')
    return value
def bitmask(row):return sum(1<<a for a,v in enumerate(row) if v)

def main():
    start=time.monotonic();cpu=time.process_time();counts=dict(original_frame_headers_authenticated=0,original_selected_frame_arrays_read=0)
    def budget():
        if time.process_time()-cpu>90 or time.monotonic()-start>110:raise TimeoutError('read-only whole-journal budget')
    prior_raw=(PRIOR/'PAIRWISE_COMPOSED_READBACK.json').read_bytes();prior=json.loads(prior_raw)
    best=I.fraction(prior['old_witness']);cover=[];rays=[];owners=[];work={};frames=0;value_words=0;mask_rows=0
    for ray in range(4):
        job=ROOT/'jobs'/f'ray_{ray}';p,m,r,cost=owner(job,0)
        config=json.loads(I.checked(job/'INPUTS.private.json',p['input_config']))
        data=R.load(config,p,counts,budget);a=data['arrays'];row=data['row'];offsets=data['offsets']
        if data['best']!=best or r['old_witness']!=prior['old_witness'] or r['predecessor_readback']!=pin(prior_raw):raise ValueError('unchanged original lower witness and parent composition')
        if r['status']!='COMPLETE' or not r['complete_parent_cover'] or r['completed_cells']!=p['expected_event_cells']:raise ValueError('complete fixed event run')
        if any(r['work'][k]!=0 for k in ('hidden_forwards','head_forwards','new_point_evaluations','neural_gradients','parameter_writes','fresh_worlds','entropy_draws','full_DP_replays')):
            raise ValueError('incremental bound-only scope')
        for k,v in r['work'].items():work[k]=work.get(k,0)+v
        journal=m['EVENTS.frames']
        if pin(journal)!=r['journal']:raise ValueError('complete journal pin')
        records=iter(E.frames(journal));header=next(records)
        request=json.loads((job/'REQUEST.private.json').read_bytes())
        if (header['stage']!='HEADER' or header['protocol_sha256']!=request['protocol_sha256'] or header['ray']!=ray
            or header['interval']!=p['interval_index'] or header['parent_artifact']!=row['artifact'] or header['parent_arrays']!=row['arrays']
            or (header['lo'],header['hi'])!=(row['lo'],row['hi']) or header['expected_cells']!=p['expected_event_cells']):raise ValueError('journal source and complete parent binding')
        parent_mask=a['possible'];mask=parent_mask.copy();values=a['values'].copy();wl=a['window_lower_keys'];wh=a['window_upper_keys']
        events=sorted({row['lo'],row['hi']+1}|set(map(int,wl[parent_mask]))|{int(k)+1 for k in wh[parent_mask]})
        if len(events)-1!=p['expected_event_cells']:raise ValueError('independent complete event census')
        scalar=json.loads(m['CELL_SUMMARIES.json']);observed=[];cursor=row['lo'];changed_words=0;changed_masks=0
        for index,record in enumerate(records):
            budget();frames+=1
            if (record['stage']!='CELL' or record['index']!=index or record['lo']!=cursor
                or (record['lo'],record['hi'])!=(events[index],events[index+1]-1)):raise ValueError('every exact nonoverlapping event cell')
            seen=set()
            for state,old,new in record['mask_changes']:
                if type(state) is not int or not 0<=state<len(mask) or state in seen or old!=bitmask(mask[state]):raise ValueError('mask old-word chain')
                seen.add(state)
                if type(new) is not int or not 0<new<64 or old==new:raise ValueError('six legal changed bits')
                mask[state]=[(new>>a)&1==1 for a in range(6)];changed_masks+=1
            if not np.all(mask.any(axis=1)) or np.any(mask&~parent_mask):raise ValueError('nonempty parent subset')
            for key in (record['lo'],record['hi']):
                expected=parent_mask&(wl<=key)&(key<=wh)
                if not np.array_equal(mask,expected):raise ValueError('all-state common-alpha mask at both exact boundaries')
            worlds=set()
            for change in record['world_updates']:
                wi=change['world']
                if type(wi) is not int or not 0<=wi<32 or wi in worlds:raise ValueError('one incremental record per changed world')
                worlds.add(wi);lo,hi=offsets[wi:wi+2];g=data['graphs'][wi];rank={node:k for k,node in enumerate(g['order'])};last_rank=len(rank);nodes=set()
                for node,old,new in change['value_changes']:
                    if type(node) is not int or not 0<=node<hi-lo or node in nodes or rank[node]>=last_rank:raise ValueError('unique reverse-topological value changes')
                    nodes.add(node);last_rank=rank[node]
                    if word(values[lo+node])!=old or old==new:raise ValueError('complete binary64 value old-word chain')
                    v=unword(new)
                    if v>float(a['values'][lo+node]):raise ValueError('every changed value under fixed parent')
                    values[lo+node]=v;changed_words+=1
            expected_worlds={int(np.searchsorted(offsets,state,side='right')-1) for state,_,_ in record['mask_changes']}
            if worlds!=expected_worlds:raise ValueError('every and only changed world updated')
            initial=[float(values[offsets[wi]+g['initial']]) for wi,g in enumerate(data['graphs'])]
            if [word(v) for v in initial]!=record['initial_words']:raise ValueError('all32 saved initial words reconstructed')
            mean=sum(map(F,initial),F())/32;upper=min(mean,I.fraction(row['effective_upper']))
            ambiguous=int(np.sum(np.sum(mask,axis=1)>1))
            if (mean!=I.fraction(record['mean_upper']) or upper!=I.fraction(record['effective_upper'])
                or ambiguous!=record['ambiguous_rows'] or record['all_state_masks_singleton']!=(ambiguous==0)
                or record['dominated_by_old_witness']!=(upper<=best)):raise ValueError('exact reconstructed mean, mask and bound')
            for point in data['points']:
                if ((point['point_index']==0 or point['ray']==ray) and record['lo']<=point['key']<=record['hi']
                    and I.fraction(point['objective'])>upper):raise ValueError('all old witnesses enclosed')
            obs=dict(index=index,lo=record['lo'],hi=record['hi'],mean_upper=mean,effective_upper=upper,ambiguous_rows=ambiguous,dominated_by_old_witness=upper<=best)
            if enc(obs)!=scalar[index]:raise ValueError('every scalar summary binds journal')
            observed.append(obs);cursor=record['hi']+1
        if (cursor!=row['hi']+1 or len(observed)!=p['expected_event_cells'] or len(scalar)!=len(observed)
            or changed_words!=r['work']['incremental_value_words_changed'] or changed_masks!=r['work']['incremental_mask_updates_completed']):raise ValueError('whole source-owned cover and delta accounting')
        upper=max(x['effective_upper'] for x in observed)
        maxima=[x for x in observed if x['effective_upper']==upper]
        if (upper!=I.fraction(r['new_parent_upper']) or enc(maxima)!=r['maximal_cells']
            or r['remaining_cells']!=sum(x['effective_upper']>best for x in observed)
            or r['singleton_cells']!=sum(x['ambiguous_rows']==0 for x in observed)):raise ValueError('complete recorded sweep aggregate')
        cover.append(dict(ray=ray,lo=row['lo'],hi=row['hi'],upper=enc(upper)))
        rays.append(dict(ray=ray,interval=p['interval_index'],cells=len(observed),upper=upper,upper_float=float(upper),
            maximal_cells=len(maxima),singleton_cells=r['singleton_cells'],changed_value_words=changed_words,changed_mask_rows=changed_masks,
            journal=r['journal'],archive=cost['archive']))
        owners.append(dict(ray=ray,**cost));value_words+=changed_words;mask_rows+=changed_masks
    retained=[x for x in prior['intervals'] if x['dominated']]
    if len(retained)!=16:raise ValueError('all16 unchanged dominated parent bounds')
    for x in retained:
        if I.fraction(x['upper'])>best:raise ValueError('prior exact domination')
        cover.append(dict(ray=x['ray'],lo=x['lo'],hi=x['hi'],upper=x['upper']))
    I.validate_cover(cover)
    if sorted((x['ray'],x['lo'],x['hi']) for x in cover)!=sorted((x['ray'],x['lo'],x['hi']) for x in prior['intervals']):raise ValueError('exact same complete original four-ray key domain')
    upper=max(I.fraction(x['upper']) for x in cover)
    if upper<best:raise ArithmeticError('upper below attained original lower bound')
    result=dict(schema='hepta-complete-four-ray-event-certificate-v1',status='COMPLETE_CONDITIONAL_CERTIFICATE',
        four_ray_global_optimality_proved=(upper==best),unrestricted147_global_optimality=False,
        conditional_original_numeric_premises=True,original_worlds=32,complete_original_parent_intervals=20,
        unchanged_dominated_parents=16,refined_parents=4,event_cells=frames,old_witness=best,new_upper=upper,
        exact_gap=upper-best,old_witness_float=float(best),new_upper_float=float(upper),gap_float=float(upper-best),
        rays=rays,changed_value_words_verified=value_words,changed_mask_rows_verified=mask_rows,whole_owners=owners,work=work,
        inclusive_science_owner_cpu_seconds=sum(x['external']['waited_cpu_seconds'] for x in owners),
        readback_cpu_seconds=time.process_time()-cpu,readback_wall_seconds=time.monotonic()-start,
        readback_new_DP_or_forward_or_optimizer_calls=0,new_parameters=0,new_candidates=0,fresh_generalization=False,
        production_adoptions=0,prior_complete_composition=pin(prior_raw),
        scope='All nonnegative finite binary64 alpha in[0,1] on four original represented-head rays over32 original GEN worlds; same protectedB and original numeric/source premises.')
    with (ROOT/'COMPLETE_READBACK.json').open('xb') as f:f.write((json.dumps(enc(result),sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps({k:result[k] for k in ('status','four_ray_global_optimality_proved','event_cells','unchanged_dominated_parents','changed_value_words_verified','changed_mask_rows_verified','old_witness_float','new_upper_float','gap_float','inclusive_science_owner_cpu_seconds','readback_cpu_seconds','readback_wall_seconds')},sort_keys=True))

if __name__=='__main__':main()
