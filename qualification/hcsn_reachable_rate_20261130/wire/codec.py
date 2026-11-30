"""Fixed-width, causal six-coordinate boundary messages. Every receiver sees integer payloads only."""
import itertools
import numpy as np

PAIRS = np.asarray(list(itertools.combinations(range(6), 2)))
PAIR_ID = np.full((6,6),-1)
PAIR_ID[PAIRS[:,0], PAIRS[:,1]] = np.arange(len(PAIRS))

def bundle(fields, widths):
    word=np.zeros(fields[0].shape,dtype=np.uint64)
    for field,width in zip(fields,widths,strict=True):
        assert np.all((field>=0)&(field<2**width))
        word=(word << width) | field.astype(np.uint64)
    return word

def unbundle(word, widths):
    fields=[]
    for width in reversed(widths):
        fields.append((word & ((1<<width)-1)).astype(np.int64))
        word=word >> width
    assert np.all(word==0)
    return fields[::-1]

def bitstream_roundtrip(words,bits):
    # One contiguous little-bit-order payload per example. No fractional frame padding.
    plane=(words[...,None] >> np.arange(bits,dtype=np.uint64)) & 1
    flat=plane.reshape(len(words),-1).astype(np.uint8)
    assert flat.shape[1]%8==0
    network=np.packbits(flat,axis=1,bitorder='little')
    restored=np.unpackbits(network,axis=1,bitorder='little').reshape(plane.shape)
    return (restored.astype(np.uint64) << np.arange(bits,dtype=np.uint64)).sum(-1)

def unpack_frame(word,old,method,bits,t,bounds):
    n=len(old);lo,hi=bounds
    if method=='dense':
        nbits=bits//6; indices=np.broadcast_to(np.arange(6),(n,6)); widths=[nbits]*6
    elif method=='cyclic':
        nbits=bits//2; indices=np.broadcast_to(2*(t%3)+np.arange(2),(n,2)); widths=[nbits]*2
    else:
        nbits=(bits-4)//2; widths=[4,nbits,nbits]
    fields=unbundle(word,widths)
    if method=='top2':
        subset=fields.pop(0)
        if np.any(subset>=len(PAIRS)):
            raise ValueError('Invalid subset identifier')
        indices=PAIRS[subset]
    values=lo+(hi-lo)*np.stack(fields,1)/((1<<nbits)-1)
    new=old.copy()
    np.put_along_axis(new,indices,values,axis=1)
    return new

def transmit(stream,method,bits,gain):
    if method=='full':
        return stream.copy()
    if method not in ('dense','top2','cyclic') or bits not in (12,24,48) or stream.shape[1:]!=(8,6):
        raise ValueError('Unsupported wire configuration')
    lo,hi=np.log1p(-gain),np.log1p(gain)
    n=len(stream); old=np.zeros((n,6)); words=[]
    for t,frame in enumerate(stream.transpose(1,0,2)):
        fields=[]
        if method=='dense':
            vals=frame; width=bits//6
        elif method=='cyclic':
            vals=frame[:,2*(t%3):2*(t%3)+2]; width=bits//2
        else:
            idx=np.sort(np.argsort(-abs(frame-old),axis=1,kind='stable')[:,:2],axis=1)
            fields=[PAIR_ID[idx[:,0],idx[:,1]]]
            vals=np.take_along_axis(frame,idx,axis=1); width=(bits-4)//2
        levels=np.rint(np.clip((vals-lo)/(hi-lo),0,1)*((1<<width)-1)).astype(np.int64)
        widths=([4] if fields else [])+[width]*levels.shape[1]
        word=bundle(fields+list(levels.T),widths)
        words.append(word)
        old=unpack_frame(word,old,method,bits,t,(lo,hi))
    words=np.stack(words,axis=1)
    replay=bitstream_roundtrip(words,bits)
    assert np.array_equal(replay,words)
    state=np.zeros((n,6)); trace=[]
    for t,word in enumerate(replay.T):
        state=unpack_frame(word,state,method,bits,t,(lo,hi))
        trace.append(state)
    return np.stack(trace,axis=1)
