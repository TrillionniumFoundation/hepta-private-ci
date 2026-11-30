"""Independent complete-byte composition; no model/score/DP/optimizer execution."""
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import zipfile
import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'pairwise_repaired_source'))
import read_context as C
import read_originals as I

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def enc(x):
    if isinstance(x,F):return dict(numerator=str(x.numerator),denominator=str(x.denominator))
    if isinstance(x,dict):return {str(k):enc(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [enc(v) for v in x]
    return x

def owner(job,expected):
    request_raw=(job/'REQUEST.private.json').read_bytes();request=json.loads(request_raw)
    protocol_raw=(Path(request['source_root'])/'PROTOCOL.json').read_bytes();p=json.loads(protocol_raw)
    final_raw=(job/'owner/OWNED_FINAL.json').read_bytes();final=json.loads(final_raw)
    external_raw=(job/'EXTERNAL_EXIT.json').read_bytes();external=json.loads(external_raw)
    q=final['process']
    if (final['request_sha256']!=pin(request_raw)['sha256'] or external['request_sha256']!=pin(request_raw)['sha256']
        or request['protocol_sha256']!=pin(protocol_raw)['sha256'] or final['protocol_sha256']!=request['protocol_sha256']
        or final['terminal']!=('FAILED' if expected else 'SUCCEEDED') or final['scientific_complete']!=(expected==0)
        or not q['cleanup_certain'] or not q['child_reaped'] or not q['all_children_absent_echild']
        or not q['scientific_cost_complete'] or q['unexpected_descendants'] or q['timed_out']
        or q['child_exit_code']!=expected or external['exit_code']!=expected
        or external['signal'] is not None or not external['child_reaped']
        or external['waited_cpu_seconds']>120 or external['wall_seconds']>150
        or final['readback_error'] is not None):raise ValueError('whole owner/source/exit identity')
    for n,v in p['source_files'].items():I.checked(Path(request['source_root'])/n,v)
    raw=(job/'owner/RESULTS.zip').read_bytes()
    if pin(raw)!={k:final['archive'][k] for k in ('bytes','sha256')}:raise ValueError('whole archive')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        manifest=json.loads(z.read('ARTIFACT_MEMBERS.json'));names=z.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(manifest)|{'ARTIFACT_MEMBERS.json'} or len(names)!=final['archive']['members']:
            raise ValueError('whole member set')
        members={}
        for n,v in manifest.items():
            b=z.read(n)
            if pin(b)!=v or b!=(job/'owner/science'/n).read_bytes():raise ValueError('CRC/SHA and standalone member')
            members[n]=b
    result=json.loads(members['RESULT.json'])
    if result['status']!=('FAILED' if expected else 'COMPLETE'):raise ValueError('science terminal')
    return p,members,result,dict(protocol=pin(protocol_raw),request=pin(request_raw),owner=pin(final_raw),external_pin=pin(external_raw),archive=pin(raw),external=external,terminal=final['terminal'],member_files=len(members))

def main():
    started=time.monotonic();cpu0=time.process_time();work=dict(original_frame_headers_authenticated=0,original_selected_frame_arrays_read=0)
    def budget():
        if time.process_time()-cpu0>90 or time.monotonic()-started>110:raise TimeoutError('read-only complete composition budget')
    costs=[];failures=[];observations=[];cover=[];arrays_checked=0;frontier=None
    for ray in range(4):
        p,m,r,cost=owner(ROOT/'pairwise_jobs'/f'ray_{ray}',1)
        if r['error']['type']!='ModuleNotFoundError' or r['intervals'] or any(r['work'].values()):raise ValueError('prior import-only failure exactly')
        failures.append(dict(ray=ray,error=r['error'],**cost))
    for ray in range(4):
        job=ROOT/'pairwise_repair1_jobs'/f'ray_{ray}'
        p,m,r,cost=owner(job,0);costs.append(dict(ray=ray,**cost))
        config=json.loads(I.checked(job/'INPUTS.private.json',p['input_config']))
        worlds,coeff,offsets,prior,old,points=C.load(config,p,work,budget)
        del coeff
        if frontier is None:frontier=old
        if old!=frontier or r['old_frontier']!=old or r['ray_index']!=ray or len(r['intervals'])!=len(prior):raise ValueError('same complete frontier')
        for k in ('new_point_evaluations','new_affine_coefficient_builds','hidden_forwards','head_forwards','neural_gradients','parameter_writes','fresh_worlds','entropy_draws'):
            if r['work'][k]!=0:raise ValueError('bound-only scope')
        for old_item,row in zip(prior,r['intervals']):
            index=row['index'];previous=old_item['row'];before=old_item['arrays']
            if index!=old_item['index'] or (row['lo'],row['hi'])!=(previous['lo'],previous['hi']):raise ValueError('unchanged interval')
            raw=m[f'INTERVAL_{index:02}.npz']
            if pin(raw)!=row['artifact'] or json.loads(m[f'INTERVAL_{index:02}.json'])!=row:raise ValueError('complete interval scalar/payload')
            with np.load(io.BytesIO(raw),allow_pickle=False) as z:a={k:z[k] for k in z.files}
            if set(a)!=set(row['arrays']):raise ValueError('complete array set')
            for n,spec in row['arrays'].items():
                ar=a[n]
                if dict(shape=list(ar.shape),dtype=ar.dtype.str,bytes=ar.nbytes,sha256=I.sha(ar.tobytes()))!=spec:raise ValueError('array word identity')
                arrays_checked+=1
            mask=a['possible'];wl=a['window_lower_keys'];wh=a['window_upper_keys'];value=a['values']
            if (a['offsets'].tolist()!=offsets or mask.dtype!=np.dtype(bool) or mask.shape!=(14413,6)
                or wl.dtype!=np.dtype('<i8') or wh.dtype!=np.dtype('<i8') or wl.shape!=mask.shape or wh.shape!=mask.shape
                or value.dtype!=np.dtype('<f8') or value.shape!=(14413,) or not np.isfinite(value).all()
                or np.any(mask&~before['possible']) or not np.all(mask.any(axis=1))
                or not np.all(value<=before['new_values'])
                or not np.all(wl[~mask]==-1) or not np.all(wh[~mask]==-1)
                or not np.all((row['lo']<=wl[mask])&(wl[mask]<=wh[mask])&(wh[mask]<=row['hi']))):raise ValueError('window/mask/monotone/value layout')
            initial=[];changed=0;events={row['lo'],row['hi']+1}
            for wi,w in enumerate(worlds):
                lo,hi=offsets[wi:wi+2];legal=np.asarray(w['graph']['masks'],dtype=bool)
                if np.any(mask[lo:hi]&~legal):raise ValueError('legal mask')
                identical=np.array_equal(mask[lo:hi],before['possible'][lo:hi])
                if identical and value[lo:hi].tobytes()!=before['new_values'][lo:hi].tobytes():raise ValueError('unchanged mask exact value reuse')
                changed+=not identical;initial.append(F(float(value[lo+w['graph']['initial']])))
            for k in wl[mask]:events.add(int(k))
            for k in wh[mask]:events.add(int(k)+1)
            mean=sum(initial,F())/32;prior_upper=I.fraction(previous['effective_upper']);effective=min(mean,prior_upper)
            if (mean!=I.fraction(row['common_alpha_upper']) or prior_upper!=I.fraction(row['prior_upper']) or effective!=I.fraction(row['effective_upper'])
                or int(before['possible'].sum()-mask.sum())!=row['actions_pruned'] or row['new_world_DPs']!=changed or row['reused_world_DPs']!=32-changed):raise ValueError('bound/count composition')
            best=I.fraction(old['best']['objective'])
            if row['dominated_by_old_witness']!=(effective<=best):raise ValueError('old witness domination')
            for point in points:
                if ((point['point_index']==0 or point['ray']==ray) and row['lo']<=point['key']<=row['hi'] and I.fraction(point['objective'])>effective):raise ValueError('all17 old point guards')
            cover.append(dict(ray=ray,lo=row['lo'],hi=row['hi'],upper=enc(effective)))
            observations.append(dict(ray=ray,index=index,lo=row['lo'],hi=row['hi'],upper=effective,upper_float=float(effective),prior_upper=prior_upper,
                dominated=effective<=best,event_cells=len(events)-1,artifact=row['artifact'],actions_pruned=row['actions_pruned'],new_world_DPs=changed,reused_world_DPs=32-changed))
        budget()
    I.validate_cover(cover)
    best=I.fraction(frontier['best']['objective']);original_upper=max(I.fraction(x['upper']) for x in frontier['pending'])
    prior_upper=max(x['prior_upper'] for x in observations);upper=max(x['upper'] for x in observations)
    if not best<=upper<=prior_upper<=original_upper:raise ValueError('whole cover upper/lower')
    old_summary=json.loads((ROOT/'COMPOSED_READBACK.json').read_bytes())
    if I.fraction(old_summary['new_upper'])!=prior_upper or I.fraction(old_summary['old_witness'])!=best:raise ValueError('previous complete composition')
    result=dict(schema='hepta-common-alpha-rival-composed-readback-v1',status='COMPLETE_BOUND_COVER',intervals=observations,
        old_witness=best,original_upper=original_upper,prior_upper=prior_upper,new_upper=upper,new_gap=upper-best,
        old_witness_float=float(best),prior_upper_float=float(prior_upper),new_upper_float=float(upper),new_gap_float=float(upper-best),
        original_gap_reduction_percent=float(100*(original_upper-upper)/(original_upper-best)),
        intervals_verified=len(observations),arrays_verified=arrays_checked,remaining_intervals=sum(not x['dominated'] for x in observations),
        remaining_event_cells=sum(x['event_cells'] for x in observations if not x['dominated']),
        actions_pruned=sum(x['actions_pruned'] for x in observations),new_world_DPs=sum(x['new_world_DPs'] for x in observations),reused_world_DPs=sum(x['reused_world_DPs'] for x in observations),
        successful_owners=costs,prior_import_failures=failures,
        successful_science_owner_cpu_seconds=sum(x['external']['waited_cpu_seconds'] for x in costs),
        prior_import_failure_cpu_seconds=sum(x['external']['waited_cpu_seconds'] for x in failures),
        previous_stage_science_owner_cpu_seconds=old_summary['inclusive_science_owner_cpu_seconds'],
        readback_work=work,reader_cpu_seconds=time.process_time()-cpu0,reader_wall_seconds=time.monotonic()-started,
        reader_new_DP_or_forward_or_optimizer_calls=0,new_candidate=False,global147_optimality=False,four_ray_optimality=False,production_adoptions=0,
        conditional_pinned_numeric_source=True,prior_complete_readback=pin((ROOT/'COMPOSED_READBACK.json').read_bytes()))
    with (ROOT/'PAIRWISE_COMPOSED_READBACK.json').open('xb') as f:f.write((json.dumps(enc(result),sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps({k:result[k] for k in ('status','intervals_verified','arrays_verified','remaining_intervals','remaining_event_cells','actions_pruned','new_world_DPs','reused_world_DPs','old_witness_float','prior_upper_float','new_upper_float','new_gap_float','original_gap_reduction_percent','successful_science_owner_cpu_seconds','prior_import_failure_cpu_seconds','reader_cpu_seconds','reader_wall_seconds')},sort_keys=True))

if __name__=='__main__':main()
