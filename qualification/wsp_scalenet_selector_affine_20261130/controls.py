"""Independent manufactured Fraction and wire qualification; no actual data."""
from fractions import Fraction as Q
from pathlib import Path
import hashlib, json, math, os, struct, subprocess, sys, time
ROOT = Path(__file__).resolve().parent
N, D, J, K = 692, 64, 3, 16
NT, NB = J*K*N, J*K
NP, NW, NC = N*D, J*K*D, J*D
EXE = Path(sys.argv[1]).resolve()
OUT = ROOT / "execution"
CALLS = []
def pin(b):
    return {"bytes":len(b), "sha256":hashlib.sha256(b).hexdigest()}
def put(name,b):
    with (OUT/name).open("xb") as f:
        f.write(b);f.flush();os.fsync(f.fileno())
def bits(x):
    return struct.unpack("<I",struct.pack("<f",float(x)))[0]
def value(w):
    return struct.unpack("<f",struct.pack("<I",w))[0]
def exact(w):
    x=value(w)
    if not math.isfinite(x):raise ValueError("nonfinite oracle word")
    return Q.from_float(x)
def rn(x):
    try:return value(bits(x))
    except OverflowError:return math.copysign(math.inf,float(x))
def wire(a,b):
    return b"HSAC0001"+struct.pack("<"+"I"*(NT+NB),*(a+b))
def run(name,payload,success):
    t=time.monotonic()
    r=subprocess.run([str(EXE)],input=payload,capture_output=True,timeout=5,check=False)
    CALLS.append({"name":name,"returncode":r.returncode,"wall_seconds":time.monotonic()-t,
                  "input":pin(payload),"stdout":pin(r.stdout),"stderr":pin(r.stderr)})
    put(name+".stdin.bin",payload);put(name+".stdout.bin",r.stdout);put(name+".stderr.txt",r.stderr)
    if success:
        assert r.returncode==0 and r.stderr==b""
        assert len(r.stdout)==8+4*(NP+NW+NC) and r.stdout[:8]==b"HSACOUT1"
        z=list(struct.unpack("<"+"I"*(NP+NW+NC),r.stdout[8:]))
        return z[:NP],z[NP:NP+NW],z[NP+NW:]
    assert r.returncode==2 and r.stdout==b"" and r.stderr
    return None
def main():
    a=[]
    for j in range(J):
        for k in range(K):
            for i in range(N):
                q=Q(0) if j==0 else (Q((i%7)-3,32)*(k+1) if j==1 else Q(((i+3*k)%11)-5,32))
                a.append(bits(q))
    a[0]=0x80000000
    a[-1]=1
    b=[bits(Q(3*j+k-5,8)) for j in range(J) for k in range(K)]
    b[1]=0x80000000
    a_before,b_before=a[:],b[:]
    encoded=wire(a,b)
    p,w,c=run("AFFINE",encoded,True)
    assert a==a_before and b==b_before
    # Check complete word mapping, including every zero padding word.
    for i in range(N):
        for lane in range(D):
            expected=a[lane*N+i] if lane<J*K else 0
            assert p[i*D+lane]==expected
    for j in range(J):
        for k in range(K):
            for lane in range(D):
                assert w[(j*K+k)*D+lane]==(0x3f800000 if lane==j*K+k else 0)
        for lane in range(D):
            assert c[j*D+lane]==((b[lane]^0x80000000) if j*K<=lane<(j+1)*K else 0)
    assert len(p+w+c)==47552
    vectors=[]
    vectors.append([Q(0)]*N)
    e=[Q(0)]*N;e[0]=Q(1);vectors.append(e)
    e=[Q(0)]*N;e[-1]=Q(1);vectors.append(e)
    vectors.append([Q(i%5-2,16) for i in range(N)])
    exact_checks=0
    for u in vectors:
        projected=[sum((exact(p[i*D+lane])*u[i] for i in range(N)),Q(0)) for lane in range(D)]
        for j in range(J):
            centered=[projected[lane]-exact(c[j*D+lane]) for lane in range(D)]
            for k in range(K):
                desired=sum((exact(a[(j*K+k)*N+i])*u[i] for i in range(N)),Q(0))+exact(b[j*K+k])
                actual=sum((exact(w[(j*K+k)*D+lane])*centered[lane] for lane in range(D)),Q(0))
                assert actual==desired
                exact_checks+=1
    malformed=[
        ("BAD_MAGIC",b"BADWIRE!"+encoded[8:]),
        ("SHORT",encoded[:-4]),
        ("TRAILING",encoded+b"\0\0\0\0"),
    ]
    for name,index,bad in [("A_NAN",23,0x7fc00001),("A_INF",23,0x7f800000),("BIAS_NEG_INF",NT+47,0xff800000)]:
        v=bytearray(encoded);v[8+4*index:12+4*index]=struct.pack("<I",bad);malformed.append((name,bytes(v)))
    for name,payload in malformed:run(name,payload,False)
    # Finite unselected weights can overflow on the actual mark-bound input box.
    big=[0]*NT
    for i in range(N):big[K*N+i]=0x7f7fffff
    bp,bw,bc=run("CROSS_BLOCK",wire(big,[0]*NB),True)
    mark=value(bits(.085))
    acc=0.0;overflow_at=None
    for i in range(N):
        acc=rn(acc+rn(value(bp[i*D+K])*mark))
        if not math.isfinite(acc):
            overflow_at=i;break
    assert overflow_at is not None and acc==math.inf
    h=[0.0]*D;h[K]=acc
    selected_reduction=sum(value(bw[lane])*(h[lane]-value(bc[lane])) for lane in range(D))
    assert math.isnan(selected_reduction)
    assert all(value(big[i])==0.0 for i in range(K*N))
    # A +0 accumulation may erase a selected -0 sign without real-value error.
    negative_zero=value(0x80000000)
    selected_negative_zero=rn(negative_zero*1.0)
    accumulated=rn(0.0+selected_negative_zero)
    assert bits(selected_negative_zero)==0x80000000 and bits(accumulated)==0
    # Source-conditional conservative pooling enclosure, not a hardware proof.
    unit=Q(1,2**24);eta=Q(1,2**149);C=Q.from_float(mark)
    bound=((C+7*eta/8)/(1-7*unit))*(1+unit)+eta
    for k in range(1,9):
        s=0.0
        for _ in range(k):s=rn(s+mark)
        mean=rn(s/k)
        assert Q.from_float(mean)<=bound
    report={"schema":"selector-affine-independent-manufactured-v1","status":"PASS",
      "groups_run":3,"native_calls":len(CALLS),"positive_native_calls":2,
      "negative_native_calls":6,"exact_affine_coordinate_checks":exact_checks,
      "complete_output_words_checked":47552,"manufactured_input_vectors":4,
      "cross_block_overflow_first_zero_based_term":overflow_at,
      "cross_block_zero_times_infinity_propagates_nan":True,
      "selected_negative_zero_may_become_positive_zero":True,
      "pooling_bound_scope":"8 deterministic RN examples; theorem remains conditional on source and primitive contracts",
      "calls":CALLS,"native_binary":pin(EXE.read_bytes()),
      "protocol_sha256":hashlib.sha256((ROOT/"PROTOCOL.json").read_bytes()).hexdigest(),
      "actual_checkpoints_read":0,"actual_pooled_rows_read":0,"actual_model_forwards":0,
      "candidate_quality_evaluations":0,"gradient_updates":0,"new_entropy":0,
      "numpy_imported":"numpy" in sys.modules,"torch_imported":"torch" in sys.modules}
    raw=(json.dumps(report,sort_keys=True,separators=(",",":"))+"\n").encode()
    put("CONTROL_RESULT.json",raw)
    print(json.dumps({"result":pin(raw),"groups":3,"status":"PASS","native_calls":len(CALLS)}))
if __name__=="__main__":main()
