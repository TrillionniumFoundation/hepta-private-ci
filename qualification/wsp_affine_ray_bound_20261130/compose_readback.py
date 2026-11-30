"""Read all six finished owners and compose the complete original 20-cell cover."""
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import zipfile
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'source'))
import read_originals as I


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def fraction(v):
    return F(int(v['numerator']), int(v['denominator']))


def encode(v):
    if isinstance(v, F): return dict(numerator=str(v.numerator), denominator=str(v.denominator))
    if isinstance(v, dict): return {str(k): encode(x) for k,x in v.items()}
    if isinstance(v, list): return [encode(x) for x in v]
    return v


def main():
    started=time.monotonic(); costs=[]; cover=[]; totals={}; world_graphs=[]
    protocol=json.loads((ROOT/'public/PROTOCOL_RAY_0.json').read_bytes())
    config=json.loads((ROOT/'INPUTS.private.json').read_bytes())
    bodies={k:I.checked(config[k],v) for k,v in protocol['original_inputs'].items()}
    for i in range(32): world_graphs.append(json.loads(gzip.decompress(bodies[f'graph_{i:02}'])))
    observations=[]; frontier=None; coefficients=0; verified_members=0; verified_arrays=0
    for phase, rays in [('jobs',range(4)),('continuation_jobs',[0,2])]:
        for ray in rays:
            job=ROOT/phase/f'ray_{ray}'
            request_raw=(job/'REQUEST.private.json').read_bytes();request=json.loads(request_raw)
            source_protocol=(Path(request['source_root'])/'PROTOCOL.json').read_bytes()
            p=json.loads(source_protocol)
            final=json.loads((job/'owner/OWNED_FINAL.json').read_bytes())
            external=json.loads((job/'EXTERNAL_EXIT.json').read_bytes());q=final['process']
            expected=1 if phase=='jobs' and ray in [0,2] else 0
            if (final['request_sha256']!=pin(request_raw)['sha256'] or external['request_sha256']!=pin(request_raw)['sha256']
                    or request['protocol_sha256']!=pin(source_protocol)['sha256']
                    or final['protocol_sha256']!=request['protocol_sha256']
                    or not q['cleanup_certain'] or not q['child_reaped'] or not q['all_children_absent_echild']
                    or not q['scientific_cost_complete'] or q['unexpected_descendants'] or q['timed_out']
                    or q['child_exit_code']!=expected or external['exit_code']!=expected
                    or external['signal'] is not None or not external['child_reaped']
                    or external['waited_cpu_seconds']>120 or external['wall_seconds']>150
                    or final['readback_error'] is not None):
                raise ValueError('complete source-bound owner and external exit')
            for n,v in p['source_files'].items(): I.checked(Path(request['source_root'])/n,v)
            archive=(job/'owner/RESULTS.zip').read_bytes()
            if pin(archive)!={k:final['archive'][k] for k in ('bytes','sha256')}:raise ValueError('whole owner archive')
            with zipfile.ZipFile(io.BytesIO(archive)) as z:
                manifest=json.loads(z.read('ARTIFACT_MEMBERS.json'));names=z.namelist()
                if len(names)!=len(set(names)) or set(names)!=set(manifest)|{'ARTIFACT_MEMBERS.json'}:raise ValueError('whole member set')
                for n,v in manifest.items():
                    data=z.read(n)
                    if pin(data)!=v or data!=(job/'owner/science'/n).read_bytes():raise ValueError('member CRC/SHA and standalone bytes')
                    verified_members+=1
                r=json.loads(z.read('RESULT.json'))
                if (r['status']!='FAILED' if expected else r['status']!='COMPLETE'):raise ValueError('original terminal status')
                if expected and (r['error']['type']!='TimeoutError' or r['error']['message']!='frozen bound-only budget'):raise ValueError('identified original failure')
                if frontier is None:frontier=r['old_frontier']
                if r['old_frontier']!=frontier:raise ValueError('same complete original frontier')
                if any(r['work'][k]!=0 for k in ('new_point_evaluations','hidden_forwards','neural_gradients','parameter_writes','fresh_worlds','entropy_draws')):
                    raise ValueError('bound-only scope')
                for k,v in r['work'].items():totals[k]=totals.get(k,0)+v
                coefficients+=r['work'].get('coefficient_worlds_retained',0)
                first=7 if phase=='continuation_jobs' else 0
                expected_count=1 if phase=='continuation_jobs' else 7 if expected else 2
                if len(r['intervals'])!=expected_count:raise ValueError('complete retained prefix or continuation')
                for i,row in enumerate(r['intervals'],first):
                    raw=z.read(f'INTERVAL_{i:02}.npz')
                    if pin(raw)!=row['artifact'] or json.loads(z.read(f'INTERVAL_{i:02}.json'))!=row:raise ValueError('interval scalar/archive')
                    with np.load(io.BytesIO(raw),allow_pickle=False) as arrays:
                        if set(arrays.files)!=set(row['arrays']):raise ValueError('complete array names')
                        a={k:arrays[k] for k in arrays.files}
                    for n,v in row['arrays'].items():
                        arr=a[n];actual=dict(shape=list(arr.shape),dtype=arr.dtype.str,bytes=arr.nbytes,sha256=I.sha(arr.tobytes()))
                        if actual!=v:raise ValueError('retained array words')
                        verified_arrays+=1
                    if not np.all(a['lower_q']<=a['upper_q']) or not np.isfinite(a['lower_q']).all() or not np.isfinite(a['upper_q']).all():raise ValueError('finite ordered Q bounds')
                    if not np.all(a['new_values']<=a['old_box_values']):raise ValueError('complete saved monotone DP values')
                    offsets=a['offsets'];old_values=[];new_values=[]
                    if offsets.shape!=(33,) or int(offsets[0])!=0 or int(offsets[-1])!=14413:raise ValueError('complete32-world offsets')
                    for wi,g in enumerate(world_graphs):
                        lo,hi=map(int,offsets[wi:wi+2]);m=np.asarray(g['masks'],dtype=bool)
                        if hi-lo!=len(g['states']) or a['possible'][lo:hi].shape!=m.shape:raise ValueError('original state shapes')
                        if np.any(a['possible'][lo:hi]&~m) or not np.all(a['possible'][lo:hi].any(axis=1)):raise ValueError('legal nonempty action supersets')
                        idx=lo+g['initial'];old_values.append(F(float(a['old_box_values'][idx])));new_values.append(F(float(a['new_values'][idx])))
                    old_mean=sum(old_values,F())/32;new_mean=sum(new_values,F())/32
                    if old_mean!=fraction(row['old_box_recomputed_upper']) or new_mean!=fraction(row['correlated_intersection_upper']):raise ValueError('exact aggregate from original saved DP words')
                    effective=min(old_mean,new_mean,fraction(row['old_recorded_upper']))
                    if effective!=fraction(row['effective_upper']):raise ValueError('effective bound')
                    cover.append(dict(ray=ray,lo=row['lo'],hi=row['hi'],upper=encode(effective)))
                    observations.append(dict(ray=ray,interval_index=i,lo=row['lo'],hi=row['hi'],effective_upper=effective,
                        upper_float=float(effective),prior_upper=fraction(row['old_recorded_upper']),
                        dominated=row['dominated_by_existing_witness'],possible_before=row['possible_actions_before'],possible_after=row['possible_actions_after'],
                        source_phase=phase,artifact=row['artifact']))
            costs.append(dict(phase=phase,ray=ray,external=external,archive=final['archive'],terminal=final['terminal']))
    I.validate_cover(cover)
    if sorted((x['ray'],x['lo'],x['hi']) for x in cover)!=sorted((x['ray'],x['lo'],x['hi']) for x in frontier['pending']):raise ValueError('unchanged complete original cover')
    best=fraction(frontier['best']['objective']);old_upper=max(fraction(x['upper']) for x in frontier['pending']);new_upper=max(fraction(x['upper']) for x in cover)
    if not best<=new_upper<=old_upper or coefficients!=128:raise ValueError('global enclosure and retained coefficient coverage')
    for x in observations:
        if x['dominated']!=(x['effective_upper']<=best):raise ValueError('domination by unchanged original witness')
    result=dict(schema='hepta-shared-alpha-composed-cover-v1',status='COMPLETE_BOUND_COVER',
        prior_failed_owners_retained=2,successful_original_owners=2,successful_continuation_owners=2,
        original_intervals=20,verified_intervals=len(observations),verified_member_files=verified_members,verified_arrays=verified_arrays,
        coefficient_worlds_retained=coefficients,old_witness=best,old_upper=old_upper,new_upper=new_upper,
        old_gap=old_upper-best,new_gap=new_upper-best,gap_reduction_fraction=(old_upper-new_upper)/(old_upper-best),
        old_witness_float=float(best),old_upper_float=float(old_upper),new_upper_float=float(new_upper),
        new_gap_float=float(new_upper-best),gap_reduction_percent=float((old_upper-new_upper)/(old_upper-best)*100),
        dominated_intervals=sum(x['dominated'] for x in observations),remaining_intervals=sum(not x['dominated'] for x in observations),
        intervals=observations,work_sum=totals,costs=costs,
        inclusive_science_owner_cpu_seconds=sum(x['external']['waited_cpu_seconds'] for x in costs),
        reader_cpu_seconds=time.process_time(),reader_wall_seconds=time.monotonic()-started,
        reader_new_DP_calls=0,reader_new_head_or_hidden_calls=0,global147_optimality=False,
        four_ray_optimality=False,new_candidate_quality_gain=False,production_adoptions=0,
        limitations=['Conditional on the pinned literal49 RN-gradual source and the original ordered-DP model.',
            'An upper bound on four original rays over32 historical GEN worlds, not arbitrary Q147 or prospective gain.',
            'The two failed original jobs remain failed. All their costs and completed artifacts are retained.'])
    raw=(json.dumps(encode(result),sort_keys=True,indent=2)+'\n').encode()
    with (ROOT/'COMPOSED_READBACK.json').open('xb') as f:f.write(raw)
    print(json.dumps({k:result[k] for k in ['status','verified_intervals','verified_member_files','verified_arrays','old_witness_float','old_upper_float','new_upper_float','new_gap_float','gap_reduction_percent','dominated_intervals','remaining_intervals','inclusive_science_owner_cpu_seconds','reader_cpu_seconds','reader_wall_seconds']},sort_keys=True))


if __name__=='__main__':main()
