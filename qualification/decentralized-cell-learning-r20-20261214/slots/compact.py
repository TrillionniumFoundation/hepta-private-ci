"""Additional lossy codebooks. Every candidate must pass a separate joint sign proof."""
from integer import *
GROUPS=[(slice(0,10),0),(slice(10,19),4)]
def encode(W,R,bits):
    # keep row 5 as a reference for the center and remove the same offset from all rows
    center=np.concatenate([W[:5],W[6:]])-W[5]
    if bits==0:parts=[center.astype('<f4').tobytes()]
    else:
        scale=(np.max(np.abs(center),axis=0)/32767.).astype('<f4')
        assert (scale>0.).all()
        quant=np.rint(center/scale)
        assert np.max(np.abs(quant))<=32767
        parts=[scale.tobytes(),quant.astype('<i2').tobytes()]
    for sl,offset in GROUPS:
        a=R[sl,offset:offset+2]
        blocks=np.delete(R[sl],slice(offset,offset+3),axis=1)
        assert np.abs(blocks).max()<1.e-9 and np.abs(R[sl].sum(1)).max()<1.e-9
        if bits in (0,16):
            parts.append(a.astype('<f2').tobytes())
        else:
            assert bits==8
            sc=(np.max(np.abs(a),axis=(0,1))/127.).astype('<f4')
            assert (sc>0.).all()
            q=np.rint(a/sc)
            assert np.max(np.abs(q))<=127
            parts.extend([sc.tobytes(),q.astype('i1').tobytes()])
    return b''.join(parts)

def decode(blob,bits):
    data=memoryview(blob)
    pointer=0
    def take(dtype,*shape):
        nonlocal pointer
        size=np.dtype(dtype).itemsize*int(np.prod(shape))
        arr=np.frombuffer(data[pointer:pointer+size],dtype=dtype).astype('f8').reshape(*shape)
        pointer+=size
        return arr
    W=np.zeros((7,129))
    if bits==0:
        c=take('<f4',6,129)
    else:
        sc=take('<f4',129)
        c=sc*take('<i2',6,129)
    W[:5],W[6:]=c[:5],c[5:]
    R=np.zeros((19,7,129))
    for sl,offset in GROUPS:
        m=sl.stop-sl.start
        if bits in (0,16):a=take('<f2',m,2,129)
        else:
            sc=take('<f4',129)
            a=sc*take('i1',m,2,129)
        R[sl,offset:offset+2]=a
        R[sl,offset+2]=-a.sum(1)
    assert pointer==len(data)
    return W,R

def compare(args):
    H,d=aligned(args.work)
    W,R=obtain()
    results={}
    for bits in (8,16,0):
        b=encode(W,R,bits)
        A,B=decode(b,bits)
        r=audit(H,d['truth'],d['forced'],A,B,require=False)
        result=dict(codebook_bytes=len(b),codebook_sha=hashlib.sha256(b).hexdigest(),
                    valid=min(r['common_certified'],r['switch_certified'])>0,bound=r)
        results[str(bits)]=result
        print(bits,result['valid'],r['common_certified']/r['denominator'],r['switch_certified']/r['denominator'],
                file=sys.stderr,flush=True)
    return results

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    sub=argparse.ArgumentParser()
    sub.add_argument('--work',type=Path,required=True)
    sub.add_argument('--verify',action='store_true')
    args=sub.parse_args()
    q=compare(args)
    if args.verify:
        assert q==json.loads((SLOT_BASE/'compact.json').read_text())
        print('verified packed table bounds')
    else:print(json.dumps(q,sort_keys=True,indent=2))
