"""Typed, bounded HCSNQ001 scientific QVI model format; no activation authority."""
import struct
import numpy as np

MAGIC = b'HCSNQ001'
SHAPES = {'input': (4,5), 'bias': (8,), 'raw_gains': (8,2), 'links': (24,),
          'initial_boundary': (8,), 'readout': (8,10), 'offset': (10,)}
CONSTANTS = (-.5,.25,.5,1.,.2,.1,-.45,-.05,1.5,2.,.05)
DIMENSIONS = (8,4,5,10,40,8)
HEADER = MAGIC + struct.pack('>5I6H',1,1,7,166,1,*DIMENSIONS) + struct.pack('<11d',*CONSTANTS)
for shape in SHAPES.values():
    HEADER += struct.pack('>3HI',len(shape),shape[0],shape[1] if len(shape)>1 else 1,int(np.prod(shape)))
assert len(HEADER)==198


def encode(parameters):
    if set(parameters) != set(SHAPES):raise ValueError('parameter_names')
    arrays=[]
    for name,shape in SHAPES.items():
        value=np.asarray(parameters[name],dtype='<f8')
        if value.shape!=shape or not np.isfinite(value).all():raise ValueError('shape_or_nonfinite:'+name)
        arrays.append(value)
    if np.any(np.logaddexp(0.,arrays[2])<=0):raise ValueError('nonpositive_represented_gain')
    return HEADER + b''.join(a.tobytes(order='C') for a in arrays)


def decode(data):
    if len(data)!=1526:raise ValueError('length')
    if data[:198]!=HEADER:raise ValueError('header')
    flat=np.frombuffer(data[198:],dtype='<f8');start=0;result={}
    for name,shape in SHAPES.items():
        count=int(np.prod(shape));result[name]=flat[start:start+count].reshape(shape).copy();start+=count
    encode(result)
    return result


PROFILE_TEXT = {'schema_profile_digest': 'hepta.hcsn.qvi.v1.HCSNQ001.f64le.166-parameters.8-cells.40-active.8-age.10-logits', 'runtime_tuple_digest': 'hepta.hcsn.qvi.v1.full-law-qvi.euler-fifo.b3-new-frame.dt-0.0125.boundary-only', 'device_profile_digest': 'hepta.hcsn.qvi.v1.native-cpu.f64.exp-expm1-ln1p.no-quantization', 'objective_class_digest': 'hepta.hcsn.qvi.v1.ten-class-logits', 'compatibility_digest': 'hepta.hcsn.qvi.v1.external-normalized-5-features.1-through-16384-steps.learned-initial-boundary', 'normalization_digest': 'hepta.hcsn.qvi.v1.external-normalized-f64-5-features.no-input-transform'}

def profile_digests():
    import hashlib
    return {key: hashlib.sha256(value.encode()).hexdigest() for key,value in PROFILE_TEXT.items()}
