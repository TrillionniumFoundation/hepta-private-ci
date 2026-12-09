"""Reprice fixed actual trajectories for four step preferences; finite-sample, two endpoints per profile."""
from decimal import Decimal as D,localcontext
from fractions import Fraction as F
from pathlib import Path
import sys,json,hashlib
def read(p):return json.loads(p.read_bytes())
def dec(f):
    f=F(f);return D(f.numerator)/D(f.denominator)
def G(x,b):return x/(1+b*x)
def T(x,u,b):return G(u,b)+(x-u)/(1+b*u)**2
def clip(x,l,h):return max(l,min(h,x))
def arm(opt,a,z,b):
    depth,cost=[(0,65),(3,140),(3,155)][opt//3];B=b*depth
    fee=F(190-cost,760);l=1/(2+fee);h=1/(1+fee)
    lo=sum(G(v,B) for v in z)/2;up=sum(T(v,a,B) for v in z)/2
    return lo,up,(G(l,B),G(h,B)),(T(l,a,B),T(h,a,B)),G(a,B)
def main(p,out):
    errors={}
    proof=p/'independent-interval-native-v1'
    for i in range(4):
        files=[f for f in proof.glob('*.json') if f.name.endswith(str(i)+'.json')]
        assert len(files)==1,(i,files,list(proof.glob('*.json')))
        q=read(files[0]);assert q['shard']==i
        for ix,n,v in q['groupwise_errors']:errors[ix]=(n,F(v[3]))
    ids=sorted(errors);assert len(ids)==243
    records={i:read(p/f'shard-{i%4}/group-{i:03d}.json') for i in ids};res={}
    for b in map(F,('0','1/32','25/760','1/16')):
        rows=[[],[]];n_total=0
        for i in ids:
            q=records[i];n,e=errors[i];assert n==q['allocation']==len(q['clusters'])
            w=F(*map(int,q['weight']))/n;u0,u1=map(F,q['anchors']);b0,b1=q['options'];values=[[],[]]
            for j,item in enumerate(q['clusters']):
                assert item['r']==j
                z0,z1=[[F(v) for v in z] for z in item['z']]
                l0,h0,rl0,rh0,g0=arm(b0,u0,z0,b);l1,h1,rl1,rh1,g1=arm(b1,u1,z1,b)
                ranges=((rl1[0]-rh0[1],rl1[1]-rh0[0]),(rh1[0]-rl0[1],rh1[1]-rl0[0]))
                for k,x in enumerate((l1-h0,h1-l0)):values[k].append(clip(x,*ranges[k]))
            for k,(low,high) in enumerate(ranges):
                width=high-low;center=clip(g1-g0,low,high);err=2*e
                assert width>0 and err<width
                ss=sum(((v-center)/width)**2 for v in values[k])
                # True physical scores and their clamped approximations lie in the same known range.
                # The squared normalized residual is 2-Lipschitz there.
                ss+=2*n*err/width
                rows[k].append((w*width,w*sum(values[k]),w*n*err,ss))
            n_total+=n
        assert n_total==3186
        endpoints=[]
        for k,blocks in enumerate(rows):
            mean=dec(sum(z[1] for z in blocks));error=dec(sum(z[2] for z in blocks));cmax=dec(max(z[0] for z in blocks));wagers=[]
            for f in ('.05','.1','.2','.4','.7'):
                lam=D(f)/cmax;var=D(0)
                for c,_,__,ss in blocks:
                    a=lam*dec(c);assert 0<a<1;var+=(-(1-a).ln()-a)*dec(ss)
                rad=(D(800).ln()+var)/lam+error+D('1e-22')
                wagers.append({'fraction':f,'lambda':str(lam),'radius':str(rad)})
            r=min(D(z['radius']) for z in wagers);v=mean+(-1 if k==0 else 1)*r
            endpoints.append({'score_mean':str(mean),'physical_mean_error':str(error),'endpoint':str(v),'wagers':wagers})
        low,high=[D(q['endpoint']) for q in endpoints];wmin=dec(1/(2+F(125,760)+3*b))
        corners=[-z/h for z in (low,high) for h in (wmin*wmin,D(1))]
        res[str(b)]={'delta_W':[str(low),str(high)],'delta_U_conservative':[str(min(corners)-D('1e-22')),str(max(corners)+D('1e-22'))],
                     'endpoints':endpoints,'idle_step_own_revealed_output':'cannot improve' if b<=F(25,760) else 'improves at any target mixture'}
    report={'groups':560,'identical':317,'nonidentical':len(ids),'fresh_clusters_reused':3186,'held_cost_difference':'-3407/400',
        'family':'40 fixed exponential bounds, total error .05; secondary preference sensitivity on already collected trajectories','profiles':res}
    out.write_text(json.dumps(report,indent=2)+'\n');print(out.stat().st_size,hashlib.sha256(out.read_bytes()).hexdigest(),flush=True)
    print({b:v['delta_W'] for b,v in res.items()},flush=True)
if __name__=='__main__':
    with localcontext() as c:
        c.prec=85;main(Path(sys.argv[1]),Path(sys.argv[2]))
