"""Admit only the completed retained intervals of known, reaped original owners."""
import gzip
import io
import json
import zipfile
from fractions import Fraction as F
import numpy as np
import affine_envelope as A
import read_originals as I


def pin(raw):
    return dict(bytes=len(raw),sha256=I.sha(raw))


def load(config,p,work,budget):
    if set(config)!= {'original','prior_jobs'} or set(config['prior_jobs'])!=set(p['prior_jobs']):
        raise ValueError('complete frozen source and retained-job roles')
    parent,endpoints,worlds,old,points=I.load(config['original'],p,work)
    intervals=[];coefficients=None;offsets=[0]
    for w in worlds:offsets.append(offsets[-1]+len(w['h']))
    for name,spec in p['prior_jobs'].items():
        paths=config['prior_jobs'][name]
        if set(paths)!=set(spec['inputs']):raise ValueError('all five original owner roles')
        raw={k:I.checked(v,spec['inputs'][k]) for k,v in paths.items()}
        protocol=json.loads(raw['protocol']);request=json.loads(raw['request'])
        final=json.loads(raw['owner']);external=json.loads(raw['external']);q=final['process'];code=spec['exit_code']
        if (protocol['original_inputs']!=p['original_inputs'] or protocol['ray_index']!=p['ray_index']
                or protocol['source_files']!=spec['source_files']
                or request['protocol_sha256']!=spec['inputs']['protocol']['sha256']
                or final['protocol_sha256']!=request['protocol_sha256']
                or final['request_sha256']!=spec['inputs']['request']['sha256']
                or external['request_sha256']!=final['request_sha256']
                or external['exit_code']!=code or external['signal'] is not None or not external['child_reaped']
                or not 0<=external['waited_cpu_seconds']<=120 or not 0<=external['wall_seconds']<=150
                or q['child_exit_code']!=code or not q['cleanup_certain'] or not q['child_reaped']
                or not q['all_children_absent_echild'] or not q['scientific_cost_complete']
                or q['unexpected_descendants'] or q['timed_out'] or final['readback_error'] is not None
                or final['terminal']!=('FAILED' if code else 'SUCCEEDED')
                or final['scientific_complete']!=(code==0)
                or {k:final['archive'][k] for k in ('bytes','sha256')}!=spec['inputs']['archive']):
            raise ValueError('original owner identity, known terminal, complete cost and cleanup')
        members={}
        with zipfile.ZipFile(io.BytesIO(raw['archive'])) as z:
            names=z.namelist();manifest=json.loads(z.read('ARTIFACT_MEMBERS.json'))
            if len(names)!=len(set(names)) or set(names)!=set(manifest)|{'ARTIFACT_MEMBERS.json'} or len(names)!=final['archive']['members']:
                raise ValueError('complete original archive members')
            for n,expected in manifest.items():
                data=z.read(n)
                if pin(data)!=expected:raise ValueError('complete member CRC/SHA')
                members[n]=data;work['retained_member_files_authenticated']=work.get('retained_member_files_authenticated',0)+1
                budget()
        r=json.loads(members['RESULT.json'])
        if (r['status']!=('FAILED' if code else 'COMPLETE') or r['ray_index']!=p['ray_index']
                or r['old_frontier']!=old or len(r['intervals'])!=spec['complete_intervals']):
            raise ValueError('fixed completed original interval count and source frontier')
        if code and (r['error']['type']!='TimeoutError' or r['error']['message']!='frozen bound-only budget'):
            raise ValueError('only the known retained budget failure')
        if name=='base':
            if len(r['coefficient_archives'])!=32 or r['work']['coefficient_worlds_retained']!=32:
                raise ValueError('all original coefficient worlds')
            coefficients=[]
            for w,cp in zip(worlds,r['coefficient_archives']):
                data=members[cp['file']]
                if pin(data)!={k:cp[k] for k in ('bytes','sha256')} or cp['world']!=w['world_index']:
                    raise ValueError('original coefficient world')
                plain=gzip.decompress(data)
                if len(plain)>8<<20:raise ValueError('bounded coefficient payload')
                record=json.loads(plain)
                if record['world']!=w['world_index'] or len(record['envelopes'])!=len(w['h']):raise ValueError('complete H49 state order')
                block=[]
                for row in record['envelopes']:
                    if len(row)!=3:raise ValueError('three Q envelopes')
                    cells=[]
                    for cell in row:
                        if len(cell)!=4:raise ValueError('four exact original coefficients')
                        a,b,m,h=map(I.fraction,cell)
                        if m<0 or not 1<=h<=49:raise ValueError('original nonnegative absolute sums')
                        e=A.RELATIVE_ALLOWANCE*m+(h+98*A.TREE_FACTOR)*A.ETA/2
                        if A.TREE_FACTOR*((1+A.U)*m+98*A.ETA/2)>A.MAX_FINITE:raise ArithmeticError('retained finite premise')
                        cells.append((a,b,e));work['retained_envelopes_decoded']=work.get('retained_envelopes_decoded',0)+1
                    block.append(cells)
                coefficients.append(block);budget()
        for index,row in enumerate(r['intervals'],spec['first_interval_index']):
            data=members[f'INTERVAL_{index:02}.npz']
            if pin(data)!=row['artifact'] or json.loads(members[f'INTERVAL_{index:02}.json'])!=row:
                raise ValueError('original interval whole artifact')
            with np.load(io.BytesIO(data),allow_pickle=False) as z:arrays={k:z[k] for k in z.files}
            if set(arrays)!=set(row['arrays']):raise ValueError('original complete array set')
            for key,v in row['arrays'].items():
                ar=arrays[key]
                if dict(shape=list(ar.shape),dtype=ar.dtype.str,bytes=ar.nbytes,sha256=I.sha(ar.tobytes()))!=v:
                    raise ValueError('original per-array words')
            if (arrays['possible'].dtype!=np.dtype(bool) or arrays['possible'].shape!=(14413,6)
                    or arrays['new_values'].dtype!=np.dtype('<f8') or arrays['new_values'].shape!=(14413,)
                    or not np.isfinite(arrays['new_values']).all() or arrays['offsets'].tolist()!=offsets):
                raise ValueError('fixed complete saved mask/value layout')
            initial=[]
            for wi,w in enumerate(worlds):
                lo,hi=offsets[wi:wi+2];mask=np.asarray(w['graph']['masks'],dtype=bool)
                if np.any(arrays['possible'][lo:hi]&~mask) or not np.all(arrays['possible'][lo:hi].any(axis=1)):
                    raise ValueError('legal nonempty original possible mask')
                initial.append(F(float(arrays['new_values'][lo+w['graph']['initial']])))
            if sum(initial,F())/32!=I.fraction(row['correlated_intersection_upper']):
                raise ValueError('saved exact original mean binding')
            intervals.append(dict(index=index,row=row,arrays=arrays,source=name));budget()
    intervals.sort(key=lambda x:x['index'])
    wanted=sorted((x['lo'],x['hi']) for x in old['pending'] if x['ray']==p['ray_index'])
    if (coefficients is None or len(intervals)!=p['expected_intervals']
            or [x['index'] for x in intervals]!=list(range(len(wanted)))
            or [(x['row']['lo'],x['row']['hi']) for x in intervals]!=wanted):
        raise ValueError('complete unchanged original ray cover; no subset selection')
    return worlds,coefficients,offsets,intervals,old,points
