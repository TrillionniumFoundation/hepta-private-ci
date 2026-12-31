"""Complete original PlanCandidateV1 inputs; expected digest bytes are produced only by frozen Rust."""
from dataclasses import dataclass,replace
from itertools import permutations,product
from pathlib import Path
import hashlib,json,random,struct

ALPHABET=b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-:'
ZERO=bytes(32)
MIN_I64=-(1<<63)
MAX_I64=(1<<63)-1
LENGTH_VALUES=(0,1,2,255,256,65535,65536,(1<<32)-2,(1<<32)-1,1<<32,(1<<32)+1,(1<<63)-1,1<<63,(1<<64)-2,(1<<64)-1)

@dataclass(frozen=True)
class Candidate:
    candidate_id:bytes
    operation_id:bytes
    plan_digest:bytes
    required_owner_ids:tuple[bytes,...]
    final_payload_digests:tuple[bytes,...]
    resource_costs:tuple[tuple[bytes,int],...]

@dataclass(frozen=True)
class Case:
    label:str
    candidates:tuple[Candidate,...]

def digest_input(seed):
    return bytes((seed+index*13)&255 for index in range(32))

def candidate(seed=0):
    return Candidate(
        candidate_id=b'candidate:A',operation_id=b'operation:A',plan_digest=digest_input(seed),
        required_owner_ids=(b'z',b'A',b'z'),
        final_payload_digests=(digest_input(3),digest_input(1),digest_input(3)),
        resource_costs=((b'z',1),(b'A',MAX_I64),(b'A',MIN_I64),(b'A',0)),
    )

def pack_blob(value):
    return struct.pack('<Q',len(value))+value

def pack_case(case):
    output=bytearray(struct.pack('<Q',len(case.candidates)))
    for row in case.candidates:
        output+=pack_blob(row.candidate_id)+pack_blob(row.operation_id)+row.plan_digest
        output+=struct.pack('<Q',len(row.required_owner_ids))
        for identifier in row.required_owner_ids:output+=pack_blob(identifier)
        output+=struct.pack('<Q',len(row.final_payload_digests))
        for digest in row.final_payload_digests:output+=digest
        output+=struct.pack('<Q',len(row.resource_costs))
        for axis,value in row.resource_costs:output+=pack_blob(axis)+struct.pack('<q',value)
    return bytes(output)

def canonical_message_size(case):
    # Observe the size without building a canonical preimage or expected digest.
    return 39+sum(
        52+len(row.candidate_id)+len(row.operation_id)
        +sum(4+len(x) for x in row.required_owner_ids)
        +32*len(row.final_payload_digests)
        +sum(12+len(axis) for axis,_ in row.resource_costs)
        for row in case.candidates
    )

def native_input_size(case):
    return 32+sum(328+136*len(row.required_owner_ids)+32*len(row.final_payload_digests)+144*len(row.resource_costs) for row in case.candidates)

def maximum_nested(case):
    return max((max(len(row.required_owner_ids),len(row.final_payload_digests),len(row.resource_costs)) for row in case.candidates),default=0)

def workspace_size(case):
    return 640+16*(len(case.candidates)+maximum_nested(case))

def identifiers(row):
    yield row.candidate_id
    yield row.operation_id
    yield from row.required_owner_ids
    for axis,_ in row.resource_costs:yield axis

def cases():
    result=[]
    original=candidate()
    result.append(Case('empty',()))
    result.append(Case('full-six-fields',(original,)))
    result.append(Case('zero-digests-empty-nested',(replace(original,plan_digest=ZERO,required_owner_ids=(),final_payload_digests=(),resource_costs=()),)))
    for location in ('candidate_id','operation_id','required_owner_ids','resource_axis'):
        variants=[(f'byte-{byte:02x}-width-{width}',bytes([byte])*width) for byte in ALPHABET for width in (1,128)]
        variants.extend((f'length-{n}',(ALPHABET*2)[:n]) for n in range(1,129))
        for label,text in variants:
            if location=='required_owner_ids':row=replace(original,required_owner_ids=(text,b'B',text))
            elif location=='resource_axis':row=replace(original,resource_costs=((text,MAX_I64),(b'B',0),(text,MIN_I64)))
            else:row=replace(original,**{location:text})
            result.append(Case(location+'-'+label,(row,)))
    patterns=(ZERO,bytes([255])*32,bytes(range(32)),bytes(reversed(range(32))),bytes([85,170])*16,bytes([170,85])*16,bytes([128])+bytes(31),bytes(31)+bytes([128]))
    for location in ('plan_digest','final_payload_digests'):
        variants=[(f'pattern-{i}',raw) for i,raw in enumerate(patterns)]
        for index in range(32):
            raw=bytearray(32);raw[index]=128
            variants.append((f'position-{index}',bytes(raw)))
        variants.extend((f'leading-byte-{n}',bytes([n])+bytes(31)) for n in range(256))
        for label,raw in variants:
            row=replace(original,**{location:raw if location=='plan_digest' else (raw,ZERO,raw)})
            result.append(Case(location+'-'+label,(row,)))
    signed={MIN_I64,MIN_I64+1,MAX_I64-1,MAX_I64,-1,0,1}
    for bit in range(63):
        signed.update((-(1<<bit),-(1<<bit)+1,(1<<bit)-1,1<<bit))
    for value in sorted(signed):
        row=replace(original,resource_costs=((b'Z',value),(b'A',MAX_I64),(b'A',value),(b'A',MIN_I64)))
        result.append(Case('signed-raw-'+str(value),(row,)))
    owner_orders=tuple(permutations((b'A',b'a',b'A')))
    payload_orders=tuple(permutations((ZERO,bytes([255])*32,ZERO)))
    axis_orders=tuple(permutations(((b'A',-1),(b'A',0),(b'a',MIN_I64))))
    for i,(owners,payloads,axes) in enumerate(product(owner_orders,payload_orders,axis_orders)):
        result.append(Case('nested-permutations-'+str(i),(replace(original,required_owner_ids=owners,final_payload_digests=payloads,resource_costs=axes),)))
    tied=tuple(replace(candidate(i),candidate_id=b'tie',operation_id=('op:'+str(i)).encode()) for i in range(3))+(replace(candidate(9),candidate_id=b'other',operation_id=b'op:other'),)
    for i,rows in enumerate(permutations(tied)):
        result.append(Case('outer-stable-ties-'+str(i),rows))

    counts=(0,1,2,3,7,15,31,63,64,65,127,128,129,255,256,257,1024,4097,8192)
    for n in counts:
        rows=tuple(Candidate(
            ('candidate:'+f'{i//2:06d}').encode(),('operation:'+str(i)).encode(),
            digest_input(i),(),(),()) for i in range(n))
        result.append(Case('candidate-count-forward-'+str(n),rows))
        result.append(Case('candidate-count-reverse-'+str(n),tuple(reversed(rows))))
    for kind in ('owner','payload','axis'):
        for n in (0,1,2,3,7,15,31,63,64,65,127,128,129,255,256,257,1023,1024,1025,4097,8192,16384):
            row=replace(original,required_owner_ids=(),final_payload_digests=(),resource_costs=())
            if kind=='owner':
                row=replace(row,required_owner_ids=tuple(('owner:'+str(i%37)).encode() for i in range(n-1,-1,-1)))
            elif kind=='payload':
                row=replace(row,final_payload_digests=tuple(digest_input(i%257) for i in range(n-1,-1,-1)))
            else:
                edge=(MIN_I64,MAX_I64,-1,0,1)
                row=replace(row,resource_costs=tuple((('axis:'+str(i%11)).encode(),edge[i%5]) for i in range(n-1,-1,-1)))
            result.append(Case(kind+'-count-'+str(n),(row,)))
    long_owners=tuple(('owner:'+str(i%37)).encode().ljust(128,b'x') for i in range(8191,-1,-1))
    long_axes=tuple((('axis:'+str(i%11)).encode().ljust(128,b'y'),(MIN_I64,MAX_I64,-1,0,1)[i%5]) for i in range(8191,-1,-1))
    many_payloads=tuple(digest_input(i%257) for i in range(65535,-1,-1))
    for label,owners,payloads,axes in [
        ('owner-canonical-over-1MiB',long_owners,(),()),
        ('axis-canonical-over-1MiB',(),(),long_axes),
        ('payload-source-and-workspace-over-1MiB',(),many_payloads,()),
        ('all-three-full-vectors-over-1MiB',long_owners,many_payloads,long_axes),
    ]:
        result.append(Case(label,(replace(original,required_owner_ids=owners,final_payload_digests=payloads,resource_costs=axes),)))
    long_candidates=tuple(Candidate(
        ('candidate:'+f'{i//2:06d}').encode().ljust(128,b'x'),
        ('operation:'+str(i)).encode().ljust(128,b'y'),
        digest_input(i),(),(),()) for i in range(4096,-1,-1))
    result.append(Case('outer-canonical-over-1MiB',long_candidates))
    r=random.Random(914_975_31)
    edge=(MIN_I64,MIN_I64+1,-(1<<32),-1,0,1,(1<<32)-1,MAX_I64-1,MAX_I64)
    def random_id():
        width=r.choice((1,2,8,16,128))
        return bytes(r.choice(ALPHABET) for _ in range(width))
    for index in range(1024):
        pool=tuple(random_id() for _ in range(8))
        rows=tuple(Candidate(
            r.choice(pool),random_id(),r.randbytes(32),
            tuple(r.choice(pool) for _ in range(r.randrange(8))),
            tuple(digest_input(r.randrange(17)) for _ in range(r.randrange(8))),
            tuple((r.choice(pool),r.choice(edge)) for _ in range(r.randrange(8))))
            for _ in range(r.randrange(14)))
        result.append(Case('mixed-random-'+str(index),rows))
    assert len({case.label for case in result})==len(result)
    for case in result:
        for row in case.candidates:
            assert len(row.plan_digest)==32
            assert all(len(value)==32 for value in row.final_payload_digests)
            assert all(1<=len(value)<=128 and all(byte in ALPHABET for byte in value) for value in identifiers(row))
            assert all(MIN_I64<=value<=MAX_I64 for _,value in row.resource_costs)
    return tuple(result)

def write_corpus(directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=False)
    values=cases()
    input_path=directory/'candidate-input.bin'
    rows=[]
    totals={'candidates':0,'owners':0,'payloads':0,'axes':0}
    with input_path.open('xb') as stream:
        for case in values:
            raw=pack_case(case)
            rows.append({
                'label':case.label,'offset':stream.tell(),'record_bytes':len(raw),
                'input_sha256':hashlib.sha256(raw).hexdigest(),
                'candidates':len(case.candidates),
                'canonical_bytes':canonical_message_size(case),
                'native_input_bytes':native_input_size(case),
                'native_workspace_bytes':workspace_size(case),
                'maximum_nested_count':maximum_nested(case),
            })
            stream.write(pack_blob(raw))
            totals['candidates']+=len(case.candidates)
            totals['owners']+=sum(len(row.required_owner_ids) for row in case.candidates)
            totals['payloads']+=sum(len(row.final_payload_digests) for row in case.candidates)
            totals['axes']+=sum(len(row.resource_costs) for row in case.candidates)
    length_path=directory/'length-projection-input.bin'
    length_path.write_bytes(b''.join(pack_blob(struct.pack('<Q',value)) for value in LENGTH_VALUES))
    cases_path=directory/'case-rows.json'
    cases_path.write_text(json.dumps(rows,sort_keys=True,indent=2)+'\n')
    return {
        'case_count':len(values),'complete_candidate_fields':6,
        'candidate_input':str(input_path),'candidate_input_bytes':input_path.stat().st_size,
        'candidate_input_sha256':hashlib.sha256(input_path.read_bytes()).hexdigest(),
        'length_projection_input':str(length_path),'length_projection_cases':len(LENGTH_VALUES),
        'length_projection_is_not_huge_object_execution':True,
        'case_rows':str(cases_path),'case_rows_bytes':cases_path.stat().st_size,
        'case_rows_sha256':hashlib.sha256(cases_path.read_bytes()).hexdigest(),
        'collection_occurrences':totals,
        'maximum_candidate_count':max(len(case.candidates) for case in values),
        'maximum_nested_count':max(maximum_nested(case) for case in values),
        'maximum_id_bytes':max(len(value) for case in values for row in case.candidates for value in identifiers(row)),
        'maximum_canonical_bytes':max(row['canonical_bytes'] for row in rows),
        'maximum_native_input_bytes':max(row['native_input_bytes'] for row in rows),
        'maximum_native_workspace_bytes':max(row['native_workspace_bytes'] for row in rows),
        'messages_exceeding_1MiB':sum(row['canonical_bytes']>1048576 for row in rows),
        'native_inputs_exceeding_1MiB':sum(row['native_input_bytes']>1048576 for row in rows),
        'native_workspaces_exceeding_1MiB':sum(row['native_workspace_bytes']>1048576 for row in rows),
        'expected_digest_source':'independently executed complete frozen original Rust only',
        'python_expected_digest':False,
    }
