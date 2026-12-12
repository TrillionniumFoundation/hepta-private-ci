"""Independent exact-rational enclosure checks; no solver or measured fit rerun."""
import hashlib,json,math,re,struct,time
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parent
Q=1<<24
def ieee(bits):
    assert re.fullmatch("[0-9a-f]{16}",bits)
    value=struct.unpack(">d",bytes.fromhex(bits))[0]
    assert math.isfinite(value)
    return F.from_float(value)
def integers(value):
    if isinstance(value,list):
        for x in value:integers(x)
    else:assert type(value) is int
def expected_rows(p,n,fine):
    state=7
    mask=(1<<64)-1
    def next_value():
        nonlocal state
        state^=(state<<13)&mask
        state^=state>>7
        state^=(state<<17)&mask
        return state
    rows=[];targets=[]
    for _ in range(n):
        row=[(next_value()%(2*Q+1)-Q) if fine else (next_value()%257-128)*Q//128 for _ in range(p-1)]+[Q]
        first=next_value()&1
        rows.append(row);targets.append([first*Q,(1-first)*Q])
    return rows,targets
def check(path):
    raw=path.read_bytes()
    def no_float(v):raise ValueError("decimal floats not admitted")
    t=json.loads(raw,parse_float=no_float,parse_constant=no_float)
    p,k=t["p"],t["k"]
    assert type(p)is int and type(k)is int and k==2
    for key in ("x","y","prior_q24"):integers(t[key])
    x,y=t["x"],t["y"];n=len(x)
    ex,ey=expected_rows(p,n,p!=4)
    assert x==ex and y==ey
    w0=[(j*7%17-8)*Q//32 for j in range(2*p)]
    w0[p-1]=Q//2;w0[2*p-1]=Q//2
    assert t["prior_q24"]==w0
    assert 1<=n<=256 and all(len(r)==p and r[-1]==Q for r in x)
    assert all(abs(v)<=8*Q for r in x+y for v in r)
    g=[sum(row[i]*row[j] for row in x) for i in range(p) for j in range(p)]
    hq=[sum(xx[j]*yy[a] for xx,yy in zip(x,y)) for a in range(k) for j in range(p)]
    assert g==list(map(int,t["gram_data_q48"])) and hq==list(map(int,t["rhs_data_q48"]))
    lam=ieee(t["lambda_bits"]);expected_lambda=F.from_float(0.1 if p==4 else 1.0/3.0 if p==15 else math.pi)
    assert lam==expected_lambda and 0<lam<=1000000
    scale,K,E,alpha,inverse_a,norm_lower,norm_upper,condition=map(ieee,t["bound_bits"])
    assert scale>0 and K>=p*scale/lam
    A=list(map(ieee,t["matrix_bits"]));h=list(map(ieee,t["rhs_bits"]));w=list(map(ieee,t["weight_bits"]))
    assert len(A)==p*p and len(h)==len(w)==k*p
    # Independently reconstruct actual native rounded conversion, +lambda and /scale.
    unscaled=[float(v)/(1<<48) for v in g]
    for i in range(p):unscaled[i*p+i]+=float(lam)
    actual_scale=max(unscaled[i*p+i] for i in range(p))
    assert F.from_float(actual_scale)==scale
    assert list(map(F.from_float,(v/actual_scale for v in unscaled)))==A
    rounded_h=[float(v)/(1<<48) for v in hq]
    for i in range(k*p):rounded_h[i]+=float(lam)*(w0[i]/Q)
    assert list(map(F.from_float,(v/actual_scale for v in rounded_h)))==h
    B=[(F(g[i*p+j],1<<48)+(lam if i==j else 0))/scale for i in range(p) for j in range(p)]
    exact_error=max(sum(abs(A[i*p+j]-B[i*p+j]) for j in range(p)) for i in range(p))
    assert E>=exact_error and alpha>=K*E and 0<=alpha<1
    assert inverse_a>=K/(1-alpha)
    exact_norm=max(sum(abs(A[i*p+j]) for j in range(p)) for i in range(p))
    assert 0<=norm_lower<=exact_norm<=norm_upper
    assert condition>=norm_upper*inverse_a and condition<=1000000
    numer=list(map(ieee,t["residual_upper_bits"]))
    denom=list(map(ieee,t["denominator_lower_bits"]))
    relative=list(map(ieee,t["relative_upper_bits"]))
    for a in range(k):
        ww=w[a*p:(a+1)*p];hh=h[a*p:(a+1)*p]
        defect=max(abs(sum(A[i*p+j]*ww[j] for j in range(p))-hh[i]) for i in range(p))
        real_denominator=exact_norm*max(map(abs,ww))+max(map(abs,hh))
        assert numer[a]>=defect
        assert 0<denom[a]<=real_denominator
        assert relative[a]>=numer[a]/denom[a] and relative[a]<=F(1,10**10)
    return {"trace":path.name,"sha256":hashlib.sha256(raw).hexdigest(),"p":p,"n":n,
            "gram_entries":p*p,"rhs_entries":p*k,"residual_components":p*k,
            "all_exact_fraction_enclosures":True,"inverse_computed":False}
def main():
    started=time.perf_counter_ns()
    paths=sorted(ROOT.glob("trace-p*-n*.json"))
    assert len(paths)==7
    result={"schema":"hepta.native-ridge-general-certificate.independent-oracle.v1",
            "traces":[check(p) for p in paths],"original_data_reconstructed":True,
            "scope":"The declared actual normalized A/h certificate, not an exact unrounded ridge solve",
            "time_ns":time.perf_counter_ns()-started}
    (ROOT/"ORACLE_RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
if __name__=="__main__":main()
