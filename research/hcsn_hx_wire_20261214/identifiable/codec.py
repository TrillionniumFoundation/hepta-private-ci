"""Terminal ADC intervals fitted using only prior decoded telemetry.
No fitted hidden coefficient or teacher intermediate state is sent to the decoder.
"""
from recover import (np,arc,Options,Meter,DOMAINS,HERE,ROOT,layers,flat,last,pass_layer,
                     key,fit,recover,readout,quality,train,threadpool_limits,json,
                     sha256,argparse,Path,Request,maxabs)


class Codec:
    def __init__(self,plant,mode,opt):
        self.plant=layers(plant)
        self.opt=opt
        self.mode=mode
        self.stage=None
        self.rows=[]
        self.cached={k:{} for k in ('audio','digits','top')}
        self.diagnostics=[]
        assert opt.channels==16 and opt.bits==8 and opt.sigma==0

    def advance(self):
        """The instrument repeats the decoder on the previous group of readings."""
        if not self.rows:
            return
        layer,n=self.stage
        inputs=np.concatenate([x for x,_ in self.rows])
        y=np.concatenate([v for _,v in self.rows])
        a,prev,t,b=key(inputs,n,self.cached[layer])
        w,_=fit(a,y,prev,t,b,self.opt.solver)
        if n==1:
            self.cached[layer].update(win=w[:-1],b=w[-1])
        else:
            self.cached[layer]['w']=w
        self.rows=[]

    def measure(self,layer,domain,x,sl):
        n=x.shape[1]
        if self.stage!=(layer,n):
            self.advance()
            self.stage=(layer,n)
        estimated=pass_layer(self.cached[domain],x) if layer=='top' else x
        # Compute ADC thresholds before accessing the current observation.
        limit=.65*np.tanh(.684)
        center,radius=0.,1.
        if self.mode!='fixed':
            radius=limit if n==1 else .35*limit+.65
        if self.mode=='predictive' and n==2:
            _,prev,t,_=key(estimated,n,self.cached[layer])
            upper=prev+.65*np.tanh(t+.684)+.015
            lower=prev+.65*np.tanh(t-.684)-.015
            center=.5*(upper+lower)
            radius=.5*(upper-lower)
        b=last(self.plant,domain,x,layer=='top')[:,sl]
        raw=(b-arc.B0)/arc.DB
        ratio=(raw-center)/radius
        integers=np.clip(np.rint(ratio*127),-127,127)
        reconstructed=center+radius*(integers/127)
        value=(arc.B0+arc.DB*reconstructed-arc.B0)/arc.DB
        self.rows.append((estimated,value))
        self.diagnostics.append(dict(layer=layer,duration=n,domain=domain,count=b.size,
               clipped=int((np.abs(ratio)>1).sum()),radius_mean=float(np.mean(radius)),
               adc_max_B_error=maxabs(raw-value)*float(arc.DB)))
        return value


def evaluate(sets,seed):
    p,_=train(sets,seed)
    raw={k:sets[k][0][0] for k in DOMAINS}
    pending={}
    for mode in ('fixed','horizon','predictive'):
        opt=Options(repeat=4,bits=8,solver='moment')
        meter=Codec(p,mode,opt)
        model,blocks=recover(raw,meter.measure,opt)
        meter.advance()
        assert maxabs(flat(meter.cached)-flat(model))<1.e-10
        head,_=readout(model,raw,lambda k,x:arc.network(p,k,x,'arc')[0],opt.repeat)
        pending[mode]=(model,head,meter.diagnostics)
    base={k:arc.network(p,k,v[2][0],'arc')[0] for k,v in sets.items()}
    out={}
    for mode,(model,head,diag) in pending.items():
        r=quality(model,p,head,sets,base)
        out[mode]=dict(errors=r,observations=diag,
                       scalars=sum(b['count'] for b in diag),clipped=sum(b['clipped'] for b in diag))
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    args=ap.parse_args()
    with threadpool_limits(1):
        data={k:arc.load_data(k,args.audio) for k in DOMAINS}
        r={str(seed):evaluate(data,seed) for seed in (13,41,97)}
        r.update(code=sha256(Path(__file__).read_bytes()).hexdigest(),
                 source=sha256((HERE/'recover.py').read_bytes()).hexdigest())
        print(json.dumps(r,allow_nan=False,indent=1))
