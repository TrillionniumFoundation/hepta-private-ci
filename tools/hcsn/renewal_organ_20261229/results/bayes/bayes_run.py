"""Native HIA v9 Bayes step, independent integer exhaustion, and exact H3 certification."""
from pathlib import Path
import base64,ctypes as ct,hashlib,itertools,json,sys,tempfile
from fractions import Fraction as F
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bayes_build import ELF
Q=1<<24
SOURCE='fa99812438a7e05a3f3a29f2bc17560dedb26e8c48389f8f09805f1474700e95'
def check(x):
    if not x:raise ValueError('invalid Bayes proof')
def sha(raw):return hashlib.sha256(raw).hexdigest()
def ceil(q):return -(-q.numerator//q.denominator)
def policy_cut(alpha,actions):
    # Upper envelope of all 128 exact lines including their endpoints.
    check(len(alpha)==256 and len(actions)==128 and set(actions)=={0,1})
    slopes={}
    for j,a in enumerate(actions):
        x,y=alpha[2*j:2*j+2]
        if y-x not in slopes or x>slopes[y-x][0]:slopes[y-x]=(x,j,a)
    hull=[]
    for m,(b,j,a) in sorted(slopes.items()):
        while hull:
            u,v,_,__,lo=hull[-1]
            t=(v-b)/(m-u)
            if lo is None or t>lo:break
            hull.pop()
        hull.append((m,b,j,a,t if hull else None))
    def policy(x):
        return actions[max(range(128),key=lambda j:(1-x)*alpha[2*j]+x*alpha[2*j+1])]
    switches=[]
    for p,q in zip(hull,hull[1:]):
        x=q[4]
        if not 0<=x<=1:continue
        if p[3]!=q[3]:
            check((p[3],q[3])==(0,1))
            switches.append(x)
        else:check(policy(x)==q[3])
    check(len(switches)==1 and policy(F(0))==0 and policy(F(1))==1)
    return switches[0],policy(switches[0]),sum(z[4] is not None and 0<z[4]<1 for z in hull)+1
def transfer(t,w):
    a,b,c,d=w
    return (b+(d-b)*t)/((1-t)*(a+b)+t*(c+d))
def inverse(t,w):
    a,b,c,d=w
    u=t*(a+b)-b
    v=d-t*(c+d)
    return u/(u+v)
def make_cut(t,w):
    a,b,c,d=w
    check(min(w)>0 and a*d>b*c)
    if transfer(F(0),w)>t:return 0
    if transfer(F(1),w)<t:return Q+1
    p=inverse(t,w)*Q
    check(p.denominator!=1)
    i=ceil(p)
    check(transfer(F(i-1,Q),w)<t<transfer(F(i,Q),w))
    return i
def logit_certificate(w):
    # Rational constants bound the input-to-log-odds contraction and all rounding errors.
    a,b,c,d=w
    tau=F(33,100)
    if a*d*(1-tau)**2>b*c*(1+tau)**2:tau=F(84,100)
    check(a*d>b*c and a*d*(1-tau)**2<=b*c*(1+tau)**2)
    E=F(1,2*Q)
    errors=[abs(u-F(round(u*Q),Q))for u in w]
    eps=[max(errors[i],errors[i+2])+E for i in (0,1)]
    low=[min(w[i],w[i+2])-eps[i] for i in (0,1)]
    check(min(low)>0)
    total=max(a+b,c+d)+sum(eps)
    out=[x/total-E for x in low]
    check(min(out)>0)
    local=sum(e/x for e,x in zip(eps,low))+sum(E/z for z in out)
    return tau,local,local/(1-tau)/4
class Native:
    def __init__(self,path):
        data=path.read_bytes()
        if path.suffix=='.b64':data=base64.b64decode(data,validate=True)
        check(sha(data)==ELF)
        with tempfile.TemporaryDirectory()as temp:
            so=Path(temp)/'bayes_gate.so'
            so.write_bytes(data)
            self.lib=ct.CDLL(str(so))
        self.fn=self.lib.bayes_gate
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*2
        self.fn.restype=ct.c_uint64
        self.calls=0
    def call(self,rows,extra=0):
        inp=np.ascontiguousarray(rows,dtype='<u8')
        out=np.zeros_like(inp)
        self.calls+=1
        status=self.fn(inp.ctypes.data,inp.nbytes,out.ctypes.data,out.nbytes-extra)
        return int(status),out
    def run(self,rows):
        code,out=self.call(rows)
        check(code==0)
        return out
def ref(q,k,wi):
    a,b,c,d=wi[k]
    f=((Q-q)*a+q*c+Q//2)//Q
    g=((Q-q)*b+q*d+Q//2)//Q
    return (g*Q+(g+f)//2)//(g+f)
def exhaust(op,wi,cuts,base):
    cases=[]
    for k,cut in enumerate(cuts):
        history=hashlib.sha256()
        differences=[]
        changes=0
        for a in range(0,Q+1,16384):
            prior=np.arange(a,min(Q+1,a+16384),dtype='<i8')
            rows=np.empty((len(prior),2),dtype='<u8')
            rows[:,0]=prior
            rows[:,1]=k
            got=op.run(rows)
            exact_q=ref(prior,k,wi)
            check(np.array_equal(got[:,0],exact_q))
            check(np.array_equal(got[:,1],prior>=cut))
            history.update(got.tobytes())
            pos=prior[(exact_q>=base)!=(prior>=cut)]
            differences.extend(pos.tolist())
            changes+=len(pos)
        cases.append(dict(event=k,cut=cut,checked=Q+1,old_disagreements=changes,priors=differences,stream=history.hexdigest()))
    return cases
def archives(op,doc,cut0,cuts):
    pairs=[[r,2*a+o]for r,a,o,y in doc['single']]
    res=op.run(pairs).tolist()
    check(all(row[0]==z[3] and row[1]==(x[0]>=cuts[x[1]])for row,z,x in zip(res,doc['single'],pairs)))
    total=0;closed=0;gap=Q
    for trace in doc['traces']:
        r=trace['init']
        prior_action=None
        for i,(k,y) in enumerate(trace['events']):
            if trace['type']=='H3_action_feedback':
                check((k//2)==(r>=cut0)and(prior_action is None or k//2==prior_action))
                closed+=1
            out=op.run([[r,k]])[0]
            total+=1
            check(int(out[0])==y and int(out[1])==(r>=cuts[k]))
            prior_action=int(out[1]);r=int(out[0])
            gap=min(gap,abs(r-cut0))
    return dict(single=len(res),events=total,feedback=closed,nearest_output_in_ticks=gap)
def counterexample(op,T,w,cuts):
    # Re-use the gate on a rounded input. The second result can be wrong.
    for i,j in itertools.product(range(4),repeat=2):
        if not 0<cuts[j]<=Q:continue
        y=inverse(T,w[j])
        if not transfer(F(0),w[i])<y<transfer(F(1),w[i]):continue
        center=ceil(inverse(y,w[i])*Q)
        for r in range(max(0,center-10),min(Q,center+10)+1):
            p=F(r,Q)
            if int(p>T)!=i//2:continue
            y1=transfer(p,w[i]);y2=transfer(y1,w[j])
            if int(y1>T)!=j//2:continue
            a,b=map(int,op.run([[r,i]])[0])
            check(b==j//2)
            c,d=map(int,op.run([[a,j]])[0])
            if d!=int(y2>T):
                return dict(initial=r,events=[i,j],native=[a,c],continuous=[float(y1),float(y2)],gates=[b,d],continuous_choice=int(y2>T))
    raise ValueError('missing witness')
def main(path):
    source=(HERE/'bayes_inputs.json').read_bytes()
    check(sha(source)==SOURCE)
    doc=json.loads(source)
    T,tie,segments=policy_cut(list(map(F,doc['alpha_3'])),doc['action_3'])
    check((T*Q).denominator!=1)
    old=ceil(T*Q)
    w=[list(map(F,doc['event_weights'][4*i:4*i+4]))for i in range(4)]
    wi=[[round(v*Q)for v in row]for row in w]
    cuts=[make_cut(T,row)for row in w]
    bounds=[logit_certificate(row)for row in w]
    check(cuts==[16608241,6711678,16777217,14458266])
    op=Native(path)
    invalid=[([],0),([0],0),([[0,0]],1),([[0,4]],0),([[Q+1,1]],0),([[0,0],[1,1],[2,7]],0),([[0,0]]*16385,0),([[(1<<64)-1,0]],0)]
    for v,extra in invalid:check(op.call(v,extra)[0]==1)
    observed=archives(op,doc,old,cuts)
    witness=counterexample(op,T,w,cuts)
    cases=exhaust(op,wi,cuts,old)
    check(sum(x["old_disagreements"]for x in cases)==6)
    result=dict(input_sha256=SOURCE,elf_sha256=ELF,program_sha256=sha((HERE/'bayes_gate.hepta').read_bytes()),
        root_cut=str(T),root_cut_decimal=float(T),root_q24=old,tie=tie,hull=segments,weights=wi,observed=observed,
        logit_bounds=[[float(x)for x in row]for row in bounds],same_events_uniform_error_ceiling_q48=ceil(max(row[2]for row in bounds)*2**48),
        cases=cases,checked=sum(x['checked']for x in cases),old_errors=sum(x['old_disagreements']for x in cases),new_errors=0,
        invalid=len(invalid),calls=op.calls,two_step=witness)
    print(json.dumps(result,indent=1,sort_keys=True))
if __name__=='__main__':main(Path(sys.argv[1])if len(sys.argv)>1 else HERE/'bayes_gate.b64')
