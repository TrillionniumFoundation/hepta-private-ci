"""Exact outward Q48 artifacts, complete fixed slots, and exact-coefficient hash."""
import hashlib
import struct
from fractions import Fraction as F
import io_tools as c

SCALE = 1<<48
ROWS_PER_PART = 5900
HEADER = struct.Struct('<8sIHH')
MAGIC = b'HPTA48V2'


def interval(value):
    scaled = value*SCALE
    low = scaled.numerator//scaled.denominator
    high = low+(scaled.numerator%scaled.denominator != 0)
    assert F(low,SCALE) <= value <= F(high,SCALE) and high-low in (0,1)
    assert -(1<<53) < low <= high < (1<<53)
    return low,high


def fraction_binary(value):
    numerator,denominator = abs(value.numerator),value.denominator
    a = numerator.to_bytes(max(1,(numerator.bit_length()+7)//8),'big')
    b = denominator.to_bytes(max(1,(denominator.bit_length()+7)//8),'big')
    return struct.pack('>BII',int(value.numerator<0),len(a),len(b))+a+b


def export(machine, root_number, writer):
    magic = b'HEPTA-ALPHA-EXACT-V2\0'
    exact = hashlib.sha256();exact.update(magic)
    nodes,parts,body = [],[],bytearray()
    total = part_rows = 0
    streamed = len(magic)
    stats = dict(coefficients=0,numerator_min_bits=65536,numerator_max_bits=0,
        denominator_min_bits=65536,denominator_max_bits=0,numerator_bytes=0,denominator_bytes=0,
        coefficients_with_either_width_above512=0)
    def flush():
        nonlocal body,part_rows
        part = len(parts);assert part < 3
        name = 'ROOT'+str(root_number)+'_PART'+str(part)+'.q48le'
        raw = HEADER.pack(MAGIC,part_rows,33,2)+body
        assert len(raw)<=16+ROWS_PER_PART*528
        pin = writer(name,raw,binary=True)
        parts.append(dict(file=name,first_vector=sum(p['vectors'] for p in parts),vectors=part_rows,**pin))
        body,part_rows = bytearray(),0
    for (index,fee,depth),groups in sorted(machine.cache.items()):
        node = dict(state=index,fee=str(fee),depth=depth,actions={})
        assert len(str(fee))<=128
        prefix = c.encoded(dict(state=index,fee=str(fee),depth=depth))
        exact.update(b'N'+struct.pack('>I',len(prefix))+prefix)
        streamed += 5+len(prefix)
        for action in sorted(groups):
            vectors = groups[action]
            node['actions'][str(action)] = dict(first_vector=total,vectors=len(vectors))
            exact.update(b'A'+struct.pack('>II',action,len(vectors)));streamed += 9
            for vector in vectors:
                assert len(vector)==33
                words = []
                for value in vector:
                    value = machine.checked(value);assert -24 <= value <= 1
                    raw = fraction_binary(value)
                    exact.update(raw);streamed += len(raw)
                    nbits,dbits = abs(value.numerator).bit_length(),value.denominator.bit_length()
                    stats['numerator_min_bits'] = min(stats['numerator_min_bits'],nbits)
                    stats['numerator_max_bits'] = max(stats['numerator_max_bits'],nbits)
                    stats['denominator_min_bits'] = min(stats['denominator_min_bits'],dbits)
                    stats['denominator_max_bits'] = max(stats['denominator_max_bits'],dbits)
                    stats['numerator_bytes'] += max(1,(nbits+7)//8)
                    stats['denominator_bytes'] += max(1,(dbits+7)//8)
                    stats['coefficients_with_either_width_above512'] += max(nbits,dbits)>512
                    stats['coefficients'] += 1
                    words.extend(interval(value))
                    machine.counts['exact_coefficient_Q48_enclosure_checks'] += 1
                body.extend(struct.pack('<66q',*words))
                total += 1;part_rows += 1
                assert total<=16384
                if part_rows==ROWS_PER_PART:flush()
        assert len(c.encoded(node))<=512,'fixed node metadata envelope'
        nodes.append(node)
    if part_rows:flush()
    while len(parts)<3:flush()
    expected = sum(sum(map(len,g.values())) for g in machine.cache.values())
    assert total == expected == sum(p['vectors'] for p in parts)
    assert stats['coefficients'] == total*33
    machine.counts['exact_coefficient_stream_bytes'] += streamed
    return dict(schema='hepta-alpha33-Q48-head-v2',completed=True,dimensions=33,endpoints=2,
        signed_integer_layout='little endian i64; each vector lower0,upper0,...,lower32,upper32',
        scale=SCALE,part_header='16 bytes <8sIHH: HPTA48V2, row count,33,2',
        coefficient_absolute_bound=24,rounding='exact Fraction floor/ceil, width<=1 Q48 unit',
        all_vectors_exported=True,total_vectors=total,nodes=nodes,parts=parts,
        exact_coefficient_stream_sha256=exact.hexdigest(),exact_coefficient_stream_bytes=streamed,
        exact_coefficient_stream_definition='HEPTA-ALPHA-EXACT-V2 NUL; N,u32BE JSON bytes,canonical node JSON; A,u32BE action,u32BE count; each coefficient sign-u8,numlen-u32BE,denlen-u32BE,minimal BE magnitude and positive denominator; zero magnitude one zero byte',
        exact_fraction_statistics=stats,
        adoption_requires_all_three_parts=True,missing_or_modified_part_is_rejection=True,
        original_E6_weights_changed=False)


def verify_export(head, reader):
    assert head['schema']=='hepta-alpha33-Q48-head-v2' and head['completed'] is True
    assert head['all_vectors_exported'] is True and head['dimensions']==33 and head['endpoints']==2
    assert head['scale']==SCALE and len(head['parts'])==3
    position = comparisons = 0
    for part in head['parts']:
        assert type(part['vectors']) is int and 0<=part['vectors']<=ROWS_PER_PART
        assert type(part['first_vector']) is int
        assert part['first_vector']==position
        raw = reader(part['file'],part)
        assert c.pin(raw)=={key:part[key] for key in ('bytes','sha256')}
        assert len(raw)==16+528*part['vectors']
        assert HEADER.unpack(raw[:16])==(MAGIC,part['vectors'],33,2)
        for offset in range(16,len(raw),528):
            words = struct.unpack_from('<66q',raw,offset)
            for low,high in zip(words[::2],words[1::2]):
                assert -24*SCALE<=low<=high<=SCALE and high-low in (0,1)
                assert int(float(low))==low and int(float(high))==high
                comparisons += 1
        position += part['vectors']
    assert 0<position==head['total_vectors']<=16384
    assert comparisons==head['exact_fraction_statistics']['coefficients']==position*33
    cursor = 0
    previous = None
    assert 0<len(head['nodes'])<=4096
    for node in head['nodes']:
        assert type(node['state']) is int and 0<=node['state']<2**31
        assert len(node['fee'])<=128 and 0<=F(node['fee'])<=2
        assert type(node['depth']) is int and 0<=node['depth']<=2
        token = (node['state'],F(node['fee']),node['depth'])
        assert previous is None or token>previous
        previous = token
        assert {'0','4','5'}<=set(node['actions'])<=set('012345')
        for action in sorted(node['actions'],key=int):
            entry = node['actions'][action]
            assert type(entry['first_vector']) is int and entry['first_vector']==cursor
            assert type(entry['vectors']) is int and 0<entry['vectors']<=4096
            cursor += entry['vectors']
    assert cursor==position
    return dict(parts_verified=3,vector_rows_verified=position,endpoint_pairs_verified=comparisons,
        complete_node_action_partition_verified=True,F64_endpoint_owner_encoding_exact=True)
