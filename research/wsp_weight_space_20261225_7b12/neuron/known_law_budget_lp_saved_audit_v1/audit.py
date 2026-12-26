"""Independent state/action residual audit of already saved LP dual words.

Reuses only byte decoders. Does not import the new LP core, driver or solver.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import codec_slots
import codec_pmf


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def readq(obj):return F(int(obj['numerator_hex'],16),int(obj['denominator_hex'],16))
def pack(v):return {'numerator_hex':('-' if v<0 else '')+format(abs(v.numerator),'x'),'denominator_hex':format(v.denominator,'x')}


def metric(raw):
    pmf,calls=codec_pmf.pmf(raw)
    assert all(p>=0 for p in pmf.values()) and sum(pmf.values(),F())==1
    mean=sum((r*p for r,p in pmf.items()),F())
    left,total=F(1,20),F()
    for r,p in sorted(pmf.items()):
        amount=min(left,p);total-=r*amount;left-=amount
        if left==0:break
    assert left==0
    risk=20*total
    return {'mean':mean,'risk':risk,'calls':calls,'J':mean-risk/4-calls/100}


def audit(study):
    t0=time.process_time();work=study/'run_local_v1/work'
    freeze=json.loads((study/'SOURCE_FREEZE.json').read_bytes())
    assert pin((study/'SOURCE_FREEZE.json').read_bytes())['sha256']=='1550d2b0f6bd8dbbe6c852a245898a468ed4ec57208ffe0e2855872e8f146fe3'
    for row in freeze['files']:
        assert pin((study/row['file']).read_bytes())=={k:row[k] for k in ('bytes','sha256')}
    assert (work/'SOURCE.py').read_bytes()==(study/'SOURCE.py').read_bytes()
    original=work/'private_inputs/inputs'
    pins=json.loads((study/'INPUT_PINS.json').read_bytes())['files']
    bodies={name:(original/name).read_bytes() for name in pins}
    assert all(pin(bodies[name])==pins[name] for name in pins)
    receipt=json.loads((study/'run_local_v1/EXECUTION_RECEIPT.json').read_bytes())
    result_raw=(work/'RESULT.json').read_bytes();result=json.loads(result_raw)
    assert hashlib.sha256(result_raw).hexdigest()=='09cd8a565a0b8cd66529a0236dfa95063ff16f9ff996ae444130d89dacf5f948'
    assert result_raw==(work/'SUMMARY.json').read_bytes()
    assert result['completed'] is True and receipt['completed'] is True and receipt['returncode']==0
    assert receipt['child_dispatches_interval']==[1,1]
    for name,expected in receipt['artifacts'].items():assert pin((work/name).read_bytes())==expected
    for name,expected in result['artifacts'].items():assert pin((work/name).read_bytes())==expected
    assert len(receipt['artifacts'])==20 and len(result['artifacts'])==18
    closure=json.loads(bodies['CLOSURE_LAYOUT.private.json']);nodes=closure['nodes'];scalars=[]
    for i in range(4):
        first,rows=codec_slots.slots(bodies['CLOSURE_PART%d.private.bin'%i]);assert first==len(scalars)
        scalars.extend(x[0] for x in rows)
    assert len(nodes)==396 and len(scalars)==833
    etas=[]
    for i in range(2):
        first,rows=codec_slots.slots(bodies['ETA_PART%d.private.bin'%i]);assert first==len(etas);etas.extend(rows)
    assert len(etas)==276
    parent=metric(bodies['learned_exact_e6.pmf.bin']);safe=metric(bodies['learned_exact_safe.pmf.bin'])
    assert safe['mean']>=parent['mean'] and safe['risk']<=parent['risk'] and safe['calls']<=parent['calls']
    assert parent['calls']==7 and safe['calls']==1
    keys=json.loads(bodies['AUGMENTED_KEYS.private.json'])
    assert [eta for eta,_ in etas]==sorted({F(fee)+j for _,fee in keys for j in (-1,0,1)})
    assert all(F(n['fee'])>=0 and 0<=n['tick']<=6 for n in nodes)
    for n in nodes:
        assert {0,4,5}<=set(n['legal']) and len(set(n['legal']))==len(n['legal'])
        assert set(map(int,n['edges']))==set(n['legal'])-{0,4,5}
        for branches in n['edges'].values():
            assert sum((scalars[b['probability_index']] for b in branches),F())==1
            assert all(scalars[b['probability_index']]>=0 and nodes[b['child']]['tick']>n['tick'] for b in branches)
    assert sum(len(n['legal']) for n in nodes)==1453
    saved=[]
    for i in range(16):
        part=json.loads((work/('ETA_PART%02d.json'%i)).read_bytes())
        assert part['first_ordinal']==i*18 and part['identity']==result['identity']
        assert len(part['rows'])==min(18,276-i*18);saved.extend(part['rows'])
    duals=(work/'DUALS.private.bin').read_bytes();assert duals[:8]==b'HPTKDU1\0'
    offset=8;statuses={};upper_values=[];certificates=[];iteration_sum=0
    for ordinal,((eta,old),row) in enumerate(zip(etas,saved)):
        assert row['ordinal']==ordinal and readq(row['eta'])==eta and readq(row['old_unconstrained_upper'])==old
        status=row['status'];statuses[status]=statuses.get(status,0)+1
        if eta>parent['risk']:
            assert status=='ETA_ABOVE_RISK_CAP' and row['chosen_valid_upper'] is None
            assert row['new_solver_call_interval']==[0,0]
            continue
        if old<=safe['J']:
            assert status=='PRUNED_BY_FIXED_SAFE_LOWER' and row['new_solver_call_interval']==[0,0]
            assert readq(row['chosen_valid_upper'])==old;upper_values.append(old);continue
        assert status=='CERTIFIED_RESIDUAL_CORRECTED_UPPER' and row['new_solver_call_interval']==[1,1]
        description=row['saved_raw_dual'];assert description['offset']==offset
        raw=duals[offset:offset+3200];assert pin(raw)=={k:description[k] for k in ('bytes','sha256')}
        words=struct.unpack('<II399d',raw);assert words[:2]==(ordinal,399);offset+=3200
        y=tuple(-F(x) for x in words[2:398]);u=tuple(max(F(),-F(x)) for x in words[398:])
        assert len(y)==396 and len(u)==3
        residual=[]
        for s,n in enumerate(nodes):
            fee=F(n['fee']);positive=scalars[n['positive_index']]
            for action in n['legal']:
                if action in (0,4,5):
                    if action==0:terminal=((-fee,F(1)),)
                    else:
                        win=1-positive if action==4 else positive
                        terminal=((1-fee,win),(-1-fee,1-win))
                    mean=sum((reward*prob for reward,prob in terminal),F())
                    hinge=sum((max(-reward-eta,F())*prob for reward,prob in terminal),F())
                    flow=y[s]
                else:
                    mean=hinge=F()
                    flow=y[s]-sum((scalars[b['probability_index']]*y[b['child']]
                                   for b in n['edges'][str(action)]),F())
                residual.append(mean-5*hinge-F(1,100)-flow+u[0]*mean-u[1]-u[2]*hinge)
        assert len(residual)==1453
        violation=max([F()]+residual)
        raw_upper=y[0]-parent['mean']*u[0]+parent['calls']*u[1]
        raw_upper+=(parent['risk']-eta)*u[2]/20-eta/4
        corrected=raw_upper+7*violation
        assert readq(row['uncorrected_dual_upper'])==raw_upper
        assert readq(row['max_positive_residual'])==violation
        assert readq(row['new_corrected_upper'])==corrected
        assert row['raw_dual_feasible']==(violation==0)
        assert row['exact_residuals_interval']==[1453,1453] and row['original_constraints_checked']==1453
        chosen=min(old,corrected);assert readq(row['chosen_valid_upper'])==chosen
        upper_values.append(chosen);iteration_sum+=row['solver']['simplex_iterations_reported']
        certificates.append({'ordinal':ordinal,'eta':str(eta),'chosen_upper':pack(chosen),
                             'positive_residual':pack(violation),'original_columns_checked':1453})
    assert offset==len(duals) and len(saved)==276
    assert statuses==result['eta_status_counts']
    assert len(certificates)==result['counts']['exact_dual_certificates_completed']==8
    assert iteration_sum==result['counts']['reported_simplex_iterations_sum']
    upper=max(upper_values);gap=upper-safe['J']
    assert readq(result['known_law_upper']['exact'])==upper
    assert readq(result['predeclared_safe_lower']['exact'])==safe['J']
    assert readq(result['certified_gap']['exact'])==gap and gap>=0
    assert result['exact_gap_closed']==(gap==0)
    policy=bodies['safe.policy'];assert len(policy)==396 and all(a in n['legal'] for a,n in zip(policy,nodes))
    assert policy[0] in (4,5) and nodes[0]['tick']==0 and F(nodes[0]['fee'])==0
    positive=scalars[nodes[0]['positive_index']];win=positive if policy[0]==5 else 1-positive
    pmf,_=codec_pmf.pmf(bodies['learned_exact_safe.pmf.bin'])
    assert pmf=={r:p for r,p in ((F(1),win),(F(-1),1-win)) if p}
    return {'schema':'hepta-known-law-budget-independent-saved-audit-v1','completed':True,
            'original_result':pin(result_raw),'eta_rows':276,'artifact_count':20,
            'state_action_residuals_checked':len(certificates)*1453,'certificates':certificates,
            'eta_status_counts':statuses,'known_law_upper':pack(upper),'fixed_primary_safe_lower':pack(safe['J']),
            'gap':pack(gap),'exact_gap_closed':gap==0,'new_solver_or_DP_or_model_or_policy_replays':0,
            'shared_components':'Original byte decoders only; direct state/action algebra does not import lp_core or use its sparse coefficient arrays',
            'scope':'Same primary-law graph and old execution-backed U_eta; no new unknown-law lower verification',
            'audit_window_CPU_seconds':time.process_time()-t0}
