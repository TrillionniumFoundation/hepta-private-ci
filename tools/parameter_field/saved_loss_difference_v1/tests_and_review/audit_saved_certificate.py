"""Read-only independent audit of saved artifacts and the recorded certificate.

Does not import the producer/verifier, solve an update, or modify their files.
All results go to this independent review directory.
"""
from datetime import datetime, timezone
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import time

ROOT=Path('/tmp/pft_80a60dcb04f5/saved_loss_difference_v1')
OUT=Path(__file__).resolve().parent
PROD=ROOT/'requests/production_core_0001'
VER=ROOT/'requests/verification_0001'


def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise AssertionError('duplicate JSON key')
        result[key]=value
    return result


def read(path):
    return json.loads(path.read_bytes(),object_pairs_hook=unique)


def check_record(path,record):
    raw=path.read_bytes()
    assert len(raw)==record['bytes'] and sha256(raw).hexdigest()==record['sha256'],str(path)


def reference_log(m,terms=56):
    assert 1<=m<=2
    if m==1:return F(0),F(0)
    z=(m-1)/(m+1)
    power,total=z,F(0)
    for n in range(terms):
        total+=2*power/(2*n+1)
        power*=z*z
    return total,total+2*power/((2*terms+1)*(1-z*z))


def main():
    start=time.perf_counter();started=datetime.now(timezone.utc).isoformat()
    protocols,results={},{}
    source_records={}
    for directory in (PROD,VER):
        protocol=read(directory/'protocol.json');result=read(directory/'result.json')
        assert sha256((directory/'protocol.json').read_bytes()).hexdigest()==(directory/'protocol.sha256').read_text().strip()==result['protocol_sha256']
        assert sha256((directory/'result.json').read_bytes()).hexdigest()==(directory/'result.sha256').read_text().strip()
        for name,record in protocol['inputs'].items():check_record(directory/'inputs'/name,record)
        for name,record in protocol['sources'].items():
            check_record(directory/'execution_source'/name,record)
            check_record(Path(record['original']),record)
            source_records[name]=record['sha256']
        for record in result['artifacts']:check_record(directory/record['path'],record)
        assert result['budget_resets']==0 and result['budget']['arithmetic_operations']<=2000000
        protocols[directory.name]=protocol;results[directory.name]=result
    certificate=read(VER/'loss_certificate.json')
    assert certificate['status']=='certified_saved_loss_decrease'
    manifests={stem:read(VER/'inputs'/(stem+'.json')) for stem in ('parent','candidate')}
    for key in ('children','tokens','deltas','components'):
        assert manifests['parent'][key]==manifests['candidate'][key]
    manifest=manifests['parent'];children=manifest['children'];tokens=manifest['tokens']
    internal=[i for i,row in enumerate(children) if row]
    leaves={token:i for i,token in enumerate(tokens) if token is not None}
    parent_of={}
    for node,row in enumerate(children):
        for edge,child in enumerate(row):
            assert child not in parent_of and child>node
            parent_of[child]=(node,edge)
    models={}
    for stem in ('parent','candidate'):
        meta=manifests[stem];payload=(VER/'inputs'/(stem+'.f64')).read_bytes()
        assert payload==(PROD/(stem+'.f64')).read_bytes()
        assert meta['precision']==53 and meta['payload_bytes']==len(payload)
        assert meta['payload_sha256']==sha256(payload).hexdigest()
        identity=certificate['parent' if stem=='parent' else 'candidate']
        assert meta['model_identity']==identity
        numbers=[]
        for (value,) in struct.iter_unpack('<d',payload):
            assert math.isfinite(value)
            number=F(value)
            assert number.denominator<=1<<53 and number.denominator&(number.denominator-1)==0
            numbers.append(number)
        at=0;blocks=[]
        for component in range(meta['components']):
            block={}
            for node in internal:
                length=len(children[node]);row=tuple(numbers[at:at+length]);at+=length
                assert len(row)==length and sum(row)==1 and min(row)>=F(meta['deltas'][node])
                block[node]=row
            blocks.append(block)
        assert at==len(numbers)
        models[stem]=blocks
    data=read(VER/'inputs/samples_input.json')['rows']
    assert len(data)==len(certificate['rows'])==256
    paths={}
    for gates,token,weight in data:
        node=leaves[token];path=[]
        while node:
            edge=parent_of[node];path.append(edge);node=edge[0]
        paths[token]=tuple(reversed(path))
    active=[set() for _ in range(manifest['components'])]
    for gates,token,weight in data:
        assert type(weight) is int and 1<=weight<=9
        assert sum(F(g) for g in gates)==1
        for component,gate in enumerate(gates):
            if F(gate)>0:
                active[component].update(node for node,_ in paths[token])
    changed=unseen=0
    for component in range(manifest['components']):
        for node in internal:
            old=models['parent'][component][node];new=models['candidate'][component][node]
            for a,b in zip(old,new):assert b>=max(F(manifest['deltas'][node]),a/2)
            changed+=old!=new
            if node not in active[component]:assert old==new;unseen+=1
    assert changed==certificate['transition']['changed_rows']
    assert unseen==certificate['transition']['unchanged_unseen_rows']
    log2lo,log2hi=F(certificate['shared_log2_lower']),F(certificate['shared_log2_upper'])
    reflo,refhi=reference_log(F(2))
    assert log2lo<=reflo<=refhi<=log2hi
    lower_sum=upper_sum=alpha=W=F(0);ref_checks=0
    for index,((gates,token,weight),entry) in enumerate(zip(data,certificate['rows'])):
        assert entry['index']==index and entry['token']==token and F(entry['weight'])==weight
        probs={}
        for stem in ('parent','candidate'):
            probability=F(0)
            for component,gate in enumerate(gates):
                term=F(gate)
                for node,edge in paths[token]:term*=models[stem][component][node][edge]
                probability+=term
            probs[stem]=probability
            assert probability>0 and probability==F(entry['old_probability' if stem=='parent' else 'new_probability'])
        ratio=probs['candidate']/probs['parent']
        assert ratio==F(entry['ratio'])
        exponent=entry['binary_exponent']
        assert type(exponent) is int and abs(exponent)<=24
        power=F(1<<exponent) if exponent>=0 else F(1,1<<(-exponent))
        mantissa=ratio/power
        assert 1<=mantissa<2
        lo,hi=F(entry['mantissa_log_lower']),F(entry['mantissa_log_upper'])
        a,b=reference_log(mantissa)
        assert lo<=a<=b<=hi
        assert (lo*(1<<96)).denominator==(hi*(1<<96)).denominator==1
        lower_sum+=weight*lo;upper_sum+=weight*hi;alpha+=weight*exponent;W+=weight
        ref_checks+=1
    lower=lower_sum+alpha*(log2lo if alpha>=0 else log2hi)
    upper=upper_sum+alpha*(log2hi if alpha>=0 else log2lo)
    assert (lower,upper)==(F(certificate['raw_lower']),F(certificate['raw_upper']))
    assert alpha==F(certificate['shared_log2_exponent_mass']) and W==F(certificate['weight'])
    assert lower>0 and lower/W==F(certificate['mean_lower']) and upper/W==F(certificate['mean_upper'])
    assert upper-lower==(upper_sum-lower_sum)+abs(alpha)*(log2hi-log2lo)
    now=datetime.now(timezone.utc).isoformat()
    costs={name:r['budget']['arithmetic_operations'] for name,r in results.items()}
    output={'schema':'hepta.saved-loss.independent-readonly-review.v1','status':'verified',
      'started_utc':started,'finished_utc':now,'wall_seconds':time.perf_counter()-start,
      'scope':'Read-only certificate/input/codec/path/protection/exact-rational-reference audit. No producer, original verifier or training rerun.',
      'rows':len(data),'reference_terms':56,'independent_mantissa_reference_checks':ref_checks,
      'shared_log2_reference_checks':1,'raw_weight':str(W),'signed_exponent_mass':str(alpha),
      'retention':'1/2','changed_rows':changed,'unchanged_unseen_rows':unseen,
      'parent':certificate['parent'],'saved_candidate':certificate['candidate'],'dataset':certificate['dataset'],
      'raw_lower':str(lower),'raw_upper':str(upper),'mean_lower':str(lower/W),'mean_upper':str(upper/W),
      'request_operation_counts':costs,'new_requests_total_operations':sum(costs.values()),
      'historical_scale_operations':967388,'arithmetic_counter_total_across_three_requests':sum(costs.values())+967388,
      'counter_scope_note':'Historical Budget.op count and new expanded meter count are distinguished. This sum is not an end-to-end single 2m certificate or hardware-cycle count.',
      'source_sha256':source_records}
    with (OUT/'actual_saved_certificate_audit.json').open('x') as stream:json.dump(output,stream,indent=2)
    print(json.dumps(output,indent=2))


if __name__=='__main__':main()
