"""Fixed, real coordinate controls. Decoder consumes only the explicit transmitted state."""
import numpy as np
from scipy.fft import dct,idct,rfft,irfft
from inputs import WIDTH,require


def chunks(x,sections):
    require(x.shape[1]%sections==0,'partition')
    return x.reshape(len(x),sections,-1)


def fourier(x):
    # Real orthonormal coordinates: DC, Nyquist, then real/imaginary parts by pair.
    f=rfft(x,norm='ortho',axis=-1)
    out=np.empty_like(x,dtype=np.float64)
    out[:,:,0]=f[:,:,0].real
    out[:,:,1]=f[:,:,-1].real
    out[:,:,2::2]=2**.5*f[:,:,1:-1].real
    out[:,:,3::2]=2**.5*f[:,:,1:-1].imag
    return out


def unfourier(coords):
    r,m,w=coords.shape
    c=np.zeros((r,m,w//2+1),dtype='complex128')
    c[:,:,0]=coords[:,:,0]
    c[:,:,-1]=coords[:,:,1]
    c[:,:,1:-1]=(coords[:,:,2::2]+1j*coords[:,:,3::2])/2**.5
    return irfft(c,n=w,axis=-1,norm='ortho')


def indices(family,m,width):
    if family=='dct_low':
        return np.arange(m)
    if family=='dct_125':
        offset=width//32
        return offset+np.arange(m)
    if family=='fft_low':
        return np.r_[0,2:m+1]
    if family=='fft_125':
        return np.arange(m)+max(2,width//32)
    raise ValueError('family')


def encode(x,m,family,sections=1):
    x=np.asarray(x,np.float64)
    require(x.ndim==2 and x.shape[1]==WIDTH and m in (64,128),'shape')
    require(m%sections==0,'dimension')
    parts=chunks(x,sections)
    width=parts.shape[-1]
    per=m//sections
    if family.startswith(('fft_','dct_')):
        z=fourier(parts) if family.startswith('fft_') else dct(parts,axis=-1,norm='ortho')
        state=z[:,:,indices(family,per,width)]
    elif family=='means':
        state=chunks(x,m).mean(axis=-1)
    elif family=='linear':
        state=x[:,np.rint(np.linspace(0,WIDTH-1,m)).astype(int)]
    else:
        raise ValueError('family')
    return state.reshape(len(x),m).astype('<f4')


def decode(state,family,sections=1):
    require(state.dtype==np.dtype('<f4') and state.ndim==2 and state.shape[1] in (64,128),'payload')
    x=state.astype(np.float64)
    r,m=x.shape
    if family=='means':
        return np.repeat(x,WIDTH//m,axis=1)
    if family=='linear':
        locations=np.rint(np.linspace(0,WIDTH-1,m)).astype(int)
        return np.stack([np.interp(np.arange(WIDTH),locations,line) for line in x])
    parts=chunks(x,sections)
    z=np.zeros((r,sections,WIDTH//sections))
    z[:,:,indices(family,parts.shape[-1],z.shape[-1])]=parts
    out=unfourier(z) if family.startswith('fft_') else idct(z,axis=-1,norm='ortho')
    return out.reshape(r,WIDTH)


def packed(x,m,sections=1):
    # An adaptive rate-matched alternative, not a fixed linear map. Each row has
    # one FP32 amplitude per segment. Each other 32-bit word holds a 12-bit
    # index and a signed 16-bit quantized coefficient (four bits unused).
    r=len(x)
    width=WIDTH//sections
    k=m//sections-1
    require(m%sections==0 and k>=1 and width<=4096,'payload')
    z=dct(chunks(x,sections),axis=-1,norm='ortho')
    chosen=np.argsort(-abs(z),axis=-1,kind='stable')[:,:,:k]
    values=np.take_along_axis(z,chosen,axis=-1)
    scale=abs(values[:,:,0]).astype('<f4')
    safe=np.where(scale>0,scale,1.).astype(float)
    levels=np.clip(np.rint(values/safe[:,:,None]*32767.),-32767,32767).astype('<i2').view('<u2')
    codes=levels.astype('<u4')<<12|chosen.astype('<u4')
    out=np.concatenate((scale.view('<u4')[:,:,None],codes),axis=2)
    return out.reshape(r,m)


def unpack(words,sections=1):
    r,m=words.shape
    require(words.dtype==np.dtype('<u4') and m in (64,128) and m%sections==0,'words')
    state=chunks(words,sections)
    scale=state[:,:,0].view('<f4').astype(float)
    codes=state[:,:,1:]
    locations=codes & 4095
    require((locations<WIDTH//sections).all() and (codes<2**28).all(),'frequency')
    values=(codes>>12).astype('<u2').view('<i2').astype(float)
    z=np.zeros((r,sections,WIDTH//sections),dtype=float)
    np.put_along_axis(z,locations,values*scale[:,:,None]/32767.,axis=-1)
    return idct(z,axis=-1,norm='ortho').reshape(r,WIDTH)


MAX24=2**24-1


def best(x,k,sections=1,kind='dct'):
    """Pick k coordinates, imposing the same quota in each segment."""
    require(k%sections==0 and kind in ('dct','fourier'),'selection')
    parts=chunks(x,sections)
    z=dct(parts,type=2,norm='ortho',axis=-1) if kind=='dct' else fourier(parts)
    order=np.broadcast_to(np.arange(z.shape[2]),z.shape)
    ranked=np.lexsort((order,-abs(z)),axis=-1)[:,:,:k//sections]
    return ranked,np.take_along_axis(z,ranked,axis=-1)


def rebuild(loc,value,kind='dct'):
    n,blocks,_=loc.shape
    z=np.zeros((n,blocks,WIDTH//blocks),dtype=np.float64)
    require((loc>=0).all() and (loc<z.shape[2]).all() and
            (np.diff(np.sort(loc,axis=2),axis=2)>0).all(),'coordinates')
    np.put_along_axis(z,loc,value,axis=-1)
    out=idct(z,type=2,norm='ortho',axis=-1) if kind=='dct' else unfourier(z)
    return out.reshape(n,WIDTH)


def q24(values):
    # Uniform, signed fixed point inside [-64,64]. Parseval bounds each coordinate.
    require(np.max(abs(values))<=64+1e-10,'scale')
    return np.clip(np.rint(values*(2**17)),-(2**23),2**23-1).astype('<i4')


def unq24(words):
    return words.astype(np.float64)/(2**17)


def bypass(loc,value):
    """Store gain and clock directly without evolving two coupled coordinates."""
    h=.8+.16*value/(.125+abs(value))
    t=.35+loc*(.6/(WIDTH-1))
    code=np.floor(np.stack([h,t],axis=-1)*2**24).astype('<u4')
    require(int(code.max())<=MAX24,'words')
    z,v=np.moveaxis(code.astype(float)/2**24,-1,0)
    offset=(z-.8)/.16
    restored=np.rint((v-.35)*(WIDTH-1)/.6).astype(int)
    require(np.array_equal(restored,loc) and abs(offset).max()<1.,'companding')
    return restored,.125*offset/(1-abs(offset))


def pack24(x,m,sections=1):
    """Use one 24-bit peak per block, then 12 address + 12 coefficient bits."""
    loc,value=best(x,m-sections,sections)
    peak=np.rint(abs(value[:,:,0])*MAX24/64.).astype('<u4')
    require(int(peak.max())<=MAX24,'peak')
    scale=peak.astype(float)*64./MAX24
    levels=np.clip(np.rint(value/np.where(scale>0,scale,1.)[:,:,None]*2047),-2047,2047)
    bits=levels.astype('<i4').view('<u4')&4095
    code=(bits<<12)|loc.astype('<u4')
    payload=np.concatenate([peak[:,:,None],code],axis=-1).reshape(len(x),m)
    require(int(payload.max())<=MAX24 and payload.dtype==np.dtype('<u4'),'packed')
    return payload


def decode24(payload,sections=1):
    require(payload.dtype==np.dtype('<u4') and int(payload.max())<=MAX24,'words')
    p=chunks(payload,sections)
    loc=(p[:,:,1:]&4095).astype(int)
    q=(p[:,:,1:]>>12).astype(int)
    q=np.where(q>=2048,q-4096,q)
    peak=p[:,:,0].astype(float)*64./MAX24
    return rebuild(loc,q*peak[:,:,None]/2047.)
