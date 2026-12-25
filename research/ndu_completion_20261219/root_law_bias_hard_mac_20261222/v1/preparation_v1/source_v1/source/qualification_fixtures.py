"""Synthetic finite fixtures only; importing this module does not evaluate them."""
from fractions import Fraction as F
import io
import struct
import warnings
import zipfile
from exact_cost import Q,DIM,ROWS,record

HALF="0x1.0000000000000p-1"
ZERO="0x0.0p+0"
ONE="0x1.0000000000000p+0"


def vec(first=0):
    return (F(first),)+(F(0),)*(DIM-1)


def npy(payload,descr="<f8",shape=(1,),header=None,version=1):
    value=header if header is not None else repr(dict(descr=descr,fortran_order=False,shape=shape))
    width=2 if version==1 else 4
    encoded=value.encode("ascii")
    encoded+=b" "*((16-(8+width+len(encoded)+1)%16)%16)+b"\n"
    return b"\x93NUMPY"+bytes([version,0])+len(encoded).to_bytes(width,"little")+encoded+payload


def archive(items):
    target=io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore",UserWarning)
        with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED) as result:
            for name,payload in items:
                result.writestr(name,payload)
    return target.getvalue()


def rows():
    for index in range(ROWS):
        yield dict(input_index=index,identifier=index,p0_counts=[Q]+[0]*9,
            actor0_counts=[[0,0,Q] for _ in range(10)],
            actor2_probability_hex=[[HALF,HALF,ZERO] for _ in range(10)],
            image_i_hex=[[HALF]*DIM for _ in range(10)])


def inputs():
    alpha=[[ZERO,ONE,ZERO]]+[[ZERO,ZERO,ZERO] for _ in range(DIM-1)]
    return alpha,[ONE]*DIM


def summary(macs=F(0),root_lower=1<<160,quality=F(0),pixel=F(0)):
    return dict(rows=512,input_ids=list(range(512)),
        root_net_CE_gain=dict(lo=str(root_lower),hi=str(root_lower),denominator_power=160),
        mean_delta={k:record(v) for k,v in dict(quality=quality,reward=F(0),correct=F(0),
                                             pixel_error=pixel,macs=macs).items()})
