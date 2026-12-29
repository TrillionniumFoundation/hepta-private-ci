"""Exact Candidate raw transport and full actual-caller samples; no digest model."""
import struct
from control_candidate_digest_cases import canonical_message_size,maximum_nested,native_input_size,workspace_size
REPLY_BYTES=64
WORKSPACE_HEADER_BYTES=640
SAMPLE_HEADER_BYTES=48
INVALID=(1<<32)-1
SHORT=INVALID-1
MASK64=(1<<64)-1
MEMORY_PROFILE='candidate-owned-slice-extents-v1'
MAX_SLICE_BYTES=(1<<63)-1
def word(raw,offset):return struct.unpack_from('<Q',raw,offset)[0]
def put(raw,offset,value):struct.pack_into('<Q',raw,offset,value)
def altered(raw,offset,value):
    value_bytes=bytearray(raw);put(value_bytes,offset,value);return bytes(value_bytes)
def record(raw):return struct.pack('<Q',len(raw))+raw
def split_records(raw):
    rows=[];position=0
    while position<len(raw):
        assert position+8<=len(raw),'truncated record header'
        length=word(raw,position);position+=8
        assert length<=len(raw)-position,'truncated record payload'
        rows.append(raw[position:position+length]);position+=length
    assert position==len(raw)
    return rows
def id_slot(value):
    assert 1<=len(value)<=128
    return struct.pack('<Q',len(value))+value.ljust(128,b'\0')
def native_frame(case):
    body=bytearray()
    for row in case.candidates:
        body+=id_slot(row.candidate_id)+id_slot(row.operation_id)+row.plan_digest
        body+=struct.pack('<3Q',len(row.required_owner_ids),len(row.final_payload_digests),len(row.resource_costs))
        for value in row.required_owner_ids:body+=id_slot(value)
        for value in row.final_payload_digests:body+=value
        for axis,value in row.resource_costs:body+=id_slot(axis)+struct.pack('<q',value)
    result=struct.pack('<4Q',1,len(case.candidates),maximum_nested(case),len(body))+body
    assert len(result)==native_input_size(case)
    return bytes(result)
def sample(expected,written,reply,workspace):
    assert len(expected)==3
    return struct.pack('<6Q',*expected,written,len(reply),len(workspace))+reply+workspace
def unpack_sample(raw):
    assert len(raw)>=SAMPLE_HEADER_BYTES,'truncated sample header'
    values=struct.unpack_from('<6Q',raw)
    end=SAMPLE_HEADER_BYTES+values[4]
    assert end+values[5]==len(raw),'sample extent differs'
    return values[:3],values[3],raw[SAMPLE_HEADER_BYTES:end],raw[end:]
FULL_MUTATION_LABELS=(
    'empty','full-six-fields','zero-digests-empty-nested','outer-stable-ties-0',
    'candidate_id-length-128','operation_id-length-128','signed-raw--9223372036854775808',
    'candidate-count-reverse-129','owner-count-129','payload-count-129','axis-count-129',
)
def selected_indices(cases):
    labels={case.label:index for index,case in enumerate(cases)}
    assert len(labels)==len(cases)
    full={labels[label] for label in FULL_MUTATION_LABELS}
    large={index for index,case in enumerate(cases)
           if native_input_size(case)>1048576 or workspace_size(case)>1048576}
    assert not full.intersection(large)
    return full,large
def capture_rows(raw,cases,digests):
    frames=split_records(raw)
    assert len(frames)==len(cases)==len(digests)==3261
    full,large=selected_indices(cases);selected=[]
    for index,(case,digest,frame) in enumerate(zip(cases,digests,frames)):
        expected,written,reply,workspace=unpack_sample(frame)
        wanted=(len(case.candidates),canonical_message_size(case),workspace_size(case))
        assert expected==wanted
        assert written==REPLY_BYTES and len(reply)==REPLY_BYTES
        assert len(workspace)==wanted[2]
        assert struct.unpack_from('<4Q',reply)==(1,*wanted)
        assert reply[32:64]==digest
        assert struct.unpack_from('<5Q',workspace)==(1,2,wanted[1],0,3)
        assert workspace[40:64]==bytes(24) and workspace[128:320]==bytes(192)
        assert struct.unpack_from('<4Q',workspace,608)==(*wanted,3)
        assert b''.join(word(workspace,320+8*i).to_bytes(8,'big') for i in range(4))==digest
        if index in full:selected.append((index,0,frame))
        if index in large:selected.append((index,1,frame))
    assert len(full)==11 and len(large)==13 and len(selected)==24
    return frames,selected
