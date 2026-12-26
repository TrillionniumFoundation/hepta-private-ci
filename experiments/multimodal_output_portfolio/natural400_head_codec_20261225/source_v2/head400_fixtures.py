"""Fixed synthetic head words and four input-only damaged observations."""
import numpy as np
from natural400_heads import DIMENSIONS
N=2
H=2.0**-13
ATOL=1e-8
RTOL=2e-5

def sine(shape,phase,frequency):
    i=np.arange(int(np.prod(shape)),dtype="<f8").reshape(shape)
    return np.sin((i+1)*frequency+phase).astype("<f8",copy=False)

def direction(shape,phase,frequency):
    value=sine(shape,phase,frequency)
    length=np.sqrt(np.sum(value*value))
    if not np.isfinite(length) or length<=0:raise ValueError("Fixed nonzero direction")
    return np.array(value/length,dtype="<f8",order="C",copy=True)

def build():
    weights=tuple(.025*sine((d,16),.13+.07*m,.0031+.0007*m)
                  for m,d in enumerate(DIMENSIONS))
    biases=tuple(.04*sine((d,),.23+.09*m,.011+.003*m)
                 for m,d in enumerate(DIMENSIONS))
    features=.3*sine((N,16),.31,.17)
    cotangents=tuple(.2*sine((N,64,257) if m==0 else (N,d),
                           .41+.11*m,.009+.002*m) for m,d in enumerate(DIMENSIONS))
    return {"weights":weights,"biases":biases,"features":features,
        "cotangents":cotangents,
        "weight_directions":tuple(direction((d,16),.61+.13*m,.0047+.0003*m)
                                  for m,d in enumerate(DIMENSIONS)),
        "bias_directions":tuple(direction((d,),.71+.17*m,.017+.003*m)
                                for m,d in enumerate(DIMENSIONS)),
        "feature_direction":direction((N,16),.83,.23)}

def fixture_arrays(f):
    arrays={"features":f["features"],"feature_direction":f["feature_direction"]}
    for key in ("weights","biases","cotangents","weight_directions","bias_directions"):
        for m,value in enumerate(f[key]):arrays[key+"_"+str(m)]=value
    return arrays

def observed_integer_values():
    text=tuple("A_\u00e9_\u4e2d_ _".encode("utf-8"))
    image=[(17*i+11)%256 for i in range(3072)]
    for y in range(8,24):
        for x in range(8,24):
            for c in range(3):image[96*y+3*x+c]=128
    # Deterministic nonmelodic PCM fixture, not a recording or music score.
    audio=[(7919*i+23)%65536-32768 for i in range(16000)]
    audio[0]=-32768;audio[1]=32767
    audio[4000:12000]=[0]*8000
    video=[(29*i+7)%256 for i in range(12288)]
    video[3072:9216]=[128]*6144
    return (text,tuple(image),tuple(audio),tuple(video))
