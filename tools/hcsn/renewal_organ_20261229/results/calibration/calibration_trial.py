"""Independent boundary checks for the pinned V2 module, no model or media."""
from pathlib import Path
from fractions import Fraction as F
from itertools import product
from hashlib import sha256
from decimal import Decimal,localcontext
from dataclasses import asdict
import importlib.util,sys,json
def require(v,m):
    if not v:raise ValueError(m)
def source(p):
    raw=p.read_bytes()
    require(len(raw)==5513 and sha256(raw).hexdigest()=='b9c4dfa0b68c606dfc096eb0f77801e7d30aeb0f84c964956f5d5b2faec505f3','identity')
    spec=importlib.util.spec_from_file_location('candidate_rational',p)
    require(spec is not None,'input')
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
    exec(compile(raw,str(p),'exec'),module.__dict__)
    return module
HALF=F(1,2)
RMAX=(1<<31)-1
NMAX=(1<<63)-1
BASE=(2,1,1,HALF)
EMPTY=((0,0),0,(HALF,HALF),F(0))
FMAX=(1<<128)-1
def trials(m):
    visited=0
    seal=sha256()
    def feed(x):seal.update(json.dumps(x,default=str,sort_keys=True,separators=(',',':')).encode()+b'\n')
    upper=sum(F(2,2*i+1)*F(1,3)**(2*i+1)for i in range(8))+F(2,17)*F(1,3)**17/(1-F(1,9))
    scale=1<<32
    with localcontext()as ctx:
        ctx.prec=100
        require(Decimal(upper.numerator)/upper.denominator>Decimal(2).ln(),'ln2')
        for k,r,n,d in product((1,2,3,16),(1,37,RMAX),(0,1,2,7,17,64,1000,23385,1<<40,NMAX),
                (HALF,F(1,20),F(1,FMAX),F(FMAX-1,FMAX))):
            a=m.confidence_radius(k,r,n,d);feed(asdict(a));visited+=1
            require(not a.statistical_premises_verified and (a.outcomes,a.declared_rows,a.confirmed_n,a.delta)==(k,r,n,d),'metadata')
            if not n:
                require(a.radius==1 and a.binary_log_ceiling is a.log_upper_bound is None,'empty')
                continue
            v=F((1<<k)*r*n*(n+1),1)/d
            b=a.binary_log_ceiling
            require(2**(b-1)<v<=2**b and a.log_upper_bound==b*upper,'log')
            exact=(Decimal(v.numerator).ln()-Decimal(v.denominator).ln())/(2*n)
            t=min(F(1),b*upper/(2*n))
            x=a.radius
            require((x*scale).denominator==1 and 0<x<=1 and (x-F(1,scale))**2<t<=x*x,'sqrt')
            require(Decimal(x.numerator)/x.denominator>=min(Decimal(1),exact.sqrt()),'real')
    cases=[
       (((2,3,1),10,(F(1,10),F(3,5),F(3,10)),F(1,10)),(F(2,5),F(1,10),F(3,5),F(3,5))),
       (((1,3),4,(F(1,4),F(3,4)),F(1,8)),(0,0,F(1,8),F(1,4))),
       (((1,3),4,(F(3,4),F(1,4)),F(1,8)),(0,HALF,F(5,8),None)),
       (((0,0),7,(HALF,HALF),F(1,5)),(1,0,1,1)),
       (EMPTY,(1,0,1,1)),
       (((0,),0,(F(1),),F(1)),(1,0,1,1))]
    for args,expect in cases:
        a=m.completion_law_bound(*args);feed(asdict(a))
        require((a.missing_mass,a.distance_to_completions,a.law_error_upper,a.membership_only_upper)==expect,'geometry')
        require(not a.true_law_coverage_verified and a.prediction_in_neighborhood==(expect[-1]is not None),'flags')
    q=F(1,1<<128)
    invalid=[(m.confidence_radius,BASE,[(0,0),(0,17),(0,True),(1,0),(1,RMAX+1),(2,-1),(2,NMAX+1),(2,1.0),
              (3,F(0)),(3,F(1)),(3,q),(3,.25),(3,F(-1,2))]),
        (m.completion_law_bound,EMPTY,[(0,[]),(0,()),(0,(0,)*17),(0,(0,True)),(0,(-1,0)),
              (0,(1,0)),(1,-1),(1,NMAX+1),(2,[HALF,HALF]),(2,(HALF,)),(2,(F(0),F(0))),
              (2,(q,1-q)),(2,(.5,.5)),(3,F(2)),(3,q),(3,False)])]
    rejects=[]
    for f,base,changes in invalid:
        for j,x in changes:
            args=list(base);args[j]=x
            try:f(*args)
            except m.CalibrationContractError as err:rejects.append(str(err))
            else:raise ValueError('illegal input accepted')
    feed(rejects)
    return dict(radii=visited,geometry=len(cases),rejects=rejects,upper=str(upper),digest=seal.hexdigest(),
        verified_sampling=False,verified_origins=False,production=False)
if __name__=='__main__':print(json.dumps(trials(source(Path(sys.argv[1]))),indent=1,sort_keys=True))
