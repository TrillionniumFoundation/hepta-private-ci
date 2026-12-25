"""Complete bounded exact evidence for the fixed real global-eta experiment."""
from fractions import Fraction as F
import hashlib
from math import lcm
import os
from pathlib import Path
import struct
import io_tools as io
import quantize

SERIAL=0
MAX_FILE=4*1024**2


def atomic(name,value,binary=False):
    global SERIAL
    SERIAL+=1
    raw=value if binary else io.encoded(value)
    assert len(raw)<=MAX_FILE
    if name in ('SUMMARY.json','RESULT.json','CLOSURE_LAYOUT.private.json','POLICIES.private.json'):
        assert len(raw)<=1024**2
    destination=Path(name)
    temporary=destination.with_name(destination.name+'.tmp.'+str(SERIAL))
    with temporary.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,destination)
    descriptor=os.open('.',os.O_RDONLY)
    try:os.fsync(descriptor)
    finally:os.close(descriptor)
    return dict(file=name,**io.pin(raw))


def checked(value):
    assert type(value) is F
    assert abs(value.numerator).bit_length()<=65536 and value.denominator.bit_length()<=65536
    return value


def record(value):
    value=checked(value)
    return dict(sha256=hashlib.sha256(quantize.fraction_binary(value)).hexdigest(),
        Q48=quantize.interval(value),display=float(value))


def slots(prefix,rows,parts,rows_per_part,width):
    assert 0<=len(rows)<=parts*rows_per_part
    answer=[]
    for part in range(parts):
        first=part*rows_per_part;subset=rows[first:first+rows_per_part]
        raw=bytearray(struct.pack('<8sIII',b'HPTGEV1\0',first,len(subset),width))
        for row in subset:
            assert len(row)==width
            if prefix=='ETA':
                assert abs(row[0].numerator).bit_length()<=128 and row[0].denominator.bit_length()<=128
            for value in row:raw.extend(quantize.fraction_binary(checked(value)))
        name=prefix+'_PART'+str(part)+'.private.bin'
        answer.append(dict(first_row=first,rows=len(subset),width=width,
            **atomic(name,bytes(raw),binary=True)))
    return answer


def closure(nodes):
    scalars=[];layout=[]
    for node in nodes:
        positive=len(scalars)
        scalars.append((node['positive'] if node['reachable'] else F(0),))
        edges={}
        for action,rows in sorted(node['edges'].items()):
            edges[str(action)]=[]
            for probability,child in rows:
                edges[str(action)].append(dict(probability_index=len(scalars),child=child))
                scalars.append((probability,))
        layout.append(dict(state=node['state'],fee=str(node['fee']),tick=node['tick'],
            reachable=node['reachable'],legal=node['legal'],positive_index=positive,edges=edges))
    assert len(nodes)==396 and len(scalars)<=833
    parts=slots('CLOSURE',scalars,4,209,1)
    output=dict(schema='hepta-context-probability-closure-v1',nodes=layout,parts=parts,
        scalar_count=len(scalars),undefined_probability_rule='unreachable positive stored as zero with reachable=false',
        fraction_encoding='sign-u8,numlen-u32BE,denlen-u32BE,minimal BE magnitudes; zero one zero byte',
        all_parts_required=True)
    assert len(io.encoded(output))<=1024**2
    return atomic('CLOSURE_LAYOUT.private.json',output)


def policy(actions):
    assert len(actions)==396 and all(type(x) is int and 0<=x<=5 for x in actions)
    raw=bytes(actions)
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),hex=raw.hex())


def pmf(name,values):
    assert 1<=len(values)<=54 and sum(values.values(),F(0))==1
    denominator=1
    for probability in values.values():
        assert 0<checked(probability)<=1
        denominator=lcm(denominator,probability.denominator)
        assert denominator.bit_length()<=65536
    body=denominator.to_bytes((denominator.bit_length()+7)//8,'big')
    raw=bytearray(struct.pack('<8sII',b'HPTGPM1\0',len(values),len(body))+body)
    for (reward,calls),probability in sorted(values.items()):
        assert abs(reward.numerator).bit_length()<=128 and reward.denominator.bit_length()<=128
        assert type(calls) is int and 1<=calls<=7
        numerator=probability.numerator*(denominator//probability.denominator)
        encoded=numerator.to_bytes(max(1,(numerator.bit_length()+7)//8),'big')
        assert len(encoded)<=8192
        raw.extend(quantize.fraction_binary(reward))
        raw.extend(struct.pack('<BI',calls,len(encoded)));raw.extend(encoded)
    assert len(raw)<=54*(8192+46)+8192+16
    return dict(atoms=len(values),common_probability_denominator_bits=denominator.bit_length(),
        **atomic(name+'.private.bin',bytes(raw),binary=True))


def independent_closure(circuit,world,counts):
    """Evaluation-only archived conditional F64-word law, exactly normalized."""
    law=world['raw_laws']['independent'];nodes=[];correction=F(0)
    for index,(state,fee) in enumerate(circuit.ordered):
        original=circuit.nodes[(state,fee)]
        positive=F(float(law['posterior'][state]));assert 0<=positive<=1
        edges={}
        for action in original['branches']:
            raw=law['edges'][state][action-1]
            probabilities=[F(float(row[0])) for row in raw]
            total=sum(probabilities,F(0));assert total>0 and all(x>=0 for x in probabilities)
            correction=max(correction,abs(total-1))
            rows=[]
            for probability,entry in zip(probabilities,raw):
                _,child,cost=entry
                successor=circuit.ids[(child,fee+F(float(cost)))]
                assert successor>index
                rows.append((checked(probability/total),successor))
                counts['independent_archived_edges_loaded']+=1
            assert sum(x for x,_ in rows)==1
            edges[action]=tuple(rows)
        nodes.append(dict(state=state,fee=fee,tick=original['tick'],reachable=True,
            positive=positive,edges=edges,legal=tuple(sorted({0,4,5}|set(edges)))))
        counts['independent_archived_nodes_loaded']+=1
    return nodes,correction
