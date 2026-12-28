"""Independent integer verification; no original constraint or rounding implementation."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,io,json,math,os,resource,struct,sys,time
def sha(x):return hashlib.sha256(x).hexdigest()
def fr(x):return F(*(int(v,16) for v in x['exact']))
def need(x,msg):
    if not x:raise ValueError(msg)
def rn32(x):
    if not x:return 0
    s=int(x<0);n=abs(x.numerator);d=x.denominator;e=n.bit_length()-d.bit_length()
    if (n<d<<e if e>=0 else n<<(-e)<d):e-=1
    u=max(e-23,-149);a,b=(n,d<<u) if u>=0 else (n<<(-u),d);m,r=divmod(a,b)
    m+=int(2*r>b or (2*r==b and m&1))
    if not m:return s<<31
    if m>=1<<24:
        need(m==1<<24,'one carry');m>>=1;u+=1
    e=m.bit_length()-1+u
    if e>127:return (s<<31)|0x7f800000
    if e>=-126:
        need(m.bit_length()==24,'normal significand')
        return (s<<31)|((e+127)<<23)|(m-(1<<23))
    need(u==-149 and m<1<<23,'subnormal');return (s<<31)|m
def main(path,digest):
    t=time.monotonic();raw=Path(path).read_bytes();need(sha(raw)==digest,'protocol');p=json.loads(raw);root=Path(p['execution_root'])
    need(sha(Path(__file__).read_bytes())==p['worker_sha256'],'worker')
    src={}
    for name,pin in p['input_pins'].items():
        b=(root/name).read_bytes();need(len(b)==pin['bytes'] and sha(b)==pin['sha256'],'input '+name);src[name]=b
    import numpy as np
    with np.load(io.BytesIO(src['inputs/PROTECTED_INPUTS.private.npz']),allow_pickle=False) as z:
        H=z['hidden49'].copy();B=z['reference_head'].copy();qo=z['BP4_q'].copy();cmp=z['comparison_rows'].copy();masks=z['masks'].copy();labels=z['desired_actions'].copy()
    need(H.shape==(1387,49) and B.shape==(4,49) and cmp.shape==(3423,5),'shapes')
    c=json.loads(gzip.decompress(src['inputs/COMPILED_INNER.json.gz']));proof=json.loads(src['inputs/EXACT_SOLUTION.private.json']);prior=json.loads(src['inputs/ORIGINAL_KKT_RESULT.json'])
    need(c['closure_arrays_sha256']==sha(src['inputs/PROTECTED_INPUTS.private.npz']),'closure')
    Q=list(map(fr,proof['Q147']));base=[F.from_float(float(x)) for x in B[:3].ravel()];delta=[x-b for x,b in zip(Q,base)]
    D=math.lcm(*(x.denominator for x in delta));N=[x.numerator*(D//x.denominator) for x in delta]
    hs=[[float(v).as_integer_ratio() for v in row] for row in H];E=max(d.bit_length()-1 for row in hs for _,d in row)
    need(all(d==1<<(d.bit_length()-1) for row in hs for _,d in row),'dyadic H')
    hi=[[n<<(E-d.bit_length()+1) for n,d in row] for row in hs];T=D<<E
    scores=[[sum(row[j]*N[k*49+j] for j in range(49)) for k in range(3)] for row in hi]
    rhs=list(map(fr,c['delta_rhs']));res=[];bad=[]
    for k,row in enumerate(cmp):
        pos,w,u,target,strict=map(int,row);v=c['reserves'][k]
        need(masks[pos,w] and masks[pos,u] and int(labels[pos])==w,'legal winner')
        need((v['row'],v['position'],v['winner'],v['loser'],int(v['target']),int(v['strict']))==(k,pos,w,u,target,strict),'row identity')
        n=(scores[pos][w-1] if 1<=w<=3 else 0)-(scores[pos][u-1] if 1<=u<=3 else 0)
        value=n*rhs[k].denominator-rhs[k].numerator*T;res.append(value)
        if value<0:bad.append(k)
    boxes=all(F.from_float(float(lo))<=x<=F.from_float(float(up)) for x,lo,up in zip(Q,c['inward_F32_lower'],c['inward_F32_upper']))
    fixed=True
    for pos,w,u,g,strict in c['fixed_comparisons']:
        a=F.from_float(float(qo[pos,w]))-F.from_float(float(qo[pos,u]));fixed=fixed and a==fr(g) and (a>0 if strict else a>=0)
    active=proof['active_rows'];lam=list(map(fr,proof['lambda']));need(active==[966,1732,1909,2658] and len(lam)==4,'support')
    station=[F(0)]*147;rows=[]
    for k,l in zip(active,lam):
        pos,w,u,_,_=map(int,cmp[k]);a=[F(0)]*147
        for act,sign in ((w,1),(u,-1)):
            if 1<=act<=3:
                for j,(num,den) in enumerate(hs[pos]):
                    value=sign*F(num,den);a[(act-1)*49+j]+=value;station[(act-1)*49+j]+=l*value
        rows.append(a)
    gram=[[sum((x*y for x,y in zip(a,b)),F(0)) for b in rows] for a in rows]
    obj=sum((x*x for x in delta),F(0))/2;dual=sum((l*rhs[k] for k,l in zip(active,lam)),F(0))-sum((x*x for x in station),F(0))/2
    need(obj==fr(prior['primal']['objective']) and dual==fr(prior['dual']),'recorded objective')
    raw=src['inputs/CANDIDATE_FROZEN.safetensors'];hn=struct.unpack('<Q',raw[:8])[0];header=json.loads(raw[8:8+hn]);buf=bytearray(raw)
    wo=8+hn+header['network.w2']['data_offsets'][0];bo=8+hn+header['network.b2']['data_offsets'][0];old=[]
    for k in range(3):old.extend(struct.unpack_from('<48I',raw,wo+192*k));old.append(struct.unpack_from('<I',raw,bo+4*k)[0])
    new=list(map(rn32,Q))
    for k in range(3):
        struct.pack_into('<48I',buf,wo+192*k,*new[k*49:k*49+48]);struct.pack_into('<I',buf,bo+4*k,new[k*49+48])
    checks={'inequalities3423':not bad,'boxes294':boxes,'fixed1138':fixed,'stationarity147':station==delta,'lambda_nonnegative':all(l>=0 for l in lam),'active_exact_tight':all(res[k]==0 for k in active),'primal_equals_dual':obj==dual,'independent_Gram_matches':gram==[[fr(x) for x in row] for row in proof['Gram']],'integer_RN32_all147_equal':old==new,'whole_safetensors_same':sha(buf)==sha(raw)==p['expected_candidate_sha256']}
    result={'schema':'hepta.Q147-independent-integer-verifier.v1','status':'COMPLETE_INDEPENDENT_INTEGER_VERIFICATION' if all(checks.values()) else 'REJECTED','protocol_sha256':digest,'checks':checks,'violated_rows':bad,'H_scale_exponent':E,'delta_denominator_bits':D.bit_length(),'full_model_sha256':sha(buf),'wall_seconds':time.monotonic()-t,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'counts':{'inequality_checks':3423,'box_checks':294,'fixed_comparison_checks':1138,'integer_RN32_checks':147,'new_exact_solves':0,'new_SLSQP':0,'new_Actor':0,'new_backward':0,'new_DP':0,'new_worlds':0},'independence':'No FrozenInner, solver, codec or nearest_f32_exact import; common-denominator integer inequalities and pure-integer RN32.'}
    with (root/'output/RESULT.json').open('xb') as f:f.write((json.dumps(result,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
    print(json.dumps(result),flush=True);return 0 if all(checks.values()) else 2
if __name__=='__main__':sys.exit(main(sys.argv[1],sys.argv[2]))
