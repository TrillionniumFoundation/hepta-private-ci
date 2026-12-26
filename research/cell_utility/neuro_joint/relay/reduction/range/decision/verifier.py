"""Synchronous trusted batch model. No implicit substitution on missing responses."""
import numpy as np

from ....model import check,sigmoid
from ...tree import readout
from ..codecs import share_decode,share_encode


EPS = 1.e-12


def widen(low,high):
    err = EPS*(1.+np.maximum(np.abs(low),np.abs(high)))
    return np.nextafter(low-err,-np.inf),np.nextafter(high+err,np.inf)


def interval(x,r,p):
    low,high = widen(x-r+p["b"],x+r+p["b"])
    low,high = widen(np.tanh(low),np.tanh(high))
    for weights,bias,activation in ((p["u"],p["c"],np.tanh),(p["r"],p["o"],sigmoid)):
        pos,neg = np.maximum(weights,0.),np.minimum(weights,0.)
        low,high = widen(low@pos+high@neg+bias,high@pos+low@neg+bias)
        low,high = widen(activation(low),activation(high))
    return np.maximum(low,0.),np.minimum(high,1.)


def coarse(x,r,p):
    center = sigmoid(readout(x,p)[0])
    bound = .25*(r@np.abs(p["u"])@np.abs(p["r"]))
    low,high = widen(center-bound,center+bound)
    return np.maximum(low,0.),np.minimum(high,1.)


def dispatch(values,power):
    root = values[0].copy()
    radius = np.zeros((len(root),1))
    size = 0
    for i in range(1,8):
        raw = share_encode(values[i],power[i])
        received,error = share_decode(raw,power[i],len(root))
        root += received
        radius += error
        size += len(raw)
    return root,np.broadcast_to(radius,root.shape),size


def request_mask(lo,hi):
    check(np.isfinite(lo).all() and np.isfinite(hi).all() and
          np.all((lo<=hi)&(lo>=0)&(hi<=1)),"bounds")
    return (lo<=.5)&(hi>.5)


def send(source,requested,frame):
    n = int(requested.sum())
    check(requested.dtype==np.bool_ and source.shape==(len(requested),5) and
          frame==bytes([1])*n,"request")
    return source[requested].astype("<f8").tobytes()


def receive(raw,n):
    check(n>=0 and len(raw)==n*40,"payload")
    rows = np.frombuffer(raw,"<f8").reshape(n,5)
    check(np.isfinite(rows).all(),"nonfinite")
    return rows


def request_bytes(mask,batch):
    count = 0
    for j in range(0,len(mask),batch):
        sub = mask[j:j+batch]
        packed = np.packbits(sub,bitorder="little")
        bits = np.unpackbits(packed,bitorder="little")
        check(np.array_equal(sub,bits[:len(sub)]) and not bits[len(sub):].any(),"bitmap")
        count += packed.nbytes
    return 7*count


def retry(values,root,mask,p):
    check(root.shape==(len(mask),5) and values.shape==(8,len(mask),5),"shape")
    n = int(mask.sum())
    # The selector indexes a synchronized batch. Actual identifiers or an
    # explicit bitmap are required when the transport lacks this context.
    ask = bytes([1])*n
    subtotal = values[0,mask].copy()
    response = 0
    for i in range(1,8):
        frame = send(values[i],mask,ask)
        subtotal += receive(frame,n)
        response += len(frame)
    merged = root.copy()
    merged[mask] = subtotal
    return sigmoid(readout(merged,p)[0]),7*len(ask),response
