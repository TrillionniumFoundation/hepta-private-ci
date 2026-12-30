"""A priori guard. No current labels, capture IDs, numeric audits or trained bank in this module."""
from fractions import Fraction as F
UNIT=10**10
RHO=F.from_float(.02)
LAM=F.from_float(.005)
LOW=1+RHO-LAM
HIGH=1+RHO+LAM
NDU='ndu'
BASE='known_image_copy_and_video'
ORIGINAL='original_full_parallel'
CATALOG=(NDU,'no_output_wait_to_deadline','image_only','video_only',ORIGINAL,BASE)
MAX_WORK=20_000_000


def ensure(ok,msg):
    if not ok:raise ValueError(msg)


def fees(image,k,decision=False,copy=False,work=0):
    """Ticks. Rebuilt from the quoted action resources and the fixed owner prices."""
    ensure(type(image) is bool and type(k) is int and 0<=k<=4,'prefix')
    ensure(not copy or image,'copy requires known image')
    ensure(type(work) is int and 0<=work<=MAX_WORK and (decision or work==0),'work')
    fixed=1_000_000
    owner=100_000
    quote=lambda macs,calls,events,output:10*macs+1_000_000*calls+10_000*events+10*output+owner
    image_init=quote(254464,1,28,0)
    image_out=quote(58368,1,0,3136)
    video_init=quote(729088,1,256,0)
    video_out=quote(229376,1,0,12288)
    video_advance=quote(182272,1,64,0)
    amounts=[fixed+owner+int(decision)*(2*owner+work)]+[owner]*8
    if copy:amounts[2]+=quote(0,0,0,3136)
    elif image:
        amounts[1]+=image_init
        amounts[2]+=image_out
    if k:
        amounts[1]+=video_init
        amounts[2]+=video_out
        for j in range(1,k):
            amounts[2*j+1]+=video_advance
            amounts[2*j+2]+=video_out
    amounts[-1]+=owner*(2+int(not image)+int(k<4)+int(decision))
    return tuple(amounts)


def tariff(candidate,base):
    """Global terminal-equivalent fee difference bounds, including positive intermediate values."""
    ensure(len(base)==len(candidate)==9,'horizon')
    lo=hi=F(0)
    for a,b in zip(candidate,base):
        diff=F(a-b,UNIT)
        lo=min(LOW*lo,HIGH*lo)+diff
        hi=max(LOW*hi,HIGH*hi)+diff
    return lo,hi


def decide(terminal_lower,terminal_upper,cost_min,cost_max,reference):
    """All arguments must be justified before incurring any non-common decision charges."""
    ensure(F(-1)<=terminal_lower<=terminal_upper<=F(1),'benefit interval')
    ensure(len(cost_min)==len(cost_max)==9 and all(0<=a<=b for a,b in zip(cost_min,cost_max)),'quotes')
    lower=tariff(cost_min,reference)[0]
    upper=tariff(cost_max,reference)[1]
    if terminal_lower>=upper:
        tag='strict_gain' if terminal_lower>upper else 'nonloss'
        return tag,(terminal_lower-upper)/HIGH**9
    if terminal_upper<=lower:return 'no_strict_gain',(lower-terminal_upper)/HIGH**9
    return 'unresolved',F(0)


def precheck(image,k,lower_image=F(0),upper_image=F(1),tail_min=F(0),tail_max=F(1),
             work_min=0,work_max=MAX_WORK):
    """Hypotheses bound SAME-VIDEO future losses almost surely, never observed holdout labels."""
    ensure(F(0)<=lower_image<=upper_image<=1 and F(0)<=tail_min<=tail_max<=1,'support bounds')
    if not image:lower_image=upper_image=F(1)
    terminal_hi=-F(lower_image)/2-(4-k)*(1-F(tail_max))/8
    terminal_lo=-F(upper_image)/2-(4-k)*(1-F(tail_min))/8
    return decide(terminal_lo,terminal_hi,fees(image,k,True,False,work_min),
               fees(image,k,True,False,work_max),fees(True,4,copy=True))


def before_payment():
    """Under no calibration, keep the verified legal reference. Its own fees remain counted."""
    return {f'image{int(i)}_video{k}':precheck(i,k) for i in (False,True) for k in range(5)}


def references():
    # Image losses are affine a+b*m in the shared true image error.
    return {CATALOG[1]:(1,0,0,fees(False,0)),CATALOG[2]:(0,1,0,fees(True,0)),
            CATALOG[3]:(1,0,4,fees(False,4)),ORIGINAL:(0,1,4,fees(True,4)),
            BASE:(0,0,4,fees(True,4,copy=True))}


def against_all(image,k,image_bound=(F(0),F(1)),video_bounds=None,work=(0,MAX_WORK)):
    """Certified ranges, not observed future outcomes. Decision relative to all five fixed actions."""
    if video_bounds is None:video_bounds=((F(0),F(1)),)*4
    ensure(len(video_bounds)==4 and all(F(0)<=u<=v<=1 for u,v in (image_bound,*video_bounds)),
           'intervals')
    ensure(0<=work[0]<=work[1]<=MAX_WORK,'work')
    out={}
    for name,(a,b,q,quote) in references().items():
        constant=F(a-int(not image),2)
        slopes=[F(b-int(image),2)]
        supports=[image_bound]
        for j in range(4):
            slopes.append(F(int(j<k)-int(j<q),8))
            supports.append((1-video_bounds[j][1],1-video_bounds[j][0]))
        lo=hi=constant
        for weight,(u,v) in zip(slopes,supports):
            lo+=min(weight*u,weight*v)
            hi+=max(weight*u,weight*v)
        out[name]=decide(lo,hi,fees(image,k,True,False,work[0]),
                        fees(image,k,True,False,work[1]),quote)
    if any(x[0]=='no_strict_gain' for x in out.values()):status='cannot_beat_all'
    elif all(x[0]=='strict_gain' for x in out.values()):status='certified'
    else:status='no_certificate'
    return status,out


def before_any_charge():
    return {f'image{int(i)}_video{k}':against_all(i,k)[0] for i in (False,True) for k in range(5)}


def moment_guard(delta_hat,e_image_coefficient,e_m,err_candidate,err_base,quote_min,quote_max,base):
    """Optional external calibration. Arguments are certified bounds on mean and raw second moment
    of Z=-sum(video losses)/8. No value is imputed for missing confidence controls.
    """
    if any(x is None for x in (delta_hat,e_m,err_candidate,err_base)):return 'no_certificate',F(0)
    ensure(type(delta_hat) is F and abs(delta_hat)<=1,'terminal contrast')
    ensure(e_image_coefficient in (-1,0,1),'shared image coefficient')
    ensure(all(type(x) is F and x>=0 for x in (e_m,*err_candidate,*err_base)),'external bounds')
    error=abs(e_image_coefficient)*e_m/2
    for first,second in (err_candidate,err_base):
        error+=first+F.from_float(.1)*second/2
    return decide(max(F(-1),delta_hat-error),min(F(1),delta_hat+error),quote_min,quote_max,base)
