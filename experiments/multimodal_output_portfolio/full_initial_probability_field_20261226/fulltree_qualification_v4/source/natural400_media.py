"""Input-only canonical output composition for the full400 research bridge."""
from dataclasses import dataclass
import hashlib
import numpy as np
import memory_codec as memory
import neural_media_codecs as codec
from natural400_common import checked

@dataclass(frozen=True)
class ObservedPacket:
    memories:tuple
    identity:str

def _seal(memories):
    h=hashlib.sha256(b"natural400.visible-packet.v1\0")
    for m,item in enumerate(memories):
        if type(item) is not memory.Memory or item.mode!=m or type(item.raw) is not bytes:
            raise ValueError("Four ordered canonical input memories required")
        if (type(item.values) is not tuple or type(item.missing) is not tuple
                or any(type(x) is not int for x in (*item.values,*item.missing))
                or item.sha256!=hashlib.sha256(item.raw).hexdigest()):
            raise ValueError("Input memory representation differs")
        h.update(str(m).encode()+b"\0"+str(len(item.raw)).encode()+b"\0"+item.raw)
        h.update(repr(item.values).encode("ascii")+b"\0"+repr(item.missing).encode("ascii")+b"\0")
    return h.hexdigest()

def admit_packet(raw_inputs):
    if type(raw_inputs) is not tuple or len(raw_inputs)!=4 or any(type(x) is not bytes for x in raw_inputs):
        raise ValueError("Four explicit observed payloads required")
    items=tuple(memory.admit(m,raw_inputs[m]) for m in range(4))
    return ObservedPacket(items,_seal(items))

def validate_packet(packet):
    if type(packet) is not ObservedPacket or len(packet.memories)!=4 or _seal(packet.memories)!=packet.identity:
        raise ValueError("Input packet words changed")

def missing_fraction(packet):
    validate_packet(packet)
    return np.array([len(item.missing)/len(item.values) if item.values else 0
                     for item in packet.memories],dtype="<f8")

def compose(packet,head_rows):
    """No targets, target lengths, reward laws or target-derived masks are inputs."""
    validate_packet(packet)
    if type(head_rows) is not tuple or len(head_rows)!=4:
        raise ValueError("All four complete head rows are required")
    payloads=[];decoded=[];visible=[]
    for m,item in enumerate(packet.memories):
        shape=(64,257) if m==0 else (codec.LENGTHS[m],)
        checked(head_rows[m],shape,"complete head row")
        values=list(item.values)
        if m==0:
            for offset in item.missing:
                values[offset]=33+int(np.argmax(head_rows[m][offset,33:127]))
        else:
            if np.any(np.abs(head_rows[m])>1):
                raise ValueError("Numeric head output outside tanh range")
            for offset in item.missing:
                value=float(head_rows[m][offset])
                values[offset]=int(round(32767*value if m==2 else 127.5*(value+1)))
        raw=memory.serialize_integers(m,tuple(values))
        output=codec.decode(m,raw)
        memory.assert_visible(item,output)
        payloads.append(raw);decoded.append(output)
        visible.append({"mode":m,"visible_sample_count":item.visible_count,
                        "missing_sample_count":len(item.missing),
                        "output_bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
    return {"payloads":tuple(payloads),"decoded":tuple(decoded),"visible":tuple(visible),
            "observation_identity":packet.identity,
            "target_accesses":0,"complete_heads_consumed":4}

def exact_reward(packet,emitted,targets):
    """Post-generation evaluation, separate from target-free composition."""
    validate_packet(packet)
    if type(targets) is not tuple or len(targets)!=4:
        raise ValueError("Four explicit reward targets required")
    if emitted.get("observation_identity")!=packet.identity:
        raise ValueError("Returned media belong to a different observation")
    memory.reward_corruption_check(packet.memories,targets)
    qualities=[]
    for m,(raw,previous) in enumerate(zip(emitted["payloads"],emitted["decoded"])):
        current=codec.decode(m,raw)
        if current!=previous:
            raise ValueError("Retained emitted bytes and decoder return differ")
        memory.assert_visible(packet.memories[m],current)
        qualities.append(codec.quality(m,current,targets[m]))
    return {"per_modality":tuple(qualities),"joint":codec.joint_quality(qualities),
            "objective":"mean(quality)/2+min(quality)/2",
            "quality_is_exact_rational":True,"soft_gradient_claimed":False}
