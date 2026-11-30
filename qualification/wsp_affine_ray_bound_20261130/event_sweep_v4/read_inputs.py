"""Read rival artifacts; no standalone H/model load or parameter-array decode.

Full ray-frame CRC authentication can read opaque embedded payload bytes.
"""
from fractions import Fraction as F
import gzip
import io
import json
from pathlib import Path
import zipfile
import numpy as np
import read_originals as I

def pin(raw):return dict(bytes=len(raw),sha256=I.sha(raw))

def load(config,p,work,budget):
    if set(config)!=set(p['inputs']):raise ValueError('complete fixed input roles')
    bodies={k:I.checked(path,p['inputs'][k]) for k,path in config.items()};budget()
    prior=json.loads(bodies['protocol']);request=json.loads(bodies['request'])
    final=json.loads(bodies['owner']);external=json.loads(bodies['external']);process=final['process']
    if (pin(bodies['protocol'])['sha256']!=request['protocol_sha256'] or final['protocol_sha256']!=request['protocol_sha256']
        or pin(bodies['request'])['sha256']!=final['request_sha256'] or external['request_sha256']!=final['request_sha256']
        or prior['ray_index']!=p['ray_index'] or prior['repair_revision']!=1
        or final['terminal']!='SUCCEEDED' or not final['scientific_complete'] or final['readback_error'] is not None
        or not process['cleanup_certain'] or not process['child_reaped'] or not process['all_children_absent_echild']
        or not process['scientific_cost_complete'] or process['unexpected_descendants'] or process['timed_out']
        or process['child_exit_code']!=0 or external['exit_code']!=0 or external['signal'] is not None
        or not external['child_reaped'] or external['waited_cpu_seconds']>120 or external['wall_seconds']>150
        or pin(bodies['archive'])!={k:final['archive'][k] for k in ('bytes','sha256')}):raise ValueError('whole successful predecessor owner')
    if prior['source_files']!=p['prior_source_files']:raise ValueError('pinned predecessor mathematical source')
    for name,spec in prior['source_files'].items():
        I.checked(Path(request['source_root'])/name,spec)
        work['predecessor_source_files_authenticated']=work.get('predecessor_source_files_authenticated',0)+1
    with zipfile.ZipFile(io.BytesIO(bodies['archive'])) as z:
        names=z.namelist();manifest=json.loads(z.read('ARTIFACT_MEMBERS.json'))
        if len(names)!=len(set(names)) or set(names)!=set(manifest)|{'ARTIFACT_MEMBERS.json'} or len(names)!=final['archive']['members']:
            raise ValueError('complete predecessor member set')
        members={}
        for n,spec in manifest.items():
            raw=z.read(n)
            if pin(raw)!=spec:raise ValueError('complete predecessor CRC/SHA')
            members[n]=raw;work['predecessor_members_authenticated']=work.get('predecessor_members_authenticated',0)+1;budget()
    result=json.loads(members['RESULT.json'])
    if result['status']!='COMPLETE' or result['ray_index']!=p['ray_index']:raise ValueError('complete predecessor science')
    for key in ('new_point_evaluations','new_affine_coefficient_builds','hidden_forwards','head_forwards','neural_gradients','parameter_writes','fresh_worlds','entropy_draws'):
        if result['work'][key]!=0:raise ValueError('bound-only predecessor')
    composed=json.loads(bodies['composed_readback'])
    if (composed['status']!='COMPLETE_BOUND_COVER' or composed['intervals_verified']!=20 or composed['remaining_intervals']!=4
        or composed['remaining_event_cells']!=2579):raise ValueError('complete previous four-ray composition')
    old=result['old_frontier'];I.validate_cover(old['pending'])
    best=I.fraction(old['best']['objective'])
    if best!=I.fraction(composed['old_witness']) or old['best']['head_sha256']!=p['old_witness_head_sha256']:
        raise ValueError('unchanged authenticated original lower witness')
    intervals=result['intervals'];chosen=[x for x in intervals if x['index']==p['interval_index']]
    if len(chosen)!=1:raise ValueError('one fixed original interval')
    row=chosen[0]
    c=[x for x in composed['intervals'] if x['ray']==p['ray_index'] and x['index']==p['interval_index']]
    if (len(c)!=1 or c[0]['dominated'] or row['dominated_by_old_witness']
        or row['artifact']!=c[0]['artifact'] or I.fraction(row['effective_upper'])!=I.fraction(c[0]['upper'])
        or c[0]['event_cells']!=p['expected_event_cells'] or (row['lo'],row['hi'])!=(p['lo'],p['hi'])):
        raise ValueError('fixed unresolved parent identity')
    data=members[f"INTERVAL_{p['interval_index']:02}.npz"]
    if pin(data)!=row['artifact'] or json.loads(members[f"INTERVAL_{p['interval_index']:02}.json"])!=row:raise ValueError('selected original artifact')
    with np.load(io.BytesIO(data),allow_pickle=False) as z:a={n:z[n] for n in z.files}
    if set(a)!=set(row['arrays']):raise ValueError('complete predecessor array set')
    for n,spec in row['arrays'].items():
        ar=a[n]
        if dict(shape=list(ar.shape),dtype=ar.dtype.str,bytes=ar.nbytes,sha256=I.sha(ar.tobytes()))!=spec:raise ValueError('original array words')
    offsets=a['offsets'];mask=a['possible'];values=a['values'];wl=a['window_lower_keys'];wh=a['window_upper_keys']
    if (offsets.dtype!=np.dtype('<i8') or offsets.shape!=(33,) or int(offsets[0])!=0 or int(offsets[-1])!=14413
        or mask.dtype!=np.dtype(bool) or mask.shape!=(14413,6) or not np.all(mask.any(axis=1))
        or values.dtype!=np.dtype('<f8') or values.shape!=(14413,) or not np.isfinite(values).all()
        or wl.dtype!=np.dtype('<i8') or wh.dtype!=np.dtype('<i8') or wl.shape!=mask.shape or wh.shape!=mask.shape
        or not np.all(wl[~mask]==-1) or not np.all(wh[~mask]==-1)
        or not np.all((row['lo']<=wl[mask])&(wl[mask]<=wh[mask])&(wh[mask]<=row['hi']))):raise ValueError('complete finite parent layout')
    graphs=[];initial=[]
    historical=json.loads(bodies['historical_protocol']);specs=historical['fits']['53']['graphs']
    if len(specs)!=32:raise ValueError('same32 original graph order')
    for wi,spec in enumerate(specs):
        role=f'graph_{wi:02}'
        if p['inputs'][role]!=prior['original_inputs'][role] or p['inputs'][role]!={k:spec['graph'][k] for k in ('bytes','sha256')}:
            raise ValueError('original graph byte mapping')
        graph=json.loads(gzip.decompress(bodies[role]));lo,hi=map(int,offsets[wi:wi+2])
        if graph['state_order_sha256']!=spec['state_order_sha256'] or hi-lo!=len(graph['states']) or hi<=lo:
            raise ValueError('complete original graph state order')
        legal=np.asarray(graph['masks'],dtype=bool)
        if legal.shape!=mask[lo:hi].shape or np.any(mask[lo:hi]&~legal):raise ValueError('legal parent masks')
        graphs.append(graph);initial.append(F(float(values[lo+graph['initial']])));budget()
    if sum(initial,F())/32!=I.fraction(row['common_alpha_upper']):raise ValueError('exact parent initial-word mean')
    if (p['inputs']['historical_protocol']!=prior['original_inputs']['historical_protocol']
        or p['inputs']['ray_frames']!=prior['original_inputs']['ray_frames']):raise ValueError('old history identity')
    points=[]
    for rec,arrays in I.frames(bodies['ray_frames'],{'POINT_COMPLETE','FRONTIER'},work):
        if arrays:raise ValueError('metadata-only original point/frame')
        if rec['stage']=='POINT_COMPLETE':points.append(rec['metadata'])
    if len(points)!=17:raise ValueError('all original point guards')
    selected=[x for x in points if x['point_index']==old['best']['point_index']]
    if len(selected)!=1 or I.fraction(selected[0]['objective'])!=best:raise ValueError('original witness point')
    for key in ('source_authenticated','serialized_model_verified','original_strict_scores_replayed','original_evaluate_replayed'):
        if selected[0].get(key) is not True:raise ValueError('original source/score/value witness custody')
    return dict(graphs=graphs,offsets=offsets.tolist(),arrays=a,row=row,best=best,old=old,points=points,
        predecessor_archive=pin(bodies['archive']),predecessor_readback=pin(bodies['composed_readback']))
