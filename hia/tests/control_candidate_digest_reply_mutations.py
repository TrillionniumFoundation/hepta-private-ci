"""Mutate actual Candidate replies, preserving the caller-derived expected context."""
import hashlib
from control_candidate_digest_protocol import MASK64,altered,record,sample,unpack_sample,word
def negative_samples(selected):
    for case_index,kind,original in selected:
        expected,written,reply,workspace=unpack_sample(original)
        label=f'case-{case_index}-kind-{kind}'
        def emit(suffix,new_reply=reply,new_workspace=workspace,new_written=written):
            return label+'-'+suffix,sample(expected,new_written,new_reply,new_workspace)
        if kind==0:
            reply_offsets=range(64)
            work_offsets=(*range(64),*range(128,352),*range(608,640))
        else:
            reply_offsets=(0,8,16,24,32,63)
            work_offsets=(0,8,16,24,32,40,128,319,320,351,608,616,624,632)
        for offset in reply_offsets:
            changed=bytearray(reply);changed[offset]^=1
            yield emit(f'reply-{offset}',bytes(changed))
        for offset in work_offsets:
            changed=bytearray(workspace);changed[offset]^=1
            yield emit(f'workspace-{offset}',new_workspace=bytes(changed))
        for reply_offset,work_offsets,tag in (
            (8,(608,),'candidate-count'),
            (16,(16,616),'canonical-bytes'),
            (24,(624,),'workspace-bytes'),
        ):
            value=(word(reply,reply_offset)+1)&MASK64
            changed=workspace
            for offset in work_offsets:changed=altered(changed,offset,value)
            yield emit('coordinated-'+tag,altered(reply,reply_offset,value),changed)
        for value in (0,63,65,(1<<32)-2,(1<<32)-1,1<<32,MASK64):
            yield emit(f'written-{value}',new_written=value)
        for length in (0,1,63,65):
            changed=(reply+bytes(max(0,length-len(reply))))[:length]
            yield emit(f'reply-extent-{length}',changed)
        for length in (0,639,len(workspace)-1,len(workspace)+1):
            changed=(workspace+bytes(max(0,length-len(workspace))))[:length]
            yield emit(f'workspace-extent-{length}',new_workspace=changed)
def write_admission(path,frames,selected):
    expected=bytearray();negative_rows=[]
    with path.open('xb') as stream:
        for raw in frames:
            stream.write(record(raw));expected.append(1)
        for label,raw in negative_samples(selected):
            stream.write(record(raw));expected.append(0)
            negative_rows.append(dict(label=label,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    metadata=dict(cases=len(expected),positive=len(frames),negative=len(negative_rows),
        selected_actual_frames=len(selected),
        exhaustive_small_frames=sum(kind==0 for _,kind,_ in selected),
        actual_large_extent_frames=sum(kind==1 for _,kind,_ in selected),
        mutation_source='Actual complete native replies and full workspaces admitted by the private production function.',
        local_expected_context_unchanged=True,
        coherent_digest_and_workspace_forgery_claimed_rejected=False,
        arbitrary_external_workspace_authentication_claimed=False,
        uninspected_temporary_sort_tables_claimed_authenticated=False,
        negative_cases=negative_rows,input_bytes=path.stat().st_size,
        input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        expected_result_bytes=len(expected),expected_result_sha256=hashlib.sha256(expected).hexdigest())
    return bytes(expected),metadata
