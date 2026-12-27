"""Precision sensitivity, exact rational operation tests and interval overlap for every recorded metric."""
from pathlib import Path
import tempfile,sys,subprocess,shutil,json,lzma,random
from intervals import *
from rollout import ROOT,save
def arithmetic():
    rng=random.Random(20261210)
    cases=0
    def covered(x,v):
        nonlocal cases
        assert Q(x.lo,S)<=v<=Q(x.hi,S)
        assert Q(lower(x.lo))<=Q(x.lo,S)<=Q(x.hi,S)<=Q(upper(x.hi))
        cases+=1
    for _ in range(1000):
        a,b,c,d=[Q(rng.randint(-10**6,10**6),rng.randrange(1,10**5)) for i in range(4)]
        x=I(val(min(a,b)).lo,val(max(a,b)).hi)
        y=I(val(min(c,d)).lo,val(max(c,d)).hi)
        for m in (a,b):
            covered(abs(x),abs(m))
            for n in (c,d):
                covered(x+y,m+n);covered(x-y,m-n);covered(x*y,m*n)
                if y.lo*y.hi>0:covered(x/y,m/n)
    for p in (3,5,7,13):
        A=arr([[p,-1],[-1,p]])
        C=inverse(A)
        for i,j in np.ndindex((2,2)):covered(C[i,j],Q(p if i==j else 1,p*p-1))
    for t in (-.75,-.5,0,.5,.75):
        # N^3=0, hence exp(N)=I+N+N^2/2.
        B=np.array([[0.,t,0.],[0.,0.,t],[0.,0.,0.]])
        E=np.eye(3)+B+B@B/2
        for X in (expm_range(arr(B)),expm(B)):
            for v,w in zip(X.flat,E.flat,strict=True):covered(v,Q(w))
    return cases
def precision():
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else (ROOT.parent/'dyadic_kernel').resolve()
    with tempfile.TemporaryDirectory(prefix='hcsn-check-') as path:
        tmp=Path(path)
        for name in ['frontend.py','law.py','ridge.py','rollout.py','stress.py','uniform.py']:shutil.copyfile(ROOT/name,tmp/name)
        text=(ROOT/'intervals.py').read_text()
        for key,new in [('BITS=256','BITS=352'),('m=44','m=58'),('m=96','m=122')]:
            assert text.count(key)==(2 if key=="m=44" else 1)
            text=text.replace(key,new)
        (tmp/'intervals.py').write_text(text)
        for name in ('rollout.py','stress.py','uniform.py'):
            subprocess.run([sys.executable,'-B',str(tmp/name),str(root)],check=True)
        def read(p):
            data=p.read_bytes()
            if p.suffix=='.xz':data=lzma.decompress(data)
            return json.loads(data)
        counts=dict(overlap=0,same_endpoints=0,same_status=0)
        def compare(a,b,tag):
            if isinstance(a,dict):
                assert set(a)==set(b)
                for key in a:compare(a[key],b[key],key)
            elif isinstance(a,list):
                assert len(a)==len(b)
                if tag!="coeff_upper" and len(a)==2 and all(type(x)==float for x in a+b):
                    assert max(a[0],b[0])<=min(a[1],b[1]),(tag,a,b)
                    counts['overlap']+=1
                    counts['same_endpoints']+=int(a==b)
                else:
                    for x,y in zip(a,b,strict=True):compare(x,y,tag)
            elif tag=='bits':assert (a,b)==(256,352)
            elif tag in ('pass','fail','unresolved','pass_count','fail_count','projected_sufficient','propagated_sufficient',
                         'zero_pass','unit_pass','worst_field') or a in ('pass','fail','unresolved'):
                assert a==b
                counts['same_status']+=1
        for name in ('SUMMARY.json','DETAILS.json.xz','STRESS.json','STRESS_DETAILS.json.xz'):
            compare(read(ROOT/name),read(tmp/name),name)
        original=read(ROOT/'UNIFORM.json')
        revised=read(tmp/'UNIFORM.json')
        counts['same_uniform_scale']=0
        assert original['layouts_sufficient']==revised['layouts_sufficient']
        for method,group in original['groups'].items():
            for scope,old in group['heads'].items():
                new=revised['groups'][method]['heads'][scope]
                assert all(old[k]==new[k] for k in ('sufficient_at_unit','sufficient_scale','next_grid_scale'))
                counts['same_uniform_scale']+=1
        return counts
if __name__=='__main__':
    report=dict(exact_tests=arithmetic(),comparison=precision(),bits=[256,352],matrix_degrees=[44,58],scalar_degrees=[96,122])
    print(report)
    save('PRECISION.json',report)
