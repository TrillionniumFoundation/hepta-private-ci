"""Bound equation and dimension bit planes, in logical order. No question or answer data."""
from hashlib import sha256
from pathlib import Path
import importlib.util
import sys
import numpy as np

D=Path(__file__).resolve().parent
E=D.parent
JOINT=E/"joint_scale"
LOGIC_PIN="0f2a29945254faabf5bc7d31c963e4889d973280b099302d8f05a6b1105a2221"
CONTROLLER="b751a73a75065a5ed314d3e6570c205c49d75a85b1038739b5422390e72977ee"
UNITS="2b5f5a42e506e988fe9c0f1f7d642a0ba62672964328e23ef1acebd7c58d71c1"
UNIT_START=24*1024*28+873600
CONTROL_START=UNIT_START+4*17*17*8
END=CONTROL_START+4096*28

def sha(raw):return sha256(raw).hexdigest()

def load_logic():
    source=JOINT/"logic.py"
    if sha(source.read_bytes())!=LOGIC_PIN:raise ValueError("unbound logic")
    paths=sys.path[:]
    previous=sys.modules.pop("geometry",None)
    try:
        sys.path[:0]=[str(JOINT),str(E)]
        spec=importlib.util.spec_from_file_location("_quantity_joint_logic",source)
        logic=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(logic)
        return logic
    finally:
        sys.path[:]=paths
        sys.modules.pop("geometry",None)
        if previous is not None:sys.modules["geometry"]=previous

logic=load_logic()
NAMES=logic.NAMES
OPS=logic.OPS

def checked(table,shape,pin):
    if not isinstance(table,np.ndarray) or table.shape!=shape or table.dtype!=np.uint8:
        raise ValueError("expected uint8 field with shape "+str(shape))
    data=np.asarray(table).tobytes(order="C")
    if sha(data)!=pin:raise ValueError("unrecognized field or bit error")
    return np.frombuffer(data,np.uint8).reshape(shape)

def tables(controller=None,units=None):
    if controller is None:controller=logic.bits([logic.control(i) for i in range(4096)],28)
    if units is None:units=logic.units().reshape(4,17,17,8)
    return checked(controller,(4096,28),CONTROLLER),checked(units,(4,17,17,8),UNITS)

def from_tape(tape):
    """Only consume these two fields of a logical bit stream. Do not attest the whole image."""
    if not isinstance(tape,np.ndarray) or tape.dtype!=np.uint8 or tape.size<END:raise ValueError("logical bits")
    z=tape.ravel(order="C")
    return tables(z[CONTROL_START:END].reshape(4096,28),z[UNIT_START:CONTROL_START].reshape(4,17,17,8))

def from_layers(decoded):
    """Inverse shared physical row placement, for bit images after score thresholding."""
    if (not isinstance(decoded,np.ndarray) or decoded.dtype!=np.uint8 or
            decoded.shape not in ((30,2048,28),(38,2560,28))):
        raise ValueError("layered bit image")
    layers,width,_=decoded.shape
    # Both tiers use exactly the same first 61,440 logical rows.
    common=np.concatenate([decoded[:24,:1024].reshape(-1,28),decoded[:24,1024:2048].reshape(-1,28),
                           decoded[24:30,:2048].reshape(-1,28)])
    return from_tape(common)

class Field:
    def __init__(self,controller,units):
        self.identity=dict(controller=CONTROLLER,units=UNITS,
            controller_source="logic" if controller is None else "input",
            units_source="logic" if units is None else "input")
        c,u=tables(controller,units)
        self.controls=tuple(int(w) for w in logic.decode(c))
        self.exponents=logic.decode(u).astype("u1").tobytes()

    def control(self,key):
        if type(key) is not int or not 0<=key<4096:raise ValueError("key")
        word=self.controls[key]
        if (word>>11)!=key:raise ValueError("misbound control")
        return word&7,(word>>3)&3,(word>>5)&3,(word>>7)&3,(word>>9)&3

    def unit(self,op,x,y):
        output=[]
        for left,right in zip(x,y,strict=True):
            word=self.exponents[(op*17+left+8)*17+right+8]
            if word>>6!=op:return 4,None,None
            if (word&63)==31:return (2 if op<2 else 3),None,None
            if not 32<=word&63<=48:return 4,None,None
            output.append((word&31)-8)
        return 0,op,tuple(output)
