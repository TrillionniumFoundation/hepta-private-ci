"""Corrupt complete original-derived replies; never synthesize an oracle Result."""
from control_grant_requests_protocol import (
    BODY,REPLY,CANDIDATES,CANDIDATE_STRIDE,REQUEST_STRIDE,put,word,records,
)

def error_reply(reply,stage):
    changed=bytearray(reply)
    changed[8:64]=bytes(56)
    changed[BODY:]=bytes(REPLY-BODY)
    status=2 if stage==2 else 3 if stage in (3,22) else 4 if stage in (4,5,6) else 5 if stage==23 else 1
    put(changed,8,status);put(changed,16,stage)
    return bytes(changed)

def projected_reply(source,reply,index):
    """Deliberate coordinated mutation: all fields agree with the named later row."""
    changed=bytearray(reply);at=CANDIDATES+index*CANDIDATE_STRIDE
    count=word(source,at+304)
    assert 0<=index<word(source,8) and count<=64
    put(changed,24,index+1);put(changed,32,count)
    changed[BODY:]=bytes(REPLY-BODY)
    for payload in range(count):
        row=BODY+payload*REQUEST_STRIDE
        for old,new,size in (
            (at+136,row,136),(at,row+136,136),(at+272,row+272,32),
            (at+312+payload*32,row+304,32),(640,row+336,32),
            (384,row+368,32),(768,row+400,32),(40,row+432,8),
        ):
            changed[new:new+size]=source[old:old+size]
    return bytes(changed)

def admission_records(values,sources,replies):
    assert len(values)==len(sources)==len(replies)
    rows=[];metadata=[];positive=set()
    def add(index,reply,accepted,label):
        assert len(reply)==REPLY
        original=replies[index]
        assert reply==original if accepted else reply!=original
        rows.append(records((values[index].record(),sources[index],reply,bytes((accepted,)))))
        metadata.append(dict(index=len(metadata),case=values[index].label,label=label,
                             expected_admitted=accepted,
                             original_status=word(original,8),original_error_stage=word(original,16)))
    def valid(index,label):
        if index not in positive:
            add(index,replies[index],True,label);positive.add(index)
    first_success=next(i for i,reply in enumerate(replies) if word(reply,8)==0 and word(reply,32)>=2)
    valid(first_success,"complete-original-success")
    source=sources[first_success];reply=replies[first_success]
    for stage in range(1,26):
        add(first_success,error_reply(reply,stage),False,f"fabricated-error-{stage}-on-success")
    for offset in (0,8,16,24,32,40,48,56,64,64+640,BODY,BODY+136,BODY+272,
                   BODY+304,BODY+336,BODY+368,BODY+400,BODY+432,REPLY-1):
        changed=bytearray(reply);changed[offset]^=1
        add(first_success,bytes(changed),False,f"single-byte-{offset}")
    for selected in (0,word(source,8)+1,(1<<64)-1):
        changed=bytearray(reply);put(changed,24,selected)
        add(first_success,bytes(changed),False,f"selected-extent-{selected}")
    for count in (0,1,65,(1<<64)-1):
        changed=bytearray(reply);put(changed,32,count)
        if count<=64:changed[BODY+count*REQUEST_STRIDE:]=bytes(REPLY-BODY-count*REQUEST_STRIDE)
        add(first_success,bytes(changed),False,f"coordinated-truncation-or-count-{count}")
    seen_errors=set()
    for index,(case,source,reply) in enumerate(zip(values,sources,replies)):
        stage=word(reply,16)
        if stage and stage not in seen_errors:
            valid(index,f"complete-original-error-{stage}");seen_errors.add(stage)
            changed=bytearray(reply);put(changed,24,1)
            add(index,bytes(changed),False,f"error-{stage}-nonzero-selected")
            changed=bytearray(reply);changed[BODY]=1
            add(index,bytes(changed),False,f"error-{stage}-nonzero-body")
            changed=bytearray(reply);put(changed,8,6)
            add(index,bytes(changed),False,f"error-{stage}-unknown-status")
        mask=case.words[11]
        later=[value for value in range(1,26) if mask&(1<<(value-1)) and value>stage]
        if stage and later:
            add(index,error_reply(reply,later[-1]),False,
                f"later-real-failure-{later[-1]}-cannot-replace-{stage}")
        if word(reply,8)==0 and case.words[10]==5:
            valid(index,"complete-original-nonadjacent-duplicate-first-match")
            chosen=word(reply,24)-1
            matches=[candidate for candidate in range(word(source,8))
                     if source[CANDIDATES+candidate*CANDIDATE_STRIDE:
                               CANDIDATES+candidate*CANDIDATE_STRIDE+136]==source[832:968]
                     and source[CANDIDATES+candidate*CANDIDATE_STRIDE+272:
                                CANDIDATES+candidate*CANDIDATE_STRIDE+304]==source[968:1000]]
            assert len(matches)>=3 and chosen==matches[0]
            for later_index in (matches[1],matches[-1]):
                add(index,projected_reply(source,reply,later_index),False,
                    f"coordinated-later-duplicate-{later_index}")
        if word(reply,8)==0 and case.words[10]==17:
            valid(index,"complete-original-full-128-by-64")
            changed=bytearray(reply);put(changed,32,63)
            changed[BODY+63*REQUEST_STRIDE:]=bytes(REQUEST_STRIDE)
            add(index,bytes(changed),False,"full-64-to-63-with-zeroed-tail")
    assert seen_errors==set(range(1,26))-{8,11}
    assert any(row["label"].startswith("coordinated-later-duplicate-") for row in metadata)
    assert any(row["label"]=="full-64-to-63-with-zeroed-tail" for row in metadata)
    assert len(metadata)==len(rows) and positive
    return records(rows),metadata
