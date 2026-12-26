"""Fixed synthetic initialization and directions; no benchmark or target reads."""
import base64
import hashlib
import json
from pathlib import Path
import numpy as np
import natural400_input as inp
import natural400_heads as heads
import natural400_core as core
import natural400_media as media
import memory_codec as memory
from natural400_kernel import FrozenInnovationKernel

N=2
H=2.**-13
ATOL,RTOL=1e-8,2e-5
PACKET_ID="7a0dcb1093a1a62164d0fef97666a3e079a7412bcc4f856825837913e223f88c"
INPUT_NAMES=tuple(inp.SHAPES)
HEAD_NAMES=tuple(name+str(m) for m in range(4) for name in ("head_w","head_b"))
CONTROL_NAMES=tuple(core.SHAPES)
DIRECTION_NAMES=INPUT_NAMES+HEAD_NAMES+CONTROL_NAMES

def sine(shape,phase,frequency):
    return np.sin((np.arange(np.prod(shape),dtype="<f8").reshape(shape)+1)*frequency+phase)

def direction(shape,phase,frequency):
    value=sine(shape,phase,frequency)
    return value/np.sqrt(np.sum(value*value))

def retained_packet(source):
    """Restore the exact old synthetic Memory return; do not decode or infer masks."""
    items=[]
    for m in range(4):
        row=json.loads((Path(source)/("retained_memory_%d.json"%m)).read_bytes())
        if (row["schema"]!="hepta.natural400.retained-synthetic-memory.v1"
                or row["mode"]!=m or row["packet_identity"]!=PACKET_ID
                or row["original_returned_event_sha256"]!="d4d8faeb48db488f22e876c6834b01ba6a2ef6776c39b8422c9ef3ad98e6e73a"
                or row["original_snapshot_sha256"]!="58cc5b4735f0d52f48ba6e854a1bb2c68fc84ea8adc43f4f4bc71a2d1097ca0b"):
            raise ValueError("Exact retained synthetic packet provenance")
        raw=base64.b64decode(row["raw_base64"],validate=True)
        if len(raw)!=row["raw_bytes"] or hashlib.sha256(raw).hexdigest()!=row["raw_sha256"]:
            raise ValueError("Original observed payload words differ")
        if (type(row["values"]) is not list or type(row["missing"]) is not list
                or any(type(v) is not int for v in row["values"]+row["missing"])):
            raise ValueError("Exact retained integer words required")
        items.append(memory.Memory(m,raw,tuple(row["values"]),tuple(row["missing"]),row["raw_sha256"]))
    packet=media.ObservedPacket(tuple(items),PACKET_ID)
    media.validate_packet(packet)
    return packet

def build(source):
    embedding=sine((N,4,768),.11,.013)
    embedding/=np.sqrt(np.sum(embedding*embedding,axis=2,keepdims=True))
    parameters={
        "stem_w":.08*sine((4,4,768),.17,.019),
        "stem_b":.04*sine((4,4),.23,.31),
        "fusion_w":.06*sine((5,20),.29,.071),
        "fusion_b":.03*sine((5,),.37,.43),
        "body":.12*sine((76,),.53,.23),
        "adapter":.08*sine((8,6),.59,.29),
        "driver_raw":.07*sine((2,5),1.47,.41),
        "actor_w":.05*sine((15,3),1.53,.13),
        "actor_b":.03*sine((3,),1.59,.37)}
    directions={
        "stem_w":direction((4,4,768),.61,.031),
        "stem_b":direction((4,4),.67,.41),
        "fusion_w":direction((5,20),.71,.113),
        "fusion_b":direction((5,),.73,.47),
        "body":direction((76,),1.13,.17),
        "adapter":direction((8,6),1.19,.31),
        "driver_raw":direction((2,5),1.67,.19),
        "actor_w":direction((15,3),1.73,.23),
        "actor_b":direction((3,),1.79,.29)}
    for m,d in enumerate(heads.DIMENSIONS):
        parameters["head_w"+str(m)]=.025*sine((d,16),.13+.07*m,.0031+.0007*m)
        parameters["head_b"+str(m)]=.04*sine((d,),.23+.09*m,.011+.003*m)
        directions["head_w"+str(m)]=direction((d,16),.61+.13*m,.0047+.0003*m)
        directions["head_b"+str(m)]=direction((d,),.71+.17*m,.017+.003*m)
    packet=retained_packet(source)
    kernel=FrozenInnovationKernel(.04*sine((15,2),1.83,.17),.02*sine((2,),1.91,.31))
    if set(parameters)!=set(DIRECTION_NAMES) or sum(a.size for a in parameters.values())!=825327:
        raise ValueError("Fixed complete parameter layout")
    return {"parameters":parameters,"directions":directions,"embedding":embedding,
        "packets":(packet,packet),"kernel":kernel,
        "embedding_scope":"Two independent synthetic unit rows; not foundation outputs of this repeated packet"}

def owner(parameters,previous=None,changed=()):
    changed=set(changed)
    if previous is None or changed.intersection(INPUT_NAMES):
        iw=inp.weights(*(parameters[name] for name in INPUT_NAMES))
    else:iw=previous.input_weights
    if previous is None or changed.intersection(HEAD_NAMES):
        ho=heads.make_owner(tuple(parameters["head_w"+str(m)] for m in range(4)),
                            tuple(parameters["head_b"+str(m)] for m in range(4)))
    else:ho=previous.head_owner
    return core.make_owner(iw,ho,*(parameters[name] for name in CONTROL_NAMES))

def perturbed(fixture,name,scale,base):
    if name not in DIRECTION_NAMES:raise ValueError("Fixed direction name")
    parameters=dict(fixture["parameters"])
    parameters[name]=parameters[name]+scale*fixture["directions"][name]
    return owner(parameters,base,(name,))

def flatten_gradient(result):
    value={name:result["input_weights"][name] for name in INPUT_NAMES}
    value.update((name,result[name]) for name in CONTROL_NAMES)
    for m in range(4):
        value["head_w"+str(m)]=result["head_weights"][m]
        value["head_b"+str(m)]=result["head_biases"][m]
    return value
