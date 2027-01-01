"""Exact actual-word B49 geometry; no radial repair or alternate candidate."""
from fractions import Fraction as F
import hashlib
import math
import struct

MUTABLE=tuple(range(144,192))+(195,)
PROTECTED=tuple(i for i in range(196) if i not in MUTABLE)
RHO_SQUARED=F(7473634191514381335401,18889465931478580854784)


def decode(raw):
    if type(raw) is not bytes or len(raw)!=1568:
        raise ValueError('complete original196 F64 body')
    values=struct.unpack('<196d',raw)
    if not all(math.isfinite(x) for x in values):
        raise ValueError('all196 finite actual parameter words')
    return values


def exact_beta(raw,work):
    values=decode(raw)
    return tuple(work.value(F.from_float(values[j])) for j in MUTABLE)


def serialize(parent,point):
    decode(parent)
    if type(point) not in (list,tuple) or len(point)!=49 or any(type(x) is not str for x in point):
        raise ValueError('one complete49 absolute-parameter hexadecimal proposal')
    values=[]
    for word in point:
        if len(word)>32:raise ValueError('bounded canonical F64 hexadecimal word')
        value=float.fromhex(word)
        if not math.isfinite(value) or value.hex()!=word:
            raise ValueError('finite canonical F64 hexadecimal proposal')
        values.append(value)
    out=bytearray(parent)
    for index,value in zip(MUTABLE,values):
        out[index*8:index*8+8]=struct.pack('<d',value)
    return bytes(out)


def check(parent,candidate,work):
    p,c=decode(parent),decode(candidate)
    protection=all(parent[i*8:i*8+8]==candidate[i*8:i*8+8] for i in PROTECTED)
    squared=F(0);deltas=[]
    for i in MUTABLE:
        delta=work.sub(F.from_float(c[i]),F.from_float(p[i]));deltas.append(delta)
        squared=work.add(squared,work.mul(delta,delta))
    changed=[i for i in range(196) if parent[i*8:i*8+8]!=candidate[i*8:i*8+8]]
    return dict(finite196=True,protected147_exact=protection,
        changed_body_word_indices=changed,mutable49_body_indices=list(MUTABLE),
        actual_squared_edit_norm=str(squared),original_rho_squared=str(RHO_SQUARED),
        exact_radius_pass=squared<=RHO_SQUARED,
        actual_word_gate=protection and squared<=RHO_SQUARED,
        parent_sha256=hashlib.sha256(parent).hexdigest(),candidate_sha256=hashlib.sha256(candidate).hexdigest(),
        exact_mutable_deltas=[str(x) for x in deltas],candidate_bytes=1568,
        repaired_or_rescaled=False,Q147_direction_box_used=False)
