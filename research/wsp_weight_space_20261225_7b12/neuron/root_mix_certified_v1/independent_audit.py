"""Verify saved coefficient/interval/wire certificates without selecting anew."""
from pathlib import Path
from fractions import Fraction as F
from itertools import product
import hashlib
import json
import math
import struct
import time
import zipfile
import audit_prior_decoder as dec

ROOT=Path(__file__).resolve().parent
Q,S=1<<48,1<<32
LAWS=('learned_exact','archived_independent')


def qpair(x):
    return [math.floor(x*S),math.ceil(x*S)]


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def signed(v):
    return v-(1<<64)if v>=1<<63 else v


def run():
    start=time.process_time();protocol=json.loads((ROOT/'PROTOCOL.json').read_text())
    audit_protocol=json.loads((ROOT/'AUDIT_PROTOCOL.json').read_text())
    for name,pin in audit_protocol['inputs'].items():
        raw=(ROOT/name).read_bytes()
        assert len(raw)==pin['bytes']and hashlib.sha256(raw).hexdigest()==pin['sha256'],name
    result=json.loads((ROOT/'run/RESULT.json').read_text())
    assert result['completed']and (ROOT/'run/RESULT.json').read_bytes()==(ROOT/'run/SUMMARY.json').read_bytes()
    evidence=json.loads((ROOT/'run/Q32_EVIDENCE.private.json').read_text())
    candidate=json.loads((ROOT/'run/CANDIDATE.private.json').read_text());k=candidate['integer_k']
    raw_parameter=(ROOT/'run/MIX_Q48.f64le').read_bytes()
    assert len(raw_parameter)==8 and F(struct.unpack('<d',raw_parameter)[0])==k
    data={};actual={};scalar_checks=0
    with zipfile.ZipFile(ROOT/'INPUT.private.zip')as z:
        for name,pin in protocol['PMFS'].items():
            raw=z.read(name);assert hashlib.sha256(raw).hexdigest()==pin['sha256']
            data[name]=dec.decode_joint(raw)
    for law in LAWS:
        m=evidence['models'][law]
        values={label:dec.tail_stats(data[law+'_'+label+'.bin'])for label in ('e6','safe','global')}
        actual[law]=values
        for label,key in (('e6','parent'),('safe','safe'),('global','global')):
            for metric in ('mean','CVaR','calls'):
                assert qpair(values[label][metric])==m[key][metric];scalar_checks+=1
        left,right=data[law+'_safe.bin'],data[law+'_global.bin']
        knots=sorted({-r for r,n,p in left+right})
        expected=[]
        for eta in knots:
            a=eta+20*sum(p*max(-r-eta,F(0))for r,n,p in left)
            b=eta+20*sum(p*max(-r-eta,F(0))for r,n,p in right)
            expected.append({'safe':qpair(a),'global':qpair(b)});scalar_checks+=2
        assert expected==m['risk_lines']
    models=[evidence['models'][law]for law in LAWS]
    common=[]
    for m in models:
        lo,hi=m['safe']['mean'][0],m['global']['mean'][0]
        common.append([lo-hi,Q*(lo-m['parent']['mean'][1])])
        lo,hi=m['safe']['calls'][1],m['global']['calls'][1]
        common.append([hi-lo,Q*(m['parent']['calls'][0]-lo)])
    segments=evidence['segments'];feasible=[];halfspaces=0
    indices=list(product(*(range(len(m['risk_lines']))for m in models)))
    assert len(segments)==len(indices)==16
    for row,pair in zip(segments,indices):
        assert row['threshold_indices']==list(pair)
        constraints=list(common)
        for m,index in zip(models,pair):
            line=m['risk_lines'][index];lo,hi=line['safe'][1],line['global'][1]
            constraints.append([hi-lo,Q*(m['parent']['CVaR'][0]-lo)])
        assert constraints==row['constraints'];halfspaces+=len(constraints)
        low=max([0]+[math.ceil(F(b,a))for a,b in constraints if a<0])
        high=min([Q]+[math.floor(F(b,a))for a,b in constraints if a>0])
        valid=not any(a==0 and b<0 for a,b in constraints)and low<=high
        assert row['bounds']==([low,high]if valid else None)
        if valid:feasible.append((low,high))
    assert feasible and k==max(high for low,high in feasible)
    assert all(not(low<=k+1<=high)for low,high in feasible)
    selected_J=dec.tail_stats(dec.mix(data['learned_exact_safe.bin'],data['learned_exact_global.bin'],F(k,Q)))['J']
    endpoints=sorted({point for bound in feasible for point in bound})
    for other in endpoints:
        val=dec.tail_stats(dec.mix(data['learned_exact_safe.bin'],data['learned_exact_global.bin'],F(other,Q)))['J']
        assert selected_J>=val
        if selected_J==val:assert k<=other
    rows={}
    for law,m in zip(LAWS,models):
        values=dec.tail_stats(dec.mix(data[law+'_safe.bin'],data[law+'_global.bin'],F(k,Q)))
        intervals=result['metrics'][law]['metric_intervals_q32']
        for name in ('mean','CVaR','calls'):
            assert F(intervals[name][0],S)<=values[name]<=F(intervals[name][1],S)
        assert {n:dec.record(x)for n,x in values.items()}==result['metrics'][law]['selected']
        body=(ROOT/'run'/f'{law}.budget_input.private.bin').read_bytes()
        expected=(ROOT/'run'/f'{law}.budget_expected.private.bin').read_bytes()
        assert len(body)==448 and len(expected)==224
        h=list(struct.unpack_from('<40Q',body));r=list(struct.unpack_from('<16Q',body,320))
        assert h[:8]==[int.from_bytes(b'NDU32IN1','little'),1,1,128,96,32,7,0]
        assert h[8:16]==[1,4,1,100,0,0,0,0]and h[38:]==[0,0]
        assert struct.pack('<4Q',*r[:4]).hex()==hashlib.sha256(raw_parameter).hexdigest()
        assert struct.pack('<4Q',*h[30:34]).hex()==protocol['policy_hashes']['e6']
        for index,name in enumerate(('mean','CVaR','calls')):
            assert list(map(signed,h[16+2*index:18+2*index]))==m['parent'][name]
            assert list(map(signed,r[4+2*index:6+2*index]))==intervals[name]
        assert r[10:]==[0,0,7,1,0,0]
        assert struct.pack('<4Q',*h[26:30]).hex()==hashlib.sha256(canonical(evidence)).hexdigest()
        dm=signed(r[4])-signed(h[17]);dr=signed(r[7])-signed(h[18]);dc=signed(r[9])-signed(h[20])
        rp,cp=math.ceil(F(dr,4)),math.ceil(F(dc,100));score=dm-rp-cp
        assert dm>0 and dr<=0 and dc<=0 and score>0
        mask=(1<<64)-1
        expected_header=[int.from_bytes(b'NDU32OU1','little'),1,1,1,score,1,96,32]+h[22:30]
        expected_row=r[:4]+[1,0,score,dm,dr,dc,rp,cp]
        reconstructed=struct.pack('<16Q',*(x&mask for x in expected_header))+struct.pack('<12Q',*(x&mask for x in expected_row))
        assert reconstructed==expected
        lower=min(math.floor(F((Q-point)*m['safe']['mean'][0]+point*m['global']['mean'][0],Q))-m['parent']['mean'][1]for bound in feasible for point in bound)
        assert lower==result['whole_certifiable_family_strict_NDU_proved_by_mean_margin_q32'][law]and lower>0
        rows[law]={'score_lower_q32':score,'risk_delta_upper_q32':dr,'minimum_family_mean_margin_q32':lower}
    return {'schema':'hepta-Q32-certified-root-mixture-independent-audit-v1','passed':True,
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'audit_protocol_sha256':hashlib.sha256((ROOT/'AUDIT_PROTOCOL.json').read_bytes()).hexdigest(),
        'source_result_sha256':hashlib.sha256((ROOT/'run/RESULT.json').read_bytes()).hexdigest(),
        'exact_primitive_scalar_intervals_checked':scalar_checks,'threshold_pairs':16,
        'integer_halfspaces':halfspaces,'feasible_segments':len(feasible),
        'all_interval_endpoint_objectives_checked':len(endpoints),'largest_k_certificate':True,
        'native_wire_expected_bytes_independently_reconstructed':2,'laws':rows,
        'new_optimizer_DP_Actor_native_worlds_random_draws':0,
        'new_candidate_selection':False,'same_saved_evidence_not_new_confirmation':True,
        'CPU_seconds':time.process_time()-start}


if __name__=='__main__':
    out=run();f=ROOT/'INDEPENDENT_AUDIT.json'
    with f.open('x')as stream:json.dump(out,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps({'passed':True,'CPU_seconds':out['CPU_seconds'],
        'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}))
