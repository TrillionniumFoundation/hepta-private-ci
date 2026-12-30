"""Compare four anchor events under explicit dot-product contracts.
Independent name for every alternative. Do not overwrite role_rebuilt.
"""
from clock_core import *
def dot(x,w,segment,mode):
    # Dot product of float32 arrays. The software FMA arm rounds each
    # multiply-add via float64 to float32; no reassociation within a block.
    a=x.reshape(-1,x.shape[-1])
    b=w.T.copy()
    batch=np.zeros((len(a),len(w)),dtype=np.float32)
    a=a.astype('f8') if mode=='fma' else a
    b=b.astype(a.dtype)
    start=0
    while start<len(b):
        remain=len(b)-start
        length=segment if remain>=2*segment else ((remain+31)//32*16 if remain>segment else remain)
        stop=min(len(b),start+length)
        part=np.zeros_like(batch)
        for j in range(start,stop):
            part[:]=a[:,j,None]*b[j,None,:]+part
        batch+=part
        start=stop
    return batch.reshape(*x.shape[:2],len(w))
def experiment(prefix,segment=1024,mode='fma'):
    def linear(x,w,b):
        return dot(x,w,segment,mode)+b
    batched.linear=linear
    return compile_clock(prefix,*generate(4))

if __name__=='__main__':
    for block in (384,320,512,256):
        r=experiment('balance_'+str(block),block)
        if r['match_split']:
            break
