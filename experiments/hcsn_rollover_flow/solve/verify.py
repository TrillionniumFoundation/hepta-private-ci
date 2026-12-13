"""Small mathematical and table-consistency checks. No external data needed."""
from .route import Reduced, HERE, np, csv
from .feedback import compress, factors
from .cost import step, summarize, softmax
from .quant import check, encode, mul, Q, MAX, shifted
from .openloop import prove
from .certificate import Cell, column
from flow.kernel import terms
from fractions import Fraction
from pathlib import Path
import argparse


def math_checks():
    a,c,d=prove()
    rng=np.random.default_rng(4519)
    f=rng.normal(size=(21,4,8))
    f-=f.mean(0)
    y=rng.normal(size=(21,3))
    u=Reduced(f,y)
    lam=1.25
    z=np.array([.5,.3,.2,0.])
    phi,g,w=u.solution(z,lam)
    r=u.y-u.z@w
    h=sum(t*x@x.T for t,x in zip(z,f.transpose(1,0,2)))+lam*np.eye(u.n)
    np.testing.assert_allclose(r,lam*np.linalg.solve(h,u.y),atol=1.e-12)
    np.testing.assert_allclose(phi,np.sum(r*u.y)/u.n)
    for b in np.eye(len(z)):
        dx=b-z
        fd=(u.solution(z+1.e-8*dx,lam)[0]-phi)*1.e8
        np.testing.assert_allclose(fd,dx@g,atol=5.e-6,rtol=1.e-6)
    w1,v,e=compress(u,z,lam)
    x=u.z*np.repeat(np.sqrt(z),u.rank)
    np.testing.assert_allclose(x@w1,u.z@w,atol=1.e-12)
    for rank in (1,2,3):
        proj=w1@e[:,:rank]@e[:,:rank].T
        aa,bb,cc=factors(proj,rank)
        np.testing.assert_allclose(aa@bb@cc,proj,atol=1.e-12)
        obj=(np.sum((x@proj-u.y)**2)+lam*np.sum(proj**2))/u.n
        np.testing.assert_allclose(obj,phi+v[rank:].sum())
    _,_,mass,_,opt,gap=u.train(lam)
    assert opt<=phi and abs(mass.sum()-1)<1.e-12 and gap<1.e-5
    o=rng.normal(size=w.shape)
    l=rng.normal(size=len(z))
    grad_o,grad_l=step(f,l,u.y,o,lam/u.n)
    def loss(o,l):
        x=u.z*np.repeat(np.sqrt(softmax(l)),u.rank)
        return (np.sum((x@o-u.y)**2)+lam*np.sum(o**2))/(2*u.n)
    dr=rng.normal(size=o.shape)
    dl=rng.normal(size=l.shape)
    eps=1.e-5
    fd=(loss(o+eps*dr,l+eps*dl)-loss(o-eps*dr,l-eps*dl))/(2*eps)
    np.testing.assert_allclose(fd,np.sum(dr*grad_o)+grad_l@dl,atol=1.e-7)
    ints=rng.integers(-MAX,MAX,2000)
    other=rng.integers(-Q,Q,2000)
    other[:100]=Q//2
    ref=[round(Fraction(int(i)*int(j),Q)) for i,j in zip(ints,other)]
    np.testing.assert_array_equal(mul(ints,other),ref)
    np.testing.assert_array_equal(encode(np.array([-3,-1,1,3])/(2*Q)),[-2,0,0,2])
    for call in (lambda:encode(8.001),lambda:mul(encode(8.),encode(1.1)),lambda:check(-MAX-1)):
        try:
            call()
        except OverflowError:
            continue
        raise AssertionError('unreported overflow')
    L=8192
    z=np.linspace(-7,7,61)
    a,b,c,d,e,f,g=shifted(L)
    k,r,*_=terms(z/L,'hx',1.5)
    np.testing.assert_allclose(a+z*(b+z*(c+z*d)),k,atol=1.e-12,rtol=0)
    np.testing.assert_allclose(z*(e+z*(f+z*g)),L*(r-terms(0.,'hx',1.5)[1]),atol=1.e-10,rtol=0)
    from .quant import fixed_cell
    amps=rng.uniform(-.125,.125,size=(3,10,4))
    diag=np.array([.015,.33,.95,1.])
    for L in (8192,65536,524288):
        cell=Cell(L)
        first,_=fixed_cell(encode(amps),L)
        second,_=fixed_cell(mul(first,encode(diag)),L)
        result=mul(second[:,-1],encode(diag))
        for i,row in enumerate(amps):
            for j,weight in enumerate(diag):
                amp=list(map(Fraction,row[:,j]))
                real=amp[-1]*Fraction(weight)**2
                diff=abs(Fraction(int(result[i,j]),Q)-real)
                assert diff<=column(cell,amp,Fraction(weight),True)
                assert diff<=column(cell,[Fraction(1,8)]*len(amp),Fraction(weight))


def tables(folder):
    def read(name):
        with (folder/(name+'.csv')).open() as f:
            return list(csv.DictReader(f))
    for a,b in zip(summarize(read('cost')),read('cost_summary'),strict=True):
        for key,val in a.items():
            if isinstance(val,str):
                assert b[key]==val
            else:
                np.testing.assert_allclose(float(b[key]),val)
    feedback=[];stats={}
    for task in ['av','har','digits']:
        grid,lock,test,total,rep,prec,stream=[read(task+'_'+name) for name in
                      ('grid','lock','test','summary','feedback','precision','stream')]
        assert (len(grid),len(lock),len(test),len(total))==(280,70,70,14)
        for row in lock:
            group=[a for a in grid if all(a[b]==row[b] for b in ('mode','method','seed'))]
            assert len(group)==4 and float(row['val_mse'])==min(float(a['val_mse']) for a in group)
        for row in total:
            rows=[r for r in test if (r['mode'],r['method'])==(row['mode'],row['method'])]
            assert len(rows)==5
            np.testing.assert_allclose(np.mean([float(r['accuracy']) for r in rows]),float(row['accuracy']))
        for r in stream:
            if r['upper']:
                assert float(r['max_l2'])<float(r['upper'])+1.e-8
        cert=read(task+'_certificate')
        assert {int(row['L']) for row in cert}=={2**k for k in range(13,20)}
        for row in cert:
            q=next(r for r in prec if r['L']==row['L'] and r['mode']=='q24')
            assert int(row['uniform'])<=int(row['certified'])==int(q['n'])==int(row['n'])
            assert not int(q['changed'])
        feedback.extend(rep)
        for r in prec:
            key=(r['mode'],int(r['L']))
            data=stats.setdefault(key,[0,0.,0.,0])
            data[0]+=int(r['changed'])
            data[1]=max(data[1],float(r['max_l2']))
            data[2]=max(data[2],float(r['peak']))
            data[3]+=int(r['n'])
    ranks={'av':3,'har':5,'digits':9}
    assert len(feedback)==sum(ranks.values())*5
    print('rank identity error',max(float(r['conditional_cost_error']) for r in feedback))
    print('feedback max error',max(float(r['feedback_max']) for r in feedback))
    print('full-width max gap',max(float(r['upper_gap']) for r in feedback if int(r['rank'])==ranks[r['task']]))
    for mode in ('wire','scaled','f32','center','q24'):
        v={L:s for (m,L),s in stats.items() if m==mode}
        assert all(s[3]==3847 for s in v.values())
        best=min(v,key=lambda L:v[L][1])
        print(mode,'zero changes',[k for k,s in v.items() if not s[0]],'best',best,v[best],'last',v[max(v)])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE)
    math_checks()
    tables(p.parse_args().out)
