"""Local reversible variants of English 'two' only. All other rows invariant.
Source and coefficient tables are copied in memory; the parent is never edited."""
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec
from hashlib import sha256
import numpy as np
import av_voice_source as base

SOURCE='a6b2c9b676523368e93a14638c466b4a260adfc61299f99e3ee8f4088968e3a1'
OLD='cl18 t16 asp42 uh33 uu218'
# /t/ burst, aspirated rounded onset, fronted and rounded /u/ targets
EXTRA={
 'tx':base.unit(255,1720,2550,0,.61,5210,1370,h=.015),
 'hx':base.unit(305,1420,2240,0,.048,4350,2050,h=.25,b=1.65),
 'ux':base.unit(270,1480,2300,.82),
 'uy':base.unit(290,1210,2250,.94),
 'uz':base.unit(275,1030,2200,.83),
}
# Each proposal is an explicit timing/phoneme edit, not an optimizer.
RULES={
 'old':OLD,
 'round':'cl18 t16 asp42 uu230',
 'front':'cl18 tx13 hx40 ux70 uy120 uz72',
 'brief':'cl18 tx11 hx29 uy65 uz146',
}
def isolated(profile='old',styles=None):
    p=Path(base.__file__)
    if sha256(p.read_bytes()).hexdigest()!=SOURCE or base.DIGITS[2]!=OLD:raise ValueError('unrecognized base')
    spec=spec_from_file_location('private_acoustic_copy',p)
    obj=module_from_spec(spec)
    spec.loader.exec_module(obj)
    obj.DIGITS=(*obj.DIGITS[:2],RULES[profile],*obj.DIGITS[3:])
    if profile in ('front','brief'):obj.UNITS.update(EXTRA)
    if styles is not None:obj.STYLES=tuple(styles)
    return obj

def fixed(engine,index,profile='old',style=0):
    return isolated(profile).pcm(engine,index,style)

def utterance(engine,category,quantity,profile='old',style=0):
    return isolated(profile).utterance(engine,category,quantity,style)

def stream(first,second,gap):
    return np.concatenate((np.zeros(1400,'<i2'),first,np.zeros(gap,'<i2'),second,np.zeros(2300,'<i2')))
