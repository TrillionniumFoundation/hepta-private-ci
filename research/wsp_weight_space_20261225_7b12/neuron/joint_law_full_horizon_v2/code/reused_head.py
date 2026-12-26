"""Restore one exact previously completed node66 action/value head."""
from fractions import Fraction as F
import hashlib
import json
from evidence_decode import slots


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def load(folder, provenance, expected_input_pins):
    assert provenance['source_input_files'] == expected_input_pins
    payload = {}
    for name,expected in provenance['files'].items():
        raw=(folder/name).read_bytes()
        assert pin(raw)==expected
        payload[name]=raw
    obj=json.loads(payload['ROOT_066.json'])
    assert obj['schema']=='exact-fraction-reference-document-v1'
    values=[]
    for i,expected in enumerate(obj['fraction_parts']):
        raw=payload['ROOT_066.fractions.'+str(i).zfill(3)+'.bin']
        assert pin(raw)=={k:expected[k] for k in ('bytes','sha256')}
        first,rows=slots(raw)
        assert first==len(values)==expected['first'] and len(rows)==expected['count']
        assert all(len(row)==1 for row in rows)
        values.extend(row[0] for row in rows)
    assert len(values)==obj['fraction_count']
    def walk(x):
        if type(x) is dict:
            if set(x)=={'$fraction'}:
                index=x['$fraction'];assert type(index) is int and 0<=index<len(values)
                return values[index]
            return {key:walk(value) for key,value in x.items()}
        if type(x) is list:
            return [walk(value) for value in x]
        return x
    document=walk(obj['document'])
    assert document['node']==66 and document['original_state']==63
    assert document['tick']==4 and document['depth']==2 and document['prior_calls']==4
    assert document['eta']==F(84307385024375687,72057594037927936)
    assert document['call_cost']==F(1,100)
    def head(value):
        return {'vectors':tuple(tuple(row) for row in value['vectors']),
                'cuts':tuple(value['cuts'])}
    raw_heads=document['heads']
    result={'actions':{int(action):head(value) for action,value in raw_heads['actions'].items()},
            'value':head(raw_heads['value'])}
    assert len(result['actions'])==len(raw_heads['actions'])
    assert document['global_certificate']['all_theta'] is True
    assert all(certificate['all_theta'] is True for certificate in document['certificates'].values())
    return result, {'node':66,'depth':2,'exact_fraction_values_decoded':len(values),
        'all_legal_action_heads_and_global_head_reused':True,
        'original_document_pin':provenance['files']['ROOT_066.json'],
        'original_source_and_result':provenance['original_source_and_result'],
        'requires_independent_full_child_verification_before_policy_use':True}
