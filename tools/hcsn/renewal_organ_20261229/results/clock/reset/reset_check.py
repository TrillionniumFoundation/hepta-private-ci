"""Independent high-precision formula checks and a one-step renewal quadrature."""
from reset_edit import NAMES,SLOTS,active,Counters,frac,SOURCE,eval64,edit,require,mp,np
from scipy.integrate import quad
from scipy.special import ndtr
from pathlib import Path
import hashlib,json,math
from fractions import Fraction as F

# Finite values and only 24 possible terms under this declared domain.
POINTS=[
 ('.75','1.25','-.6','1','.125','3'),
 ('1.25','.75','.6','.6','.125','3'),
 ('1','1','0','1','.5','0'),
 ('1','.875','-.2','.9','.375','.375'),
 ('.875','1.125','.25','.7','.375','.7500001'),
 ('1.115','.962','.42','.91','.25','.7499999'),
 ('1.18','.81','-.42','.61','.5','2.75'),
 ('.845','1.19','0','.94','.875','1.125'),
 ('.90625','.9375','.0625','.96875','.25','2'),
]
REQUESTS=[
 ('.832','1.165','-.4','.9','.25','.25','1.750'),
 ('1.101','.825','.26','.94','.50','.36','2.5'),
 ('1.19','1.09','0','.91','.75','.5','2.9'),
 ('.761','.778','-.59','.64','.125','.125','2'),
 ('1.01','.987','-.1','.72','.5','.3','2.35'),
 ('1.213','.913','.42','.71','.25','.23','2.75'),
]
def ref(q,which):
    x,r,u,s,d,t=q
    val=mp.mpf(0)
    for k in range(24):
        b=t-d*k
        if b<=0:break
        a=x+k*r
        scale=s*mp.sqrt(2*b)
        if which:
            z=a*mp.exp(-((a+u*b)/scale)**2)/(s*b*mp.sqrt(2*mp.pi*b))
        else:
            z=(mp.erfc((a+u*b)/scale)+mp.exp(-2*u*a/(s*s))*mp.erfc((a-u*b)/scale))/2
        val+=z
    return val

def derivative(q):
    values=[ref(q,j)for j in range(2)]
    if q[-1]==0:return [mp.mpf(0)]*14
    for j in range(2):
        for i in range(6):
            values.append(mp.diff(lambda w:ref(q[:i]+[w]+q[i+1:],j),q[i]))
    return values

def conv(q):
    x,r,u,s,d,t=map(float,q)
    def one(a,t,flux):
        if t<=0:return 0.
        z=s*math.sqrt(t)
        if flux:return a*math.exp(-.5*((a+u*t)/z)**2)/(z*t*math.sqrt(2*math.pi))
        return ndtr(-(a+u*t)/z)+math.exp(-2*a*u/(s*s))*ndtr(-(a-u*t)/z)
    def f(y,flux):
        return one(x,y,True)*sum(one(k*r,t-y-k*d,flux)for k in range(1,24))
    values=[]
    for flux in (False,True):
        value=one(x,t,flux)
        if t>d:
            value+=quad(f,0,t-d,args=(flux,),epsabs=1e-13,epsrel=1e-13,limit=250)[0]
        values.append(value)
    return values

def forward(b):
    rows=[]
    for tup in POINTS:
        v,e=eval64(tup,b)
        x=list(map(mp.mpf,tup))
        high=derivative(x)
        delta={k:float(abs(mp.mpf(v[k])-val))for k,val in zip(NAMES,high)}
        # The comparison uses a high-precision reference, not an enclosure of that reference.
        worst=max(delta[k]-e[k] for k in NAMES)
        require(worst<=1.e-55,'reference mismatch')
        error=max(abs(a-v[k])for k,a in zip(('m','j'),conv(tup)))
        require(error<2.e-11,'renewal identity')
        flat=max(abs(sum(float(x[i])*v[output+'_'+name]for i,name in enumerate(SLOTS[:4])))for output in ('m','j'))
        require(flat<1e-13,'scale null')
        rows.append(dict(point=tup,values=v,errors=e,absolute_deltas=delta,quadrature_error=error,
                         terms=len(list(active(tup))),scale_residual=flat))
    return rows

def inverse(b,d):
    targets=[]
    for params in REQUESTS:
        x,r,u,s,tau,ta,tb=map(mp.mpf,params)
        ya,yb=[float(ref([x,r,u,s,tau,t],False)/t)for t in (ta,tb)]
        targets.append([*params[2:],ya,yb])
    path=d/'rate_requests.json'
    raw=(json.dumps(targets,separators=(',',':'))+'\n').encode()
    path.open('xb').write(raw)
    print(path.name,hashlib.sha256(raw).hexdigest(),flush=True)
    output=[edit(*request,b)for request in json.loads(path.read_bytes())]
    # Compare the sealed proposals with the generating coordinates only after all proposals.
    old=np.ones((len(REQUESTS),2),'<f4')
    buf=old.copy()
    for i,(expected,ans)in enumerate(zip(REQUESTS,output)):
        require(ans['status']=='accepted','inverse status '+str(i)+' '+ans['status'])
        buf[i]=np.frombuffer(bytes.fromhex(ans['hex']),'<f4')
        ans['generator_error']=[abs(float(z)-float(y))for z,y in zip(expected[:2],buf[i])]
        require(max(ans['generator_error'])<3.e-7,'generator')
    h=hashlib.sha256(buf.tobytes()).hexdigest()
    patch=buf.view('<u4')^old.view('<u4')
    copy=(old.view('<u4')^patch).view('<f4')
    require(copy.tobytes()==buf.tobytes(),'patch')
    copy.view('<u4')[:]^=patch
    require(copy.tobytes()==old.tobytes(),'restore')
    bad=[]
    for a,c in ((100.,.01),(targets[0][-2],100.),(targets[0][-2],1.e-8)):
        bad.append(edit(*targets[0][:5],a,c,b)['status'])
    require(bad==['first_excluded','second_excluded','second_excluded'],'impossible')
    refused=0
    for k in (0.,1.e-12,1.1,False,'NaN'):
        try:edit('0','.8',k,'.125','2','.5','.8',b)
        except ValueError:refused+=1
    require(refused==5,'input')
    return dict(results=output,patch_hex=patch.tobytes().hex(),field=h,restored=True,
        negative=bad,invalid_refused=refused,requests=hashlib.sha256(raw).hexdigest())
def run(d):
    mp.mp.dps=80
    cnt=Counters()
    data=dict(source=SOURCE,forward=forward(cnt))
    data.update(inverse=inverse(cnt,d),terms=cnt.terms,counts=cnt.operations)
    raw=(json.dumps(data,sort_keys=True,allow_nan=False,indent=1)+'\n').encode()
    (d/'reset_check.json').open('xb').write(raw)
    print('reset_check.json',hashlib.sha256(raw).hexdigest())
if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]))
