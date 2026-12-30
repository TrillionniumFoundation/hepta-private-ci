"""Post-registration extension: patch or undo one Boolean response using only the head."""
import base64,zlib
from bound import certificate
from bank import *
PAYLOAD=HERE/'LOCAL.json'
def export():
    out={}
    for (d,L,total),n in zip(CFG['tiers'],CFG['source_count']):
        A,V=compiler(d,L,n,'local')
        W=assign(A,signs(n),V)
        blob=W.tobytes()
        item=json.loads((HERE/'RESULTS.json').read_bytes())['native'][str(d)]
        assert item['branches']['local']['fingerprint']==sha(blob)
        out[str(d)]=dict(L=L,n=n,sha256=sha(blob),little_endian_f32_z=base64.b64encode(zlib.compress(blob,9)).decode())
    with PAYLOAD.open('x') as f:f.write(json.dumps(out,indent=1,sort_keys=True)+'\n')
def load_bank(d):
    obj=json.loads(PAYLOAD.read_bytes())[str(d)]
    raw=zlib.decompress(base64.b64decode(obj['little_endian_f32_z'],validate=True))
    candidate=next((L,n) for (di,L,_),n in zip(CFG['tiers'],CFG['source_count']) if di==d)
    assert candidate==(obj['L'],obj['n'])
    assert sha(raw)==obj['sha256']==json.loads((HERE/'RESULTS.json').read_bytes())['native'][str(d)]['branches']['local']['fingerprint']
    return (*candidate,np.frombuffer(raw,'<f4').copy().reshape(-1,M))
def recovered(fs,w):
    U,Q,s=fs
    # virtual query with precisely zero off-axis response
    return np.float32(float(G[0]))*(s*(U@w))
class Cell:
    """Serial, explicit two-event interface. No stream or concurrency promises."""
    def __init__(self,d):
        self.d=d
        self.L,self.n,self._W=load_bank(d)
        self._axes=factors(d,self.L,self.n)
        self._A,_=compiler(d,self.L,self.n,'local')
        self._edits=[]
        self._seq=0
    def score(self,source,query):
        return request(self.d,self.L,self.n,self._W,source,query)
    def write(self,i,j,value):
        if any(type(x) is not int for x in (i,j,value)) or not (0<=i<self.n and 0<=j<M and value in (-1,1)):
            raise ValueError('invalid position or bit')
        col=recovered(self._axes,self._W[:,j])
        if not np.isfinite(col).all() or abs(col).min()<.9:
            raise ValueError('refuse ambiguous column')
        current=np.sign(col)
        if current[i]==value:return None
        current[i]=value
        patch=transaction(self._W,self._A,current,j)
        if not np.all(recovered(self._axes,self._W[:,j])*current>.9):
            revert(self._W,patch)
            raise ValueError('failed readback')
        self._seq+=1
        self._edits.append((self._seq,patch))
        return self._seq
    def undo(self,receipt):
        if not self._edits or type(receipt) is not int or self._edits[-1][0]!=receipt:
            raise ValueError('only latest local edit can be undone')
        revert(self._W,self._edits.pop()[1])

def single_axes(d,L,n):
    x,q=events(n)
    params=compile_layout(d,L,n)
    B=[]
    Q=[]
    for i in range(M):
        b,g,s=physical(params,d,x[i%n:i%n+1],q[i:i+1])
        if i<n:B.append(b[0,::M])
        Q.append(g[0,:M])
        assert np.array_equal(b[0],np.repeat(b[0,::M],M))
        assert np.array_equal(g[0],np.tile(g[0,:M],n))
    return np.asarray(B),np.asarray(Q),s
def test(d):
    cell=Cell(d)
    n=cell.n
    expected=signs(n)
    fs=cell._axes
    W=cell._W
    original=W.tobytes()
    single=single_axes(d,cell.L,n)
    x,q=events(n)
    _,V=compiler(d,cell.L,n,'local')
    # Reusing the enclosure with matched gate on the diagonal and zeros elsewhere.
    fake=(fs[0],np.eye(M,dtype='f4')*np.float32(float(G[0])),fs[2])
    # The regular comparer charges BOTH missing off-diagonal mass and ideal leakage.
    # For this known diagonal, apply the same R and rounding bounds to the exact product.
    witness=certificate(fake,cell._A,V,'local')
    r=witness['source_error']
    exact_gate_err=abs(F(float(fake[1][0,0]))*F(float(V[0,0]))-1)
    reread_error=r+(1+r)*float(exact_gate_err)+witness['rounding']+1e-13
    # Also enclose the actual individual GEMV shapes separately.
    standalone_error=certificate(single,cell._A,V,'local')['uniform_score_error']
    assert reread_error<.1
    delta=float(abs(single[1]-fs[1]).max())
    assert cell.write(0,0,1) is None
    receipts=[]
    tested=0
    worst=5.
    try:
        cell.write(n,0,-1)
    except ValueError:pass
    else:raise AssertionError()
    for i in range(n):
        for j in range(M):
            expected[i,j]*=-1
            ticket=cell.write(i,j,int(expected[i,j]))
            assert ticket is not None
            receipts.append(ticket)
            y=compact(fs,W)
            assert np.all(y*expected>0)
            worst=min(worst,float((y*expected).min()))
            tested+=y.size
    count=0
    for i in range(n):
        count+=int(cell.score(x[i],q[i])*expected[i,i]>0)
    assert count==n
    assert np.all(physical_score(single,W)*expected>0)
    try:
        cell.undo(receipts[0])
    except ValueError:pass
    else:raise AssertionError()
    for h in reversed(receipts):cell.undo(h)
    assert W.tobytes()==original
    return dict(changed=n*M,compact_decisions=tested,margin=worst,restored=True,
            stale_rejected=True,invalid_rejected=True,no_op_skipped=True,
            individually_projected_gate_delta=delta,request_bound=standalone_error,
            conservative_readback_bound=reread_error,single_smoke=count,
            decoded_bytes=len(original),side_answer_bits=0)
if __name__=='__main__':
    if sys.argv[1]=='export':export()
    elif sys.argv[1]=='test':
        print(json.dumps({str(d):test(d) for d,_,_ in CFG['tiers']},sort_keys=True,indent=1))
    else:raise ValueError()
