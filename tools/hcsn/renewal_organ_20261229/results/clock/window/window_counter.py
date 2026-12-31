"""Separate erfc check and untouched contexts. No requests generated from evaluation labels."""
import mpmath as mp,numpy as np,json
from clock_draw import save,sha
from window_open import mount
def need(a,s):
    if not a:raise ValueError(s)
def value(par):
    x,a,mu,s,h,T=map(lambda z:mp.mpf(float(z)),par)
    total=mp.mpf('0');flow=total
    for i in range(int(mp.ceil(T/h))):
        t=T-i*h
        if t<=0:break
        r=x+i*a
        p=mp.exp(-2*mu*r/(s*s))
        z=s*mp.sqrt(2*t)
        total+=(mp.erfc((r+mu*t)/z)+p*mp.erfc((r-mu*t)/z))/2
        flow+=r*mp.exp(-((r+mu*t)/z)**2)/(s*t*mp.sqrt(2*mp.pi*t))
    life=mp.exp(-2*mu*x/(s*s))/(1-mp.exp(-2*mu*a/(s*s)))
    return total,flow,life
def checked(context):
    ans=value(context['parameters'])
    obs=context['renewal']
    for j,key in enumerate(('m','j')):
        v=mp.mpf(obs['outputs'][key]);err=mp.mpf(obs['absolute_error_upper'][key])
        need(abs(v-ans[j])<=err+mp.mpf('1e-68'),'enclosure')
    return ans
def apply(M,rec):
    A=M.baseline()
    need(sha(A.tobytes())==rec['parent'],'base')
    A[1,[7,9]]=np.array(rec['words'],dtype='<u4').view('<f4')
    need(sha(A.tobytes())==rec['child'],'child')
    return A
def check(d,record):
    M=mount(d,d/'counter')
    mp.mp.dps=94
    net=M.WindowNetwork()
    rows=json.loads(record.read_bytes())['rows']
    accepted=[q for q in rows if q['status']=='accepted']
    diff=[]
    for rec in accepted:
        new=net.forward(apply(M,rec),rec['input'])
        a,b,c=checked(new['contexts'][1])
        before=value(rec['context'])
        err=abs(c/before[2]-mp.mpf(rec['ratio'])/100)
        need(err<=rec['lifetime_ratio_error_upper']and abs(a-before[0])<=rec['finite_error_upper'],'bound')
        diff.append([float(err),float(abs(a-before[0])),float(abs(b-before[1]))])
    xfer=[]
    for u in (-.8,-.6,-.1,.2,.35,.8):
        for T in (.5,1.2,2.25):
            base=net.forward(M.baseline(),u,T)
            bm,bj,bl=checked(base['contexts'][1])
            for r in (95,102,110):
                rec=next(x for x in accepted if x['input']==.2 and x['ratio']==r)
                c=net.forward(apply(M,rec),u,T)
                need(np.array_equal(base['outputs'][0],c['outputs'][0]),'lower')
                cm,cj,cl=checked(c['contexts'][1])
                xfer.append(dict(u=u,T=T,ratio=r,current_change=float(cj-bj),
                  count_change=float(cm-bm),lifetime_ratio_residual=float(cl/bl-mp.mpf(r)/100)))
    save(d,'window_counter.json',dict(input=sha(record.read_bytes()),verified=len(diff),diff=diff,
        cross=xfer,counts=net.budget.counts))
