"""Train-only time-block selection of a scalar conditional-mean role head.

Targets are observed USD, not action labels or counterfactual rewards. The
selection API accepts training arrays only; external evaluation is separate.
All matrix fits use FP64. No autograd and no model/body mutations occur here.
"""
from __future__ import annotations
import dataclasses
import math
import numpy as np

DEFAULT_ALPHAS=(1e-6,1e-4,1e-2,1.,100.,10000.)

@dataclasses.dataclass
class ScalarHead:
    weight: np.ndarray
    bias: float
    family: str
    alpha: float | None = None

    def predict(self, features):
        return np.asarray(features,dtype=np.float64) @ self.weight + self.bias


def regression_metrics(prediction,target):
    prediction=np.asarray(prediction,dtype=np.float64).reshape(-1)
    target=np.asarray(target,dtype=np.float64).reshape(-1)
    if prediction.shape!=target.shape or not len(target) or not np.isfinite(prediction).all() or not np.isfinite(target).all():
        raise ValueError('finite equal nonempty scalar prediction/target vectors required')
    error=prediction-target
    return dict(count=len(target),mse_usd2=float(np.mean(error**2)),rmse_usd=float(np.sqrt(np.mean(error**2))),
        mae_usd=float(np.mean(np.abs(error))),bias_usd=float(np.mean(error)),
        residual_centered_mse_usd2=float(np.mean((error-error.mean())**2)))


def candidates(alphas=DEFAULT_ALPHAS,include_prior=True):
    if any(not math.isfinite(float(a)) or a<=0 for a in alphas):
        raise ValueError('ridge strengths must be finite and strictly positive')
    result=[('mean',None)]
    if include_prior:result += [('no_change',None),('bias_only',None)]
    result += [('ridge',float(a)) for a in sorted(set(alphas),reverse=True)]
    if include_prior:result += [('residual_ridge',float(a)) for a in sorted(set(alphas),reverse=True)]
    return result


class PreparedFit:
    """One centered, standardized design decomposition reused across alphas."""
    def __init__(self,x,y,prior=None):
        self.x=np.asarray(x,dtype=np.float64);self.y=np.asarray(y,dtype=np.float64).reshape(-1)
        if self.x.ndim!=2 or len(self.x)!=len(self.y) or len(self.y)<2:
            raise ValueError('at least two aligned training rows required')
        if not np.isfinite(self.x).all() or not np.isfinite(self.y).all():raise ValueError('nonfinite fit data')
        self.prior=prior
        if prior is not None and prior.weight.shape!=(self.x.shape[1],):raise ValueError('prior head width mismatch')
        self.mean=self.x.mean(0);std=self.x.std(0)
        self.scale=np.where(std>1e-8,std,1.)
        self.z=(self.x-self.mean)/self.scale
        gram=self.z @ self.z.T/len(self.y)
        self.eigenvalues,self.eigenvectors=np.linalg.eigh((gram+gram.T)/2)
        self.eigenvalues=np.maximum(self.eigenvalues,0.)

    def fit(self,family,alpha=None):
        d=self.x.shape[1]
        if family=='mean':return ScalarHead(np.zeros(d),float(self.y.mean()),family)
        if family=='no_change':
            if self.prior is None:raise ValueError('no prior')
            return ScalarHead(self.prior.weight.copy(),float(self.prior.bias),family)
        if family in ('bias_only','residual_ridge'):
            if self.prior is None:raise ValueError('no prior')
            prior_weight=self.prior.weight;prior_bias=self.prior.bias
        elif family=='ridge':prior_weight=np.zeros(d);prior_bias=0.
        else:raise ValueError('unknown calibration family')
        residual=self.y-(self.x @ prior_weight+prior_bias)
        intercept=float(residual.mean())
        if family=='bias_only':return ScalarHead(prior_weight.copy(),prior_bias+intercept,family)
        if alpha is None or not math.isfinite(alpha) or alpha<=0:raise ValueError('positive ridge strength required')
        centered=residual-intercept
        dual=self.eigenvectors @ ((self.eigenvectors.T @ centered)/(self.eigenvalues+alpha))
        delta=(self.z.T @ dual/len(self.y))/self.scale
        weight=prior_weight+delta;bias=float(prior_bias+intercept-self.mean @ delta)
        if not np.isfinite(weight).all() or not math.isfinite(bias):raise ValueError('nonfinite calibrated head')
        return ScalarHead(weight,bias,family,float(alpha))


def chronological_folds(observation_start,observation_end,*,excluded_validation=None,fold_count=3):
    start=np.asarray(observation_start,dtype=np.int64);end=np.asarray(observation_end,dtype=np.int64)
    if start.shape!=end.shape or start.ndim!=1 or np.any(end<start):raise ValueError('invalid observation intervals')
    n=len(start)
    if n<4*(fold_count+1):raise ValueError('insufficient records for time-block selection')
    excluded=np.zeros(n,bool) if excluded_validation is None else np.asarray(excluded_validation,dtype=bool)
    if excluded.shape!=(n,):raise ValueError('excluded validation shape mismatch')
    order=np.argsort(end,kind='stable');blocks=np.array_split(order,fold_count+1);result=[]
    for i in range(1,len(blocks)):
        validation=blocks[i][~excluded[blocks[i]]]
        if len(validation)<3:raise ValueError('fewer than three unseen labels in an inner validation block')
        candidate=np.concatenate(blocks[:i])
        fit=candidate[end[candidate]<start[validation].min()]
        if len(fit)<4:raise ValueError('too few earlier records after observation-window purge')
        result.append((fit,validation))
    return result


def select_from_training(features,targets_usd,observation_start,observation_end,*,prior=None,
                         excluded_validation=None,alphas=DEFAULT_ALPHAS,fold_count=3):
    """Select once using only training arrays, then refit on all training rows.

    Exclude labels consumed by the parent body/head or its replay gate from
    internal validation. This is conditional head selection: a pre-existing
    model's shared normalization/representation is not retrospectively refit.
    """
    x=np.asarray(features,dtype=np.float64);y=np.asarray(targets_usd,dtype=np.float64).reshape(-1)
    if x.ndim!=2 or len(x)!=len(y):raise ValueError('feature/label shape mismatch')
    pool=candidates(alphas,include_prior=prior is not None)
    folds=chronological_folds(observation_start,observation_end,
        excluded_validation=excluded_validation,fold_count=fold_count)
    scores={str((family,alpha)):dict(family=family,alpha=alpha,squared_error_sum=0.,count=0,folds=[])
            for family,alpha in pool}
    fold_info=[]
    for number,(fit,validation) in enumerate(folds):
        prepared=PreparedFit(x[fit],y[fit],prior)
        fold_info.append(dict(fold=number,fit_local_indices=fit.tolist(),validation_local_indices=validation.tolist(),
            fit_records=len(fit),validation_records=len(validation),
            fit_observation_end_max=int(np.asarray(observation_end)[fit].max()),
            validation_observation_start_min=int(np.asarray(observation_start)[validation].min())))
        for family,alpha in pool:
            head=prepared.fit(family,alpha)
            metrics=regression_metrics(head.predict(x[validation]),y[validation])
            row=scores[str((family,alpha))]
            row['squared_error_sum']+=metrics['mse_usd2']*len(validation);row['count']+=len(validation)
            row['folds'].append(dict(fold=number,**metrics))
    ranking=[]
    for row in scores.values():
        row['oof_mse_usd2']=row['squared_error_sum']/row['count'];ranking.append(row)
    preference={'no_change':0,'mean':1,'bias_only':2,'residual_ridge':3,'ridge':4}
    ranking.sort(key=lambda r:(r['oof_mse_usd2'],preference[r['family']],-(r['alpha'] or 0.)))
    choice=ranking[0];final=PreparedFit(x,y,prior).fit(choice['family'],choice['alpha'])
    report=dict(selection_partition='training_only',external_development_used_for_selection=False,
        external_test_used=False,objective='mean squared error in observed USD; constants are means, not medians',
        feature_context='fixed parent representation; this is conditional head selection, not an end-to-end unseen-body claim',
        training_records=len(y),feature_width=x.shape[1],folds=fold_info,
        excluded_supervised_exposure_records=int(np.asarray(excluded_validation,dtype=bool).sum()) if excluded_validation is not None else 0,
        selected=dict(family=choice['family'],alpha=choice['alpha'],oof_mse_usd2=choice['oof_mse_usd2']),
        candidate_ranking=ranking,final_training_metrics=regression_metrics(final.predict(x),y))
    return final,report
