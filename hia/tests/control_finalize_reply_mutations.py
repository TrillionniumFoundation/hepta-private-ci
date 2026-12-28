"""Coordinated output corruptions for the actual private typed decoder.

This module never supplies expected product results. It only damages a reply
already obtained from the complete frozen original Rust oracle.
"""
from control_finalize_protocol import BODY,REPLY,CHOSEN_DIGEST,put,word,records

def mutations(source,reply):
    assert len(reply)==REPLY
    rows=[]
    def add(label,raw):
        raw=bytes(raw)
        assert raw!=reply
        rows.append((label,raw))
    changed=bytearray(reply);put(changed,0,0);add("schema",changed)
    for group in range(4):
        changed=bytearray(reply);put(changed,32+8*group,word(reply,32+8*group)+1)
        add(f"count-{group}",changed)
    changed=bytearray(reply);changed[64+160]^=1;add("echo-digest",changed)
    add("truncated",reply[:-1]);add("extended",reply+b"\0")
    for group in range(3):
        count=word(reply,32+8*group)
        if count<128:
            changed=bytearray(reply);put(changed,BODY+1024*group+8*count,1)
            add(f"inactive-witness-{group}",changed)
    status=word(reply,8)
    if status==0:
        for false_status in range(1,10):
            changed=bytearray(reply);put(changed,8,false_status)
            changed[16:32]=bytes(16);changed[BODY:]=bytes(REPLY-BODY)
            add(f"coordinated-false-prefix-{false_status}",changed)
        changed=bytearray(reply);put(changed,8,10);changed[16:32]=bytes(16)
        changed[BODY+3072:]=bytes(REPLY-BODY-3072)
        add("coordinated-false-candidate-set-with-correct-witnesses",changed)
        if word(reply,32):
            changed=bytearray(changed);put(changed,BODY,0)
            add("coordinated-false-absence-and-set-error",changed)
        changed=bytearray(reply);put(changed,8,11);changed[16:32]=bytes(16)
        changed[CHOSEN_DIGEST:]=bytes(32)
        add("coordinated-false-disposition-with-correct-witness",changed)
        changed=bytearray(changed);put(changed,BODY+3072,0)
        if bytes(changed)!=rows[-1][1]:add("coordinated-false-disposition-and-membership",changed)
        changed=bytearray(reply);put(changed,8,12);changed[16:32]=bytes(16)
        changed[CHOSEN_DIGEST:]=bytes(32);add("coordinated-false-final-choice-absence",changed)
        for disclosure in (21001,21002,21003,21004):
            if disclosure!=word(reply,24):
                changed=bytearray(reply);put(changed,24,disclosure)
                add(f"coordinated-disclosure-{disclosure}",changed)
        chosen=word(reply,16);count=word(reply,32)
        if chosen:
            changed=bytearray(reply);put(changed,16,0);changed[CHOSEN_DIGEST:]=bytes(32)
            add("coordinated-Some-to-None-including-zero",changed)
            selected=(chosen-1)
            at=872+168*selected
            key=source[at:at+136]
            duplicates=[i for i in range(count) if source[872+168*i:1008+168*i]==key]
            assert duplicates and duplicates[-1]==selected
            for index in range(count):
                if index!=selected:
                    changed=bytearray(reply);put(changed,16,index+1)
                    changed[CHOSEN_DIGEST:]=source[1008+168*index:1040+168*index]
                    add(f"coordinated-other-index-and-original-digest-{index}",changed)
                    break
            if duplicates[0]!=selected:
                index=duplicates[0]
                changed=bytearray(reply);put(changed,16,index+1)
                changed[CHOSEN_DIGEST:]=source[1008+168*index:1040+168*index]
                add("coordinated-first-equal-instead-of-last-with-matching-digest",changed)
            changed=bytearray(reply);changed[CHOSEN_DIGEST]^=1
            add("selected-digest",changed)
    else:
        changed=bytearray(reply);put(changed,8,0);put(changed,24,21003)
        count=word(reply,32)
        if count:
            put(changed,16,1);changed[CHOSEN_DIGEST:]=source[1008:1040]
        add("coordinated-error-to-success-with-real-candidate-digest",changed)
        changed=bytearray(reply);put(changed,8,1 if status!=1 else 6)
        changed[16:32]=bytes(16);changed[BODY:]=bytes(REPLY-BODY)
        add("coordinated-wrong-earlier-error-and-zeroed-body",changed)
    return rows

def admission_records(cases,sources,replies):
    assert len(cases)==len(sources)==len(replies)
    rows=[];metadata=[];representatives={}
    for index,(case,source,reply) in enumerate(zip(cases,sources,replies)):
        rows.append(records((case.record(),source,reply,b"\1")))
        metadata.append(dict(label=case.label+"/original-reply",case=index,expected_admitted=True))
        representatives.setdefault(word(reply,8),index)
    assert set(representatives)==set(range(13)),"all original decision/error stages must be covered"
    selected=set(representatives.values())
    for index,case in enumerate(cases):
        if any(name in case.label for name in (
            "last-candidate-wins-mode-3","last-candidate-zero-digest-mode-3",
            "nonadjacent-three-equal-candidates-mode-3","selected-zero-digest-mode-3",
            "pareto-is-not-subset-mode-2","full-128-evaluated-and-rejected-mode-3",
            "all-128-byte-identifiers-mode-3","empty-candidate-set-mode-2",
            "distinct-resource-and-ndu-rejections-mode-3",
        )):selected.add(index)
    for index in sorted(selected):
        case=cases[index];source=sources[index];reply=replies[index]
        for label,changed in mutations(source,reply):
            rows.append(records((case.record(),source,changed,b"\0")))
            metadata.append(dict(label=case.label+"/"+label,case=index,expected_admitted=False))
    return records(rows),metadata
