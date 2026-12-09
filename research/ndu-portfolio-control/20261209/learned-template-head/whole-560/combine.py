import csv,hashlib,json,sys,tarfile,time
from decimal import Decimal as D,localcontext
from fractions import Fraction as F
from pathlib import Path
def read(p):return json.loads(p.read_bytes())
def dec(x):
    x=F(x);return D(x.numerator)/D(x.denominator)
def clamp(x,l,h):return max(l,min(h,x))
def G(x,b):return x/(1+b*x)
def T(x,u,b):return G(u,b)+(x-u)/(1+b*u)**2
def bound(rows,k):
    direction=(-1,1,-1,1)[k]
    mx=max(x[0] for x in rows);mu=dec(sum(x[1] for x in rows));out=[]
    for s in ('.05','.1','.2','.4','.7'):
        lam=D(s)/dec(mx);v=D()
        for c,m,ss in rows:
            u=lam*dec(c);assert 0<u<1
            v+=(-(1-u).ln()-u)*dec(ss)
        rad=(D(400).ln()+v)/lam+D('1e-23')
        out.append({'fraction':s,'lambda':str(lam),'radius':str(rad)})
    return {'mean':str(mu),'endpoint':str(mu+direction*min(D(z['radius']) for z in out)),'wagers':out}
def blocks(row):
    depth,c=[(0,65),(3,140),(3,155)][row['option']//3];b=F(depth,16);fee=F(190-c,760)
    p=F(*map(int,row['mass']));n=len(row['data']);aa=p/n
    l,h=1/(2+fee),1/(1+fee);u=clamp(1/(F(row['old_encoder_scores']['U_RB_plugin'])-b),l,h)
    rg=(F('-0.5000000001'),F('2.0000000001'));bounds=[rg,rg,(G(l,b),G(h,b)),(T(l,u,b),T(h,u,b))]
    centers=[F(row['risk_center'])]*2+[G(u,b)]*2;means=[F()]*4;ss=[F()]*4
    for j,(jj,ri,z) in enumerate(row['data']):
        assert j==jj
        rr=tuple(map(F,ri));zz=[tuple(map(F,v)) for v in z]
        assert all(l<=a<=d<=h for a,d in zz)
        L=tuple(sum(G(v[k],b) for v in zz)/2 for k in (0,1));H=tuple(sum(T(v[k],u,b) for v in zz)/2 for k in (0,1))
        for k,(a,d) in enumerate([rr,rr,L,H]):
            lo,hi=bounds[k];m=clamp(centers[k],lo,hi);assert lo<=a<=d<=hi
            means[k]+=a if k in (0,2) else d
            ss[k]+=max((a-m)**2,(d-m)**2)/(hi-lo)**2
    return [(aa*(h-l),aa*means[k],ss[k]) for k,(l,h) in enumerate(bounds)],p,c,n
def main(study,droot):
    f=study/'strict410-plus-native150-v1';src=droot/'strict410-learned-codebook-evaluation-v1'
    assert hashlib.sha256((src/'RESULT.json').read_bytes()).hexdigest()=='ee9399852ea6718876ebc2a4654365671eb14c429b08bfc912851b63d2af37e1'
    with (src/'ALL_3280_SCORES.csv').open() as stream:table=list(csv.DictReader(stream))
    heads={};covered=set()
    for r in table:
        name=(r['codebook'],r['arm']);i=int(r['index']);p=F(r['prior']);covered.add(i)
        v=heads.setdefault(name,{});assert i not in v and int(r['credits'])==140
        v[i]=[p,*map(F,[r['R'],r['R_upper'],r['W'],r['W_upper']])]
    assert len(heads)==8 and all(set(v)==covered for v in heads.values()) and len(covered)==410
    for k in range(900):
        if all((f/f'RESULT-{i}.json').exists() for i in range(4)):break
        time.sleep(3)
    docs=[read(f/f'RESULT-{i}.json') for i in range(4)];fb=set();rows=[[],[],[],[]];mass=F();cost=F();N=0
    for doc in docs:
        for row in doc['records']:
            i=row['i'];assert i not in fb|covered;fb.add(i)
            v,p,c,n=blocks(row);mass+=p;cost+=p*c;N+=n
            for k in range(4):rows[k].append(v[k])
    assert fb|covered==set(range(560)) and mass==F(3383,6000) and len(fb)==150
    assert N==sum(f['clusters'] for f in docs) and 8*N==sum(f['decoded_media'] for f in docs)
    sums=[bound(rows[k],k) for k in range(4)];flo,fhi,wlo,whi=[D(s['endpoint']) for s in sums];g=D('1e-23')
    results={}
    for (book,arm),v in heads.items():
        r0,r1,w0,w1=[sum(q[0]*q[j] for q in v.values()) for j in (1,2,3,4)]
        assert sum(q[0] for q in v.values())+mass==1
        a,h=flo+dec(r0)-g,fhi+dec(r1)+g;l,u=wlo+dec(w0)-g,whi+dec(w1)+g;assert l>0
        results[book+'/'+arm]={'whole_R':[str(a),str(h)],'whole_W':[str(l),str(u)],'whole_U':[str(1/u-g),str(1/l+g)],'strict_R_contribution':[str(dec(r0)-g),str(dec(r1)+g)],'strict_W_contribution':[str(dec(w0)-g),str(dec(w1)+g)],'caps':{str(cap):'passes' if h<=cap else 'fails' if a>cap else 'unresolved' for cap in (D('.65'),D('.70'))}}
    obj={'all_conditions':560,'strict_conditions':410,'fallback_conditions':150,'fallback_clusters':N,'fallback_paths':2*N,'fallback_media':8*N,'covered_mass':str(1-mass),'fallback_mass':str(mass),'covered_cost':str(140*(1-mass)),'fallback_cost':str(cost),'whole_cost':str(cost+140*(1-mass)),'fallback_R_contribution':[str(flo),str(fhi)],'fallback_W_contribution':[str(wlo),str(whi)],'endpoints':sums,'policies':results,'scope':'Entire fixed finite population, exact 410 output laws; 150 native fallback groups provide the common uncertainty across all policy choices. Four directions and five fixed exponential prices per direction, family alpha .05.'}
    tmp=f/'HYBRID.partial';tmp.write_text(json.dumps(obj,indent=2)+'\n');tmp.replace(f/'HYBRID-RESULT.json')
    arc=f/'WHOLE-560-GATED-PORTFOLIO.tar.xz'
    with tarfile.open(arc,'w:xz') as tf:
        for p in [f/'PLAN.json',Path(__file__),f/'reader-0.py',f/'HYBRID-RESULT.json',*[f/f'RESULT-{i}.json' for i in range(4)]]:tf.add(p,p.name,recursive=False)
    raw=arc.read_bytes();meta=[len(raw),hashlib.sha256(raw).hexdigest(),hashlib.sha1(b'blob '+str(len(raw)).encode()+bytes(1)+raw).hexdigest()]
    (f/'ARCHIVE.json').write_text(json.dumps(meta)+'\n');print(json.dumps([obj['fallback_R_contribution'],obj['policies']['train/learned_distribution'],meta]),flush=True)
if __name__=='__main__':
    with localcontext() as ctx:
        ctx.prec=85;main(Path(sys.argv[1]),Path(sys.argv[2]))
