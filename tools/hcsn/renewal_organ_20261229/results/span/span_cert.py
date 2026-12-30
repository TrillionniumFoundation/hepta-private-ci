"""Exact-rational interval certificate for a single extra HCSN response."""
from pathlib import Path
import sys,json,itertools,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_cell import *

def amplitude(a,sign):
    lo,hi,_,_=bounds(a)
    return (lo-B,hi-B) if sign==1 else (B-hi,B-lo)
def gap(hold,a,sign,h=H):
    u,v=amplitude(a,sign)
    d=hold[0]**h
    return d*u,d*hold[0]*v
def sufficient(hold,a,sign,h=H):
    on,off=gap(hold,a,sign,h)
    return on-off>2*EPS and off>0
def level(hold,a,sign):
    on,off=gap(hold,a,sign)
    q=1<<22
    threshold=F(round((on+off)*q/2),q)
    assert on-EPS>threshold>off+EPS
    return threshold
def profiles(hold,ops):
    # columns [1, delay, action], no recorded transitions or answers
    return [after(op,power(hold,k))for op in ops for k in range(LIMIT+1)]
def cutoffs(hold,ops):
    return (B+level(hold,ops[1],1), B-level(hold,ops[2],-1))
def quantize(rows,prec=K):
    return tuple(tuple(int(a*prec)for a in row) for row in rows)
def stream_weights(hold,ops):
    header=tuple(int(a*Q)for a in cutoffs(hold,ops))
    coefficients=quantize(profiles(hold,ops))
    return header,coefficients
def encode(header,coefs):
    return struct.pack('<2Q',*header)+b''.join(struct.pack('<5Q',*r)for r in coefs)
def proof(root):
    core,mq=attach(root)
    hold,pos,neg,ops=init(core)
    # The dyadic coefficients under test. Verify invariance, no overflow or clipping.
    unit=F(1,1<<24)
    assert H<LIMIT
    for a in (hold,pos,neg):
        x,g,c,y,r=a
        assert min(a)>=0
        assert x+g<=F(73,100) and y<=F(77,100)
        assert c+(x+g)*BOX+3*unit<BOX and r+y*BOX+2*unit<BOX
        assert (x+g)*EPS+3*unit<EPS and y*EPS+2*unit<EPS
    d=hold[0]
    noise=abs((d-1)*B+hold[2])+hold[1]*BOX
    floor_err=(2*BOX+1)/K+F(1,Q)
    assert noise+max(floor_err,3*unit)<(1-d)*EPS
    rows=profiles(hold,ops)
    f=stream_weights(hold,ops)
    for bounds_row,weights in zip(rows,f[1],strict=True):
        assert min(bounds_row)>=0 and min(weights)>=0
        x,g,c,y,r=weights
        assert max(bounds(bounds_row))<=BOX
        max_dot=max((x+g)*int(BOX*Q)+c*Q,y*int(BOX*Q)+r*Q)
        assert max_dot<2**63 and max_dot//K<=int(BOX*Q)
    onoff={}
    for signal,sign,pulses,name in [(pos,1,PULSES[1],'A'),(neg,-1,PULSES[2],'B')]:
        a=power(signal,pulses)
        on,off=gap(hold,a,sign)
        t=level(hold,a,sign)
        low=min(on-t,t-off)
        assert low>EPS+2*unit
        first=next(n for n in range(1,36)if sufficient(hold,power(signal,n),sign))
        max_h=max(n for n in range(0,64)if sufficient(hold,a,sign,n))
        onoff[name]=dict(write=pulses,range=list(map(float,amplitude(a,sign))),
            at_h_min=float(on),after_h_max=float(off),threshold=float(t),
            raw_margin=float(low),margin_after_eps=float(low-EPS),
            first_sufficient=first,max_h_for_this_band=max_h)
    hi,lo=cutoffs(hold,ops)
    assert 0<lo<B<hi<1
    def clears(n):
        a=power(hold,n)
        l,h,_,_=bounds(a)
        return hi>h+EPS and lo<l-EPS
    assert clears(DELAY)
    for s in (hi,lo):
        assert F(float(np.float32(s)))==s and F(float(np.float32(6*(s-F(3,8)))))==6*(s-F(3,8))
    # 8u scalar absolute error for h=6*(b-.375), thresholds represented exactly.
    assert 8*unit/6 < min(v['margin_after_eps']for v in onoff.values())
    return dict(steps=H,init_clear=DELAY,minimum_certified_clear=next(i for i in range(80)if clears(i)),
        eps=float(EPS),center=float(B),box=float(BOX),residual=float(noise),
        floor_err=float(floor_err),thresholds=list(map(float,(hi,lo))),
        keep=onoff,rows=len(rows),table_sha=sha(encode(*f)),
        constants={n:[str(x)for x in a]for n,a in zip(('idle','A','B'),(hold,pos,neg))},
        source={n:sha((ROOT/n).read_bytes()) for n in ('span_cell.py','span_cert.py','span.hepta','span_build.py')})
if __name__=='__main__':
    assert __debug__
    print(json.dumps(proof(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(',',':')))
