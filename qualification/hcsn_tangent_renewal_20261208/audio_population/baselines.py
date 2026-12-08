"""Small complete CPU references with explicit parameter and state budgets.

Leaky: two width-eight layers at the six observed frame times (314 parameters).
LIF: two width-eight hard-spike layers, 120 updates, triangular surrogate VJP
(314 parameters). Transformer: one width-four, one-head pre-LN block with an
eight-unit GELU feed-forward branch and fixed positions (274 parameters).
None of these is a claim about tuned or large-scale architecture performance.
"""
import numpy as np
from scipy.special import expit


def _softplus(x):return np.logaddexp(0.,x)


class LeakyAudio:
    def __init__(self,seed=271,width=8):
        self.width=width;self.frame_dt=3.51/6;rng=np.random.default_rng(seed)
        self.initial_theta={
            'encoder_weight':rng.normal(0,.5/4,(16,width)),'encoder_bias':np.zeros(width),
            'time_raw':np.full(2*width,np.log(np.expm1(.5))),
            'cross_weight':rng.normal(0,.5/np.sqrt(width),(width,width)),'cross_bias':np.zeros(width),
            'head_weight':rng.normal(0,.3/np.sqrt(width),(width,10)),'head_bias':np.zeros(10)}

    def copy_initial_theta(self):return {k:v.copy() for k,v in self.initial_theta.items()}

    def forward(self,theta,x,retain_tape=False):
        h=self.width;tau=1+_softplus(theta['time_raw']);beta=np.exp(-self.frame_dt/tau)
        encoded=np.tanh(x@theta['encoder_weight']+theta['encoder_bias'])
        first=np.zeros((len(x),h));second=np.zeros_like(first);pooled=np.zeros_like(first);tape=[]
        for f in range(6):
            old_first=first;old_second=second
            first=beta[:h]*first+(1-beta[:h])*encoded[:,f]
            drive=np.tanh(first@theta['cross_weight']+theta['cross_bias'])
            second=beta[h:]*second+(1-beta[h:])*drive;pooled+=second/6
            if retain_tape:tape.append((old_first,old_second,first,drive))
        logits=pooled@theta['head_weight']+theta['head_bias']
        return logits,{'x':x,'encoded':encoded,'beta':beta,'tau':tau,'pooled':pooled,'tape':tape},{}

    def backward(self,theta,cache,bar):
        h=self.width;g={k:np.zeros_like(v) for k,v in theta.items()}
        g['head_weight']=cache['pooled'].T@bar;g['head_bias']=bar.sum(axis=0)
        local=bar@theta['head_weight'].T/6;first_bar=np.zeros_like(local);second_bar=np.zeros_like(local)
        beta_bar=np.zeros(2*h);xbar=np.zeros_like(cache['x']);beta=cache['beta']
        for f in range(5,-1,-1):
            old_first,old_second,first,drive=cache['tape'][f]
            second_bar=second_bar+local
            beta_bar[h:]+=(second_bar*(old_second-drive)).sum(axis=0)
            drive_bar=second_bar*(1-beta[h:])*(1-drive*drive)
            g['cross_weight']+=first.T@drive_bar;g['cross_bias']+=drive_bar.sum(axis=0)
            first_bar=first_bar+drive_bar@theta['cross_weight'].T
            beta_bar[:h]+=(first_bar*(old_first-cache['encoded'][:,f])).sum(axis=0)
            encoded_bar=first_bar*(1-beta[:h])*(1-cache['encoded'][:,f]**2)
            g['encoder_weight']+=cache['x'][:,f].T@encoded_bar;g['encoder_bias']+=encoded_bar.sum(axis=0)
            xbar[:,f]=encoded_bar@theta['encoder_weight'].T
            first_bar=beta[:h]*first_bar;second_bar=beta[h:]*second_bar
        g['time_raw']=beta_bar*beta*self.frame_dt/cache['tau']**2*expit(theta['time_raw'])
        return g,xbar,None


class LIFAudio(LeakyAudio):
    """Hard threshold forward; full-reset triangular surrogate reverse.

    The optional frozen affine surrogate anchors are solely a derivative
    implementation check. They are never used to fit or score the benchmark.
    """
    def __init__(self,seed=271,width=8,substeps=20):
        super().__init__(seed,width);self.substeps=substeps;self.dt=self.frame_dt/substeps
        rng=np.random.default_rng(seed)
        self.initial_theta['encoder_weight']=rng.normal(0,.08/4,(16,width))
        self.initial_theta['time_raw'][:]=np.log(np.expm1(.15))
        self.initial_theta['cross_weight']=.2+rng.normal(0,.02,(width,width))
        self.initial_theta['cross_bias'][:]=.12

    def forward(self,theta,x,retain_tape=False,surrogate_anchors=None):
        h=self.width;steps=6*self.substeps;tau=.05+_softplus(theta['time_raw']);beta=np.exp(-self.dt/tau)
        drive=.15+x@theta['encoder_weight']+theta['encoder_bias']
        first=np.zeros((len(x),h));second=np.zeros_like(first);spikes=np.zeros_like(first);tape=[];first_count=0.
        for i in range(steps):
            old_first=first;old_second=second;u1=beta[:h]*first+drive[:,i//self.substeps]
            if surrogate_anchors is None:
                z1=(u1>=1).astype(float);g1=.3*np.maximum(0,1-np.abs(u1-1))
            else:
                a=surrogate_anchors[i];g1=a[4];z1=a[3]+g1*(u1-a[2])
            first=u1-z1;u2=beta[h:]*second+z1@theta['cross_weight']+theta['cross_bias']
            if surrogate_anchors is None:
                z2=(u2>=1).astype(float);g2=.3*np.maximum(0,1-np.abs(u2-1))
            else:
                g2=a[7];z2=a[6]+g2*(u2-a[5])
            second=u2-z2;spikes+=z2;first_count+=float(z1.sum())
            if retain_tape:tape.append((old_first,old_second,u1,z1,g1,u2,z2,g2))
        pooled=spikes/(steps*self.dt);logits=pooled@theta['head_weight']+theta['head_bias']
        cache={'x':x,'beta':beta,'tau':tau,'pooled':pooled,'tape':tape}
        return logits,cache,{'first_layer_spikes':first_count,'second_layer_spikes':float(spikes.sum())}

    def backward(self,theta,cache,bar):
        h=self.width;steps=6*self.substeps;beta=cache['beta'];g={k:np.zeros_like(v) for k,v in theta.items()}
        g['head_weight']=cache['pooled'].T@bar;g['head_bias']=bar.sum(axis=0)
        local=bar@theta['head_weight'].T/(steps*self.dt)
        first_bar=np.zeros_like(local);second_bar=np.zeros_like(local);beta_bar=np.zeros(2*h)
        xbar=np.zeros_like(cache['x'])
        for i in range(steps-1,-1,-1):
            old_first,old_second,u1,z1,g1,u2,z2,g2=cache['tape'][i]
            u2_bar=second_bar+g2*(local-second_bar)
            beta_bar[h:]+=(u2_bar*old_second).sum(axis=0)
            g['cross_weight']+=z1.T@u2_bar;g['cross_bias']+=u2_bar.sum(axis=0)
            z1_bar=u2_bar@theta['cross_weight'].T-first_bar
            u1_bar=first_bar+g1*z1_bar
            beta_bar[:h]+=(u1_bar*old_first).sum(axis=0)
            f=i//self.substeps
            g['encoder_weight']+=cache['x'][:,f].T@u1_bar;g['encoder_bias']+=u1_bar.sum(axis=0)
            xbar[:,f]+=u1_bar@theta['encoder_weight'].T
            first_bar=beta[:h]*u1_bar;second_bar=beta[h:]*u2_bar
        g['time_raw']=beta_bar*beta*self.dt/cache['tau']**2*expit(theta['time_raw'])
        return g,xbar,None


def _layer_norm(x,scale,bias):
    centered=x-x.mean(axis=-1,keepdims=True);inv=1/np.sqrt(np.mean(centered**2,axis=-1,keepdims=True)+1e-5)
    z=centered*inv;return z*scale+bias,(z,inv,scale)


def _layer_norm_backward(bar,cache):
    z,inv,scale=cache;q=bar*scale
    dx=inv*(q-q.mean(axis=-1,keepdims=True)-z*np.mean(q*z,axis=-1,keepdims=True))
    return dx,np.sum(bar*z,axis=(0,1)),bar.sum(axis=(0,1))


def _gelu(x):
    k=np.sqrt(2/np.pi);t=np.tanh(k*(x+.044715*x**3))
    return .5*x*(1+t),.5*(1+t)+.5*x*(1-t*t)*k*(1+3*.044715*x*x)


class TransformerAudio:
    def __init__(self,seed=271,width=4):
        self.width=width;rng=np.random.default_rng(seed)
        self.position=np.empty((6,width));angles=np.arange(6)[:,None]/10000**(np.arange(0,width,2)/width)
        self.position[:,0::2]=np.sin(angles);self.position[:,1::2]=np.cos(angles)
        self.initial_theta={'encoder_weight':rng.normal(0,.5/4,(16,width)),'encoder_bias':np.zeros(width)}
        for key in ['query','key','value','output']:
            self.initial_theta[key]=rng.normal(0,.5/np.sqrt(width),(width,width))
        self.initial_theta.update({'ff1':rng.normal(0,.5/np.sqrt(width),(width,2*width)),
            'ff1_bias':np.zeros(2*width),'ff2':rng.normal(0,.5/np.sqrt(2*width),(2*width,width)),
            'ff2_bias':np.zeros(width),'norm1_scale':np.ones(width),'norm1_bias':np.zeros(width),
            'norm2_scale':np.ones(width),'norm2_bias':np.zeros(width),
            'head_weight':rng.normal(0,.3/np.sqrt(width),(width,10)),'head_bias':np.zeros(10)})

    def copy_initial_theta(self):return {k:v.copy() for k,v in self.initial_theta.items()}

    def forward(self,theta,x,retain_tape=False):
        embedded=x@theta['encoder_weight']+theta['encoder_bias']+self.position
        normalized,norm1=_layer_norm(embedded,theta['norm1_scale'],theta['norm1_bias'])
        q=normalized@theta['query'];k=normalized@theta['key'];v=normalized@theta['value']
        scores=q@k.transpose(0,2,1)/np.sqrt(self.width)
        scores-=scores.max(axis=-1,keepdims=True);attention=np.exp(scores);attention/=attention.sum(axis=-1,keepdims=True)
        context=attention@v;residual=embedded+context@theta['output']
        normalized2,norm2=_layer_norm(residual,theta['norm2_scale'],theta['norm2_bias'])
        hidden,gelu_derivative=_gelu(normalized2@theta['ff1']+theta['ff1_bias'])
        output=residual+hidden@theta['ff2']+theta['ff2_bias'];pooled=output.mean(axis=1)
        logits=pooled@theta['head_weight']+theta['head_bias']
        cache={'x':x,'normalized':normalized,'norm1':norm1,'q':q,'k':k,'v':v,'attention':attention,
               'context':context,'normalized2':normalized2,'norm2':norm2,'hidden':hidden,
               'gelu_derivative':gelu_derivative,'pooled':pooled}
        return logits,cache,{}

    def backward(self,theta,c,bar):
        g={k:np.zeros_like(v) for k,v in theta.items()}
        g['head_weight']=c['pooled'].T@bar;g['head_bias']=bar.sum(axis=0)
        output_bar=np.broadcast_to((bar@theta['head_weight'].T)[:,None,:]/6,c['normalized'].shape)
        g['ff2']=np.einsum('bfi,bfj->ij',c['hidden'],output_bar);g['ff2_bias']=output_bar.sum(axis=(0,1))
        hidden_bar=(output_bar@theta['ff2'].T)*c['gelu_derivative']
        g['ff1']=np.einsum('bfi,bfj->ij',c['normalized2'],hidden_bar);g['ff1_bias']=hidden_bar.sum(axis=(0,1))
        extra,g['norm2_scale'],g['norm2_bias']=_layer_norm_backward(hidden_bar@theta['ff1'].T,c['norm2'])
        residual_bar=output_bar+extra
        g['output']=np.einsum('bfi,bfj->ij',c['context'],residual_bar)
        context_bar=residual_bar@theta['output'].T
        attention_bar=context_bar@c['v'].transpose(0,2,1)
        value_bar=c['attention'].transpose(0,2,1)@context_bar
        score_bar=c['attention']*(attention_bar-(attention_bar*c['attention']).sum(axis=-1,keepdims=True))
        query_bar=score_bar@c['k']/np.sqrt(self.width)
        key_bar=score_bar.transpose(0,2,1)@c['q']/np.sqrt(self.width)
        normalized_bar=np.zeros_like(c['normalized'])
        for key,local in [('query',query_bar),('key',key_bar),('value',value_bar)]:
            g[key]=np.einsum('bfi,bfj->ij',c['normalized'],local);normalized_bar+=local@theta[key].T
        extra,g['norm1_scale'],g['norm1_bias']=_layer_norm_backward(normalized_bar,c['norm1'])
        embedded_bar=residual_bar+extra
        g['encoder_weight']=np.einsum('bfi,bfj->ij',c['x'],embedded_bar);g['encoder_bias']=embedded_bar.sum(axis=(0,1))
        return g,embedded_bar@theta['encoder_weight'].T,None
