"""Byte transport only; all ranking/validation/selection answers come from HIA."""
import hashlib
from itertools import chain
import struct

CAP=1_048_576
HEADER=256
WORK_HEADER=544
PAGE=3072
NONE=(1<<64)-1
INVALID=(1<<32)-1
SHORT=INVALID-1

def word(raw, at):
    return struct.unpack_from("<Q",raw,at)[0]

def put(raw, at, value):
    struct.pack_into("<Q",raw,at,value)

def layout(case):
    n=len(case.candidates); c=len(case.conflicts); t=len(case.substitutes)
    assert n<=4096 and c+t<=262144
    k=min(n,128); selected=HEADER+8*n; stats=selected+4*k; graph=stats+64
    result=dict(n=n,k=k,c=c,t=t,e=c+t,selected=selected,stats=stats,graph=graph,
                output=graph+3*(c+t),work=WORK_HEADER+156*n+(n+7)//8+2*k,
                factor_start=WORK_HEADER,factor_stop=WORK_HEADER+136*n)
    assert result["output"]<=CAP and result["work"]<=CAP
    return result

def metadata_echo(case, widths):
    raw=(b"hepta.prompt-selection.transport-metadata.v1"+case.decision_id.encode("ascii")
         +case.objective+case.registry
         +struct.pack("<5Q",widths["n"],case.budget,case.maximum_selected,widths["c"],widths["t"]))
    return hashlib.sha256(raw).digest()

def header(case, widths, op, offset, count, seq, size):
    raw=bytearray(size)
    struct.pack_into("<10Q",raw,0,1,op,widths["n"],case.budget,case.maximum_selected,
                     widths["c"],widths["t"],offset,count,seq)
    raw[96:128]=case.registry
    raw[128:160]=metadata_echo(case,widths)
    return raw

def write_id(raw, length_at, data_at, text):
    data=text.encode("ascii")
    assert 1<=len(data)<=128
    put(raw,length_at,len(data))
    raw[data_at:data_at+len(data)]=data

def candidate_frame(case, widths, op, seq):
    raw=header(case,widths,op,0 if op==0 else widths["e"],0,seq,HEADER+224*widths["n"])
    for index, c in enumerate(case.candidates):
        at=HEADER+224*index
        write_id(raw,at,at+96,c.candidate_id)
        struct.pack_into("<qQBB",raw,at+8,c.gain,c.cost,c.admitted,c.legal)
        raw[at+32:at+64]=c.registry; raw[at+64:at+96]=c.support
    assert len(raw)<=CAP
    return bytes(raw)

def workspace(case,widths):
    raw=bytearray(widths["work"])
    for index,c in enumerate(case.candidates):
        at=WORK_HEADER+136*index
        write_id(raw,at,at+8,c.factor_id)
    return bytes(raw)

def edge_frames(case,widths):
    # Absolute offsets cross the kind boundary; never ceil(C/P)+ceil(T/P).
    pairs=chain(((0,pair) for pair in case.conflicts),((1,pair) for pair in case.substitutes))
    for offset in range(0,widths["e"],PAGE):
        count=min(PAGE,widths["e"]-offset)
        raw=header(case,widths,1,offset,count,1+offset//PAGE,HEADER+280*count)
        for index in range(count):
            kind,(left,right)=next(pairs); at=HEADER+280*index
            put(raw,at,kind); write_id(raw,at+8,at+24,left); write_id(raw,at+16,at+152,right)
        yield offset,count,bytes(raw)
    assert next(pairs,None) is None

def check_reply(case,widths,raw,work,consumed,sequence,previous,terminal_allowed):
    assert len(raw)>=widths["output"] and len(work)>=widths["work"]
    phase=word(raw,8); error=word(raw,16); error_index=word(raw,24); selected=word(raw,88)
    assert phase in (1,2,3) and (terminal_allowed or phase!=2)
    for at,value in [(0,1),(32,widths["n"]),(40,widths["c"]),(48,widths["t"]),
                     (56,consumed),(80,sequence),(160,widths["output"]),(168,widths["work"])]:
        assert word(raw,at)==value,(at,word(raw,at),value)
    assert raw[96:128]==metadata_echo(case,widths) and raw[128:160]==case.registry
    assert raw[176:256]==bytes(80)
    emitted=(word(raw,64),word(raw,72)); cc=min(consumed,widths["c"])
    assert previous[0]<=emitted[0]<=cc and previous[1]<=emitted[1]<=consumed-cc
    assert selected<=min(widths["k"],case.maximum_selected)
    for at,value in [(0,1347572563),(8,1),(16,widths["n"]),(24,case.budget),
                     (32,case.maximum_selected),(40,widths["c"]),(48,widths["t"]),
                     (56,consumed),(64,emitted[0]),(72,emitted[1]),(80,sequence),(88,phase)]:
        assert word(work,at)==value
    assert work[96:128]==metadata_echo(case,widths) and work[128:160]==case.registry
    assert work[176:256]==bytes(80) and work[536:544]==bytes(8)
    expected=workspace(case,widths)
    assert work[WORK_HEADER:widths["factor_stop"]]==expected[WORK_HEADER:widths["factor_stop"]]
    if phase==3:
        assert 1<=error<=5 and (error_index==NONE if error==5 else error_index<widths["n"])
        assert selected==0 and raw[HEADER:widths["graph"]]==bytes(widths["graph"]-HEADER)
    else:
        assert error==0 and error_index==NONE
        if phase==1:
            assert selected==0 and raw[HEADER:widths["graph"]]==bytes(widths["graph"]-HEADER)
    return phase,emitted

def wire_id(text):
    raw=text.encode("ascii")
    return struct.pack("<I",len(raw))+raw

def receipt_id(text):
    raw=text.encode("ascii")
    return struct.pack(">I",len(raw))+raw

def answer_from_output(case,widths,raw):
    phase=word(raw,8)
    if phase==3:
        code=word(raw,16); index=word(raw,24)
        if code in (1,2,4):
            text=case.candidates[index].candidate_id
        elif code==3:
            text="candidate support"
        else:
            assert code==5
            text=""
        return struct.pack("<QI",1,{1:4,2:7,3:5,4:6,5:8}[code])+wire_id(text)
    assert phase==2
    decisions=[struct.unpack_from("<II",raw,HEADER+8*i) for i in range(widths["n"])]
    order=[index for index,disposition in decisions]
    assert sorted(order)==list(range(widths["n"]))
    assert all(0<=disposition<=7 for _,disposition in decisions)
    selected=[index for index,disposition in decisions if disposition==0]
    assert len(selected)==word(raw,88)
    assert [struct.unpack_from("<I",raw,widths["selected"]+4*i)[0]
            for i in range(len(selected))]==selected
    assert raw[widths["selected"]+4*len(selected):widths["stats"]]==bytes(4*(widths["k"]-len(selected)))
    cost,gain,remaining,marginal,count,decision_count,reserved0,reserved1=struct.unpack_from("<8Q",raw,widths["stats"])
    assert cost+remaining==case.budget and gain<1<<63 and marginal<1<<63
    assert count==len(selected) and decision_count==widths["n"] and reserved0==reserved1==0
    # This is only independent receipt serialization after HIA's answers.
    # Exact original Rust digest_receipt remains the authoritative reference.
    digest=bytearray(b"hepta.prompt-optimizer.portfolio.v1")
    digest+=receipt_id(case.decision_id)+case.objective+case.registry
    digest+=struct.pack(">QQ",case.budget,case.maximum_selected)
    for index in order:
        c=case.candidates[index]
        digest+=receipt_id(c.candidate_id)+receipt_id(c.factor_id)+receipt_id(c.realization_id)
        digest+=struct.pack(">BBqQ",c.admitted,c.legal,c.gain,c.cost)+c.registry+c.support
    for index in selected:
        digest+=receipt_id(case.candidates[index].candidate_id)
    for index,disposition in decisions:
        digest+=receipt_id(case.candidates[index].candidate_id)+bytes([disposition])
    digest+=struct.pack(">Qqq",cost,gain,marginal)
    result=bytearray(struct.pack("<QI",1,0))
    result+=wire_id(case.decision_id)+struct.pack("<I",len(selected))
    for index in selected: result+=wire_id(case.candidates[index].candidate_id)
    result+=struct.pack("<I",len(decisions))
    for index,disposition in decisions: result+=wire_id(case.candidates[index].candidate_id)+bytes([disposition])
    result+=struct.pack("<QqQq",cost,gain,remaining,marginal)+hashlib.sha256(digest).digest()+bytes(1)
    return bytes(result)
