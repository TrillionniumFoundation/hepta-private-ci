from fractions import Fraction as F
import math,json,sys,itertools
from pathlib import Path
def check(v):
    if not v:raise ValueError('certificate')
def interval(x,y):
    return range(math.ceil(x),math.floor(y)+1)
def main():
    frozen={"gram":[["4791187323148696357739508188361120409/21267647932558653966460912964485513216","2714635632958121182416509722941545/332306998946228968225951765070086144","2629467009576073371/4611686018427387904"],["2714635632958121182416509722941545/332306998946228968225951765070086144","37957227117126555232736421668605935/166153499473114484112975882535043072","-17136989718889273/288230376151711744"],["2629467009576073371/4611686018427387904","-17136989718889273/288230376151711744","291833255853608141/18014398509481984"]],"cross":[["-2449237945271344227568759260589855/20769187434139310514121985316880384","-570828681774918103004444849725611/20769187434139310514121985316880384"],["13842884731667926885374657153/162259276829213363391578010288128","214245066432963420057507036216029/2596148429267413814265248164610048"],["-16101950629331029/4503599627370496","-7200918992304517/4503599627370496"]],"weights":["1495270397805545/36028797018963968","4459747983363925/36028797018963968","-8500924911712807/144115188075855872","2975150977035579/9007199254740992","-1001500987453957/4503599627370496","-1834648977618093/18014398509481984"]}
    if len(sys.argv)>1:
        doc=json.loads(Path(sys.argv[1]).read_bytes())
        doc=doc['certificate_inputs']
        H,Y,W=([F(x)for x in doc[n]] for n in ['H','Y','W'])
        check(len(H)==48 and len(Y)==32 and len(W)==6 and all(H[3*i+2]==1 for i in range(16)))
        G=[[sum(H[3*t+i]*H[3*t+j]for t in range(16))+F(.2)*(i==j)for j in range(3)]for i in range(3)]
        B=[[sum(H[3*t+i]*Y[2*t+j]for t in range(16))for j in range(2)]for i in range(3)]
    
        check(json.loads(json.dumps(dict(gram=G,cross=B,weights=W),default=str))==frozen)
    G,B=([[F(x)for x in row]for row in frozen[k]]for k in ('gram','cross'))
    W=list(map(F,frozen['weights']))
    m=[[G[i][j]-F(.2)*(i==j)for j in range(3)]for i in range(3)]
    check(m[0][0]>0 and m[0][0]*m[1][1]>m[0][1]**2)
    check(sum(m[0][i]*(m[1][(i+1)%3]*m[2][(i+2)%3]-m[1][(i+2)%3]*m[2][(i+1)%3])for i in range(3))>0)
    def residual(w,j):
        return [sum(x*w[k]for k,x in enumerate(row))-B[i][j] for i,row in enumerate(G)]
    def norm(w):return max(map(abs,w))
    orig=[norm(residual(W[j::2],j))for j in (0,1)]
    T=F(1,10**10)
    check(max(orig)<T)
    # For G=H.T H+lambda I, every coefficient of a competing vector lies within
    # sqrt(3)*(r+r0)/lambda of the reference. 7/4 is an exact upper bound.
    def search(bits,peak):
        Q=1<<bits
        out=[]
        for j in (0,1):
            w=W[j::2]
            nearest=tuple(round(u*Q)for u in w)
            r=norm(residual([F(x,Q)for x in nearest],j))
            cap=min(peak,r)if peak is not None else r
            rad=F(7,4)*(cap+orig[j])/F(.2)
            ranges=[interval(Q*(x-rad),Q*(x+rad))for x in w]
            count=math.prod(map(len,ranges))
            check(count<1000000)
            # Integer numerators on a common exact denominator.
            M=[[g/Q for g in row]+[-B[i][j]]for i,row in enumerate(G)]
            den=max(t.denominator for row in M for t in row)
            M=[[int(t*den)for t in row]for row in M]
            def loss(a,b,c):return max(abs(x*a+y*b+z*c+d)for x,y,z,d in M)
            best=min(((loss(*v),v)for v in itertools.product(*ranges)),default=None)
            passed=best is not None and F(best[0],den)<=cap
            out.append(dict(nearest_max=float(r),count=count,passed=passed,
                 best=best[1]if passed else None,peak=float(F(best[0],den))if passed else None))
        return out
    q24=search(24,None)
    history={}
    for bits in range(24,45):
        row=search(bits,T)
        history[bits]=row
        if all(v['passed']for v in row):break
    check(all(v['passed']for v in history[bits])and bits>24)
    print(json.dumps(dict(source_peak=max(map(float,orig)),q24=q24,minimum_fraction_bits=bits,
         infeasible_predecessor=history[bits-1],admissible=history[bits]),separators=(',',':')))
if __name__=='__main__':main()
