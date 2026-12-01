"""Independent original-X/checkpoint reconstruction of an exact Farkas witness."""
from fractions import Fraction as F
from functools import lru_cache
import gzip
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import sys
import time
import zipfile

import numpy as np


def baseline(graph, actions):
    @lru_cache(None)
    def visit(i):
        a=int(actions[i]);assert graph['masks'][i][a]
        if a in (0,4,5):return F(graph['terminal'][i][a])
        total=F(0)
        for probability,child,fee in graph['edges'][i][a-1]:
            assert probability>=0 and graph['states'][child]['tick']>graph['states'][i]['tick']
            total+=F(probability)*(visit(child)-F(fee))
        return total
    return [visit(i) for i in range(len(actions))]


def qvalue(graph, values, state, action):
    if action in (0,4,5):return F(graph['terminal'][state][action])
    return sum((F(probability)*(values[child]-F(fee)) for probability,child,fee in graph['edges'][state][action-1]),F(0))


def outward(q, below):
    v=float(q)
    if (below and F(v)>q) or (not below and F(v)<q):v=math.nextafter(v,-math.inf if below else math.inf)
    return v


def run(original, checkpoint, graph_archive, input_archive, output):
    start=time.process_time()
    certificate=json.loads((output/'FARKAS_CERTIFICATE.private.json').read_text())
    assert hashlib.sha256((output/'CONSTRAINTS.private.npz').read_bytes()).hexdigest()==certificate['constraint_archive_sha256']
    assert hashlib.sha256(checkpoint.read_bytes()).hexdigest()=='b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24'
    assert hashlib.sha256(graph_archive.read_bytes()).hexdigest()=='5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca'
    assert hashlib.sha256(input_archive.read_bytes()).hexdigest()=='0a46f8dea913d6de2f690cc348966aef046d3e3a6cb730f8e084936c8d652bfc'
    model=json.loads(gzip.decompress(checkpoint.read_bytes()))
    head=np.column_stack((np.asarray(model['network']['w2']),np.asarray(model['network']['b2'])))
    sys.path.insert(0,str(original/'authenticated_v1/044/outer/source/reference'))
    import value_graph as vg
    with np.load(output/'CONSTRAINTS.private.npz',allow_pickle=False) as a:
        saved_h,saved_lo,saved_hi=a['H'].copy(),a['lower'].copy(),a['upper'].copy()
    up,down=np.flatnonzero(np.isfinite(saved_hi)),np.flatnonzero(np.isfinite(saved_lo))
    witnesses=certificate['witnesses'];needed={r['global_state'] for r in witnesses}
    reconstructed={};best=None;offset=0;all_disjunctions=0
    with zipfile.ZipFile(graph_archive) as gz,zipfile.ZipFile(input_archive) as xz:
        metadata=[json.loads(line) for line in gz.read('repair/confirmation/OBSERVATIONS.jsonl').decode().splitlines()]
        assert [x['ordinal'] for x in metadata]==list(range(128))
        for meta in metadata:
            ordinal=meta['ordinal'];prefix=f'repair/confirmation/world_{ordinal:03}/'
            graph_raw=gzip.decompress(gz.read(prefix+'graph.private.json.gz'))
            assert hashlib.sha256(graph_raw).hexdigest()==meta['graph_sha256']
            graph=json.loads(graph_raw)
            with np.load(BytesIO(gz.read(prefix+'arrays.private.npz')),allow_pickle=False) as a:
                old=a['KEEP_actions'].copy();captured_h=a['hidden'].copy();captured_scores=a['KEEP_scores'].copy()
            values=baseline(graph,old)
            d=[F(0)]*len(old);d[graph['initial']]=F(1)
            for i in sorted(range(len(old)),key=lambda j:(graph['states'][j]['tick'],j)):
                a=int(old[i])
                if a in (1,2,3):
                    for p,j,_ in graph['edges'][i][a-1]:d[j]+=d[i]*F(p)
                if a in (4,5) and d[i]>0:
                    gain=qvalue(graph,values,i,9-a)-values[i]
                    if gain>0:
                        candidate=(d[i]*gain,-ordinal,-i)
                        if best is None or candidate>best[0]:best=(candidate,ordinal,i,d[i],gain)
            ids=sorted(g-offset for g in needed if offset<=g<offset+len(old))
            if ids:
                with np.load(BytesIO(xz.read(f'world_{ordinal:03}.source.private.npz')),allow_pickle=False) as a:
                    X=a['inputs'][ids].copy()
                h=vg.strict_hidden(model,X)
                assert h.tobytes()==captured_h[ids].tobytes()
                scores=vg.strict_scores(head,h)[0]
                assert scores.tobytes()==captured_scores[ids].tobytes()
                for k,i in enumerate(ids):
                    global_i=offset+i;a=int(old[i]);score=scores[k]
                    assert int(np.where(graph['masks'][i],score,-np.inf).argmax())==a
                    assert h[k].tobytes()==saved_h[global_i].tobytes()
                    c=max((j for j in range(4) if graph['masks'][i][j]),key=lambda j:(score[j],-j))
                    m=float(score[c]);assert 0<=m<1
                    t=math.log1p(m)-math.log1p(-m)
                    safe=[qvalue(graph,values,i,j)>=values[i] for j in (4,c,5)]
                    region=0 if a==4 else 2 if a==5 else 1
                    assert safe[region]
                    left=right=region
                    while left>0 and safe[left-1]:left-=1
                    while right<2 and safe[right+1]:right+=1
                    lo=-math.inf if left==0 else -t if left==1 else t
                    hi=math.inf if right==2 else t if right==1 else -t
                    exact_z=sum((F(float(v))*F(float(w)) for v,w in zip(h[k],head[3])),F(0))
                    if left==2:lo+=max(0.,min(2.**-30,float(exact_z-F(lo))/2))
                    if right==0:hi-=max(0.,min(2.**-30,float(F(hi)-exact_z)/2))
                    if math.isfinite(lo) and F(lo)>exact_z:lo=outward(exact_z,True)
                    if math.isfinite(hi) and F(hi)<exact_z:hi=outward(exact_z,False)
                    if global_i==certificate['target']['global_state']:
                        if certificate['target']['desired']==5:lo,hi=t+2.**-20,math.inf
                        else:lo,hi=-math.inf,-t-2.**-20
                    assert lo==saved_lo[global_i] and hi==saved_hi[global_i]
                    reconstructed[global_i]={'world':ordinal,'state':i,'hidden':h[k].copy(),'lo':lo,'hi':hi,'safe_pattern':''.join(str(int(v)) for v in safe),'chosen_component':[left,right],'old_action':a,'graph_sha256':meta['graph_sha256']}
            offset+=len(old)
    target=certificate['target']
    assert best[1:3]==(target['ordinal'],target['state'])
    assert str(best[3])==target['occupancy'] and str(best[4])==target['advantage'] and str(best[0][0])==target['gain_weight']
    assert len(reconstructed)==len(needed) and offset==59256
    weighted=[F(0)]*49;total_bound=F(0);lambda_sum=F(0);provenance=[]
    for row in witnesses:
        weight=F(row['lambda_exact']);assert weight>=0;lambda_sum+=weight
        actual=reconstructed[row['global_state']];index=row['constraint_row']
        expected_global=int(up[index] if index<len(up) else down[index-len(up)])
        assert expected_global==row['global_state'] and row['side']==('upper' if index<len(up) else 'lower')
        direction=1 if row['side']=='upper' else -1
        bound=F(actual['hi']) if direction==1 else -F(actual['lo'])
        assert bound==F(float.fromhex(row['bound_hex']))
        for j,value in enumerate(actual['hidden']):weighted[j]+=weight*direction*F(float(value))
        total_bound+=weight*bound
        provenance.append({k:v for k,v in actual.items() if k not in ('hidden','lo','hi')}|{'global_state':row['global_state'],'side':row['side'],'positive_multiplier':weight>0})
    assert lambda_sum==1 and all(x==0 for x in weighted) and total_bound<0
    assert str(total_bound)==certificate['weighted_bound_exact']
    result={'status':'INDEPENDENT_ORIGINAL_SOURCE_EXACT_FARKAS_VERIFIED','worlds_considered_for_fixed_target':128,'states_considered':offset,'witness_constraints':len(witnesses),'distinct_actual_hidden_rows':len(needed),'witness_worlds':len({r['world'] for r in provenance}),'all_original_X85_hidden_words_recomputed':True,'all_witness_bounds_reconstructed_from_exact_KEEP_actions_and_Q':True,'fixed_target_exact_occupancy_advantage_rule_verified':True,'exact_nonnegative_multiplier_sum':str(lambda_sum),'exact_zero_normal_coordinates':sum(x==0 for x in weighted),'weighted_bound_exact':str(total_bound),'weighted_bound_display':float(total_bound),'witness_disjunctive_101_states':len({r['global_state'] for r in provenance if r['safe_pattern']=='101'}),'witness_disjunctive_101_constraints':sum(r['safe_pattern']=='101' for r in provenance),'witness_safe_patterns':{k:sum(r['safe_pattern']==k for r in provenance) for k in sorted({r['safe_pattern'] for r in provenance})},'no_edit_candidates_produced':True,'rounded_sigmoid_or_union_global_infeasibility_claim':False,'cpu_seconds':time.process_time()-start}
    (output/'FARKAS_INDEPENDENT_READBACK.json').write_text(json.dumps(result,indent=2)+'\n')
    (output/'FARKAS_WITNESS_PROVENANCE.private.json').write_text(json.dumps(provenance,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='weighted_bound_exact'}),flush=True)


if __name__=='__main__':
    run(*(Path(s) for s in sys.argv[1:]))
