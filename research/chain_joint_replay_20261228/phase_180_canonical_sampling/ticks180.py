"""Portable synthetic Bernoulli-risk replay. No weights, natural data or production access."""
from decimal import Decimal as D,localcontext,ROUND_HALF_EVEN
from pathlib import Path
from bisect import bisect_right
from hashlib import sha256
import json,random,struct,platform
H,B,T=64,2048,60
K=1<<64
S=10**12
SEEDS=(281311,281312,281313,281314)
def need(test):
    if not test:raise ValueError("reference consistency")
def enc(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode("ascii")
def digest(x):return sha256(x).hexdigest()
def nearest(x):return int(x.to_integral_value(rounding=ROUND_HALF_EVEN))
def sigmoid(x):return 1/(1+(-x).exp())
def bucket_weights(tick,index):
    t=D(tick)/S
    c=D('.6')if index else D('-.8')
    p=sigmoid(t+c)
    a=sigmoid(t+D('.3')+c/5)
    b=sigmoid(-t-D('.7')+c/10)
    v0=D('.4')*a
    v1=(1+b)/2
    d0=v0*(1-a)
    d1=-b*(1-b)/2
    eta=D('1.5')
    mass=(1-p)**H
    step=(eta*(v1-v0)/H).exp()
    weight=(eta*v0).exp()
    moment=weight*((1-p)+p*step)**H
    sums=D(0)
    cuts=[]
    table=[]
    total=D(0)
    for k in range(H+1):
        sums+=mass
        total+=weight*mass
        if k<H:cuts.append(nearest(sums*K))
        table.append((weight,d0+(d1-d0)*k/H,(k-H*p)/eta))
        mass=mass*(H-k)*p/((k+1)*(1-p))
        weight*=step
    need(abs(total-moment)<D('1e-34') and abs(sums-1)<D('1e-34'))
    need(0<=cuts[0]<=cuts[-1]<=K and sorted(cuts)==cuts)
    return cuts,table,moment

def tape(seed):
    rng=random.Random(seed)
    return b''.join(struct.pack('<QQ',rng.getrandbits(64),rng.getrandbits(64))for _ in range(B*T))
def run(seed,draws,full,reverse=False):
    t=400000000000
    states=[t]
    costs=[]
    hist=sha256()
    thresholds=sha256()
    gradients=[]
    moments=sha256()
    for j in range(T+1):
        bins,weights,z=zip(*(bucket_weights(t,i)for i in (0,1)))
        costs.append(nearest(((3*z[0]+7*z[1])/10).ln()*S/D('1.5')))
        if j==T:break
        thresholds.update(enc(bins))
        counts=[0]*(2*(H+1))
        for u,v in struct.iter_unpack('<QQ',draws[16*B*j:16*B*(j+1)]):
            i=int(u >= (3*K+5)//10)
            k=bisect_right(bins[i],v)
            counts[i*(H+1)+k]+=1
        need(sum(counts)==B)
        hist.update(struct.pack('<130H',*counts))
        numerator=denominator=D(0)
        items=enumerate(counts)
        if reverse:items=reversed(list(items))
        for idx,count in items:
            if count:
                i,k=divmod(idx,H+1)
                w,a,b=weights[i][k]
                numerator+=count*w*(a+b if full else a)
                denominator+=count*w
        need(denominator>=B)
        moments.update(enc([nearest(numerator*S),nearest(denominator*S)]))
        g=nearest(numerator*S/denominator)
        gradients.append(g)
        t=max(-3*S,min(3*S,nearest(D(t)-D(g)/2)))
        states.append(t)
    return dict(seed=seed,full=full,tape=digest(draws),thresholds=thresholds.hexdigest(),
                histogram=hist.hexdigest(),moments=moments.hexdigest(),states=states,
                cost_ticks=costs,gradient_ticks=gradients)

def main():
    out=[]
    for seed in SEEDS:
        bits=tape(seed)
        for full in (True,False):
            pair=[]
            for prec,rev in [(48,False),(72,True)]:
                with localcontext()as ctx:
                    ctx.prec=prec
                    ctx.rounding=ROUND_HALF_EVEN
                    pair.append(run(seed,bits,full,rev))
            need(pair[0]==pair[1])
            out.append(pair[0])
    data=dict(profile='synthetic-two-context-64-v1',rng='Python Random getrandbits(64) LE pairs',
        python=platform.python_version(),scale=S,batch=B,horizon=H,updates=T,training_rows=0,
        prec_and_reversed=[[48,False],[72,True]],old_stream=False,production=False,
        traces=out,traces_sha256=digest(enc(out)))
    wire=enc(data)
    with Path('ticks180.json').open('xb')as f:f.write(wire)
    print('ticks',len(wire),digest(wire),data['traces_sha256'])
if __name__=='__main__':main()
