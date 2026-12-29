"""No source execution. Measure each expert over every byte, in original time order."""
import hashlib,json,math,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'causal_hialex_online_20261229'
sys.path.insert(0,str(SOURCE))
from corpus import streams
from local import EXPERTS,NAME_PRIOR,Local,need,model,FADING
from trial import check_ledger

H=384


def bounds(epsilon):
    def ppm(n):
        return (n/(2*H))**n/256
    g=.015*.001/256*math.exp(-2*epsilon)
    s=ppm(6)
    b=ppm(17)
    half=.5*(g+s)
    half16=.5*(g+b)
    name=min(half16,(.25*g+.50*b+.25*float(min(NAME_PRIOR)))/(1+H))
    return np.array([.60*g+.04*s,g,s,s,half,b,b,half16,name])


def one_file(blocks,weights):
    n=len(blocks)
    minima=np.ones((2,9))
    maxima=np.zeros_like(minima)
    error=maxima.copy()
    p=np.zeros((n,320,2,9))
    roles=np.zeros((n,320),np.uint8)
    for j,block in enumerate(blocks):
        state=Local(block[:64],weights)
        state.observe(block[64])
        for t in range(320):
            role,laws=state.experts()
            minima=np.minimum(minima,laws.min(2))
            maxima=np.maximum(maxima,laws.max(2))
            error=np.maximum(error,abs(laws.sum(2)-1))
            y=block[t+65]
            roles[j,t]=role
            p[j,t]=laws[:,:,y]
            state.observe(y)
    return roles,p,minima,maxima,error


def profile(dev,transfer):
    check_ledger(SOURCE,SOURCE/'SHA256SUMS')
    weights,receipt=model()
    need(receipt['max_logit_error']<1e-4,'static error')
    files=[]
    lo=np.ones((2,9))
    hi=np.zeros_like(lo)
    err=hi.copy()
    lt=lo.copy()
    ht=hi.copy()
    for i,(group,blob,blocks) in enumerate(streams(dev,transfer)):
        roles,p,l,u,e=one_file(blocks,weights)
        lo=np.minimum(lo,l)
        hi=np.maximum(hi,u)
        err=np.maximum(err,e)
        lt=np.minimum(lt,p.min((0,1)))
        ht=np.maximum(ht,p.max((0,1)))
        files.append(dict(index=i,group=group,blob=blob,windows=len(blocks),
              roles=hashlib.sha256(roles.tobytes()).hexdigest(),
              likelihood=hashlib.sha256(p.astype('<f8').tobytes()).hexdigest()))
        if (i+1)%10==0:print('observed',i+1,file=sys.stderr,flush=True)
    n=sum(f['windows'] for f in files)
    need(n==1413 and len(files)==51 and np.all(lo>=bounds(1e-4)) and
         np.all((lo<=lt)&(ht<=hi)&(hi<=1)) and np.all(err<1e-12),'file count and range')
    methods={}
    for i,name in enumerate(EXPERTS):
        lb=bounds(1e-4)[i]
        item=dict(exact_arithmetic_lower_bound=float(lb),negative_log_bound=-math.log(lb),
                  discounted_evidence_magnitude_bound=-math.log(lb)/(1-FADING))
        for j,branch in enumerate(('physical','authored')):
            item[branch]=dict(min_probability=lo[j,i],min_log_probability=math.log(lo[j,i]),
                   max_probability=hi[j,i],min_observed_target=lt[j,i],
                   min_observed_log_target=math.log(lt[j,i]),max_observed_target=ht[j,i],
                   max_mass_error=err[j,i])
        methods[name]=item
    return dict(samples=n*320,windows=n,files=files,output_bytes_each_step=256,
                previous_version=hashlib.sha256((SOURCE/'SHA256SUMS').read_bytes()).hexdigest(),
                applied_logit_error=1e-4,measured_logit_error=receipt['max_logit_error'],
                name_prior_minimum=float(NAME_PRIOR.min()),experts=methods,
                max_mass_error=float(err.max()),global_min=float(lo.min()),
                global_min_target=float(lt.min()),min_log_all=float(np.log(lo.min())),
                min_log_target=float(np.log(lt.min())))


if __name__=='__main__':
    dev,transfer=map(Path,sys.argv[1:])
    print(json.dumps(profile(dev,transfer),sort_keys=True,allow_nan=False,indent=2))
