"""Exact logit secant accounting of the previously frozen feedback intervention."""
import numpy as np
from scipy.special import expit
import study

def bin_weights(blocks,y,n):
    groups={}
    for d,_,start,end,_ in blocks:groups[d]=groups.get(d,0)+(end-start)//n
    w=np.zeros(len(y))
    for d,_,start,end,_ in blocks:
        for i in range(start,end-n+1,n):
            inds=np.flatnonzero(y[i:i+n]);j=int(inds[0])+1 if len(inds) else n
            w[i:i+j]=1/(len(groups)*groups[d])
    return w

def link_loss(z,y,alpha,beta):
    p=np.clip(expit(z),1e-9,1-1e-9);h0=-np.log1p(-p)
    h=np.exp(alpha)*h0**beta;pc=-np.expm1(-h)
    loss=np.where(y,-np.log(pc),h)
    slope=np.where(y,-h*np.exp(-h)/pc,h)*beta*p/h0
    slope=np.where((p>1e-9)&(p<1-1e-9),slope,0)
    return loss,slope

def explain(enc,xb,ws,seal,y,blocks,reference,out):
    w=bin_weights(blocks,y,40);names=('log_wall','firing_mass','equity','put');records=[]
    for mode in study.MODES:
        for head in ('american_put','no_put_force'):
            tag=head+'_'+mode;coef=ws[tag]
            def features(z):return np.clip((z-ws[head+'/mean'])/ws[head+'/sd'],-8,8)
            full=features(enc['american_put']);cut=features(enc['no_put_force'])
            parts=((full-cut)*coef[1:9]).reshape(len(y),4,2).sum(-1)
            eta0=coef[0]+cut@coef[1:9];eta1=coef[0]+full@coef[1:9]
            if mode=='augment':
                eta0=eta0+xb@coef[9:];eta1=eta1+xb@coef[9:]
            delta=eta1-eta0;zerr=float(abs(delta-parts.sum(1)).max())
            assert zerr<1e-12
            g=seal['methods'][tag]
            for label,alpha,beta in [('raw',0.,1.),('calibrated',g['alpha'],g['beta'])]:
                l1,_=link_loss(eta1,y,alpha,beta);l0,_=link_loss(eta0,y,alpha,beta)
                _,sl=link_loss((eta1+eta0)/2,y,alpha,beta)
                mask=abs(delta)>1e-9;sl[mask]=(l1[mask]-l0[mask])/delta[mask]
                contributions=(w*sl)@parts
                exact=reference[f'{mode}-{label}-{head}-head']['nll']['mean']
                rec_err=float(abs(contributions.sum()-exact))
                assert rec_err<1e-12
                records.append(dict(mode=mode,head=head,clock=label,per_channel_nll_per_window=dict(zip(names,contributions.tolist())),
                                    reference_nll_total=exact,absolute_reconstruction_error=rec_err,
                                    maximum_abs_logit_reconstruction_error=zerr))
    study.dump(out,dict(interpretation='full encoder minus no-put-force encoder; donor-equal clock-to-first-event or censoring',
        n_bins_used=int((w>0).sum()),channel_order=names,rows=records))
