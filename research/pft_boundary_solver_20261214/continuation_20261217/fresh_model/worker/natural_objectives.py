"""Frozen-feature objectives and same-quadratic numerical controls."""
import math
import numpy as np
RHOS = (1e-6,1e-3,1e-1)
BETAS = (1,16,256)
RIDGE_TOLERANCE = 1e-8
CE_TOLERANCE = 1e-7
CG_MAXIMUM = 4096
CE_MAX_ITERATIONS = 2000
CE_MAX_EVALUATIONS = 10000

def finite_matrix(value,name):
    value=np.asarray(value,dtype=np.float64)
    if value.ndim!=2 or not min(value.shape) or not np.isfinite(value).all():
        raise ValueError("invalid finite matrix: "+name)
    return np.ascontiguousarray(value)

def statistics(hidden,protected,labels,maximum_logits,own_logits):
    h=finite_matrix(hidden,"training hidden")
    p=finite_matrix(protected,"protection hidden")
    labels=np.asarray(labels,dtype=np.int64)
    maximum=np.asarray(maximum_logits,dtype=np.float64)
    own=np.asarray(own_logits,dtype=np.float64)
    n,d=h.shape
    if p.shape[1]!=d or labels.shape!=(n,) or maximum.shape!=(n,) or own.shape!=(n,):
        raise ValueError("training shapes disagree")
    if not np.isfinite(maximum).all() or not np.isfinite(own).all():
        raise ValueError("nonfinite parent logits")
    classes=np.unique(labels)
    columns=np.searchsorted(classes,labels)
    target=np.zeros((n,len(classes)),dtype=np.float64)
    target[np.arange(n),columns]=np.maximum(0.0,maximum-own+3.0)
    gram=h.T@h/n
    protected_gram=p.T@p/len(p)
    rhs=h.T@target/n
    scale=float(np.trace(gram)/d)
    if not math.isfinite(scale) or scale<=0:
        raise ValueError("invalid regularizer scale")
    return dict(h=h,p=p,target=target,classes=classes,columns=columns,
                gram=gram,protected_gram=protected_gram,rhs=rhs,variance_scale=scale)

def system(stats,rho,beta):
    if rho not in RHOS or beta not in BETAS:
        raise ValueError("hyperparameters outside frozen grid")
    regularizer=rho*stats["variance_scale"]
    matrix=(stats["gram"]+beta*stats["protected_gram"]).copy()
    matrix.flat[::len(matrix)+1]+=regularizer
    return matrix,stats["rhs"],regularizer


def ridge_value_gradient(stats,delta,rho,beta):
    a,r,regularizer=system(stats,rho,beta)
    error=stats["h"]@delta-stats["target"]
    protected=stats["p"]@delta
    value=(float(np.sum(error*error))/len(error)+beta*float(np.sum(protected*protected))/len(protected)+regularizer*float(np.sum(delta*delta)))/2
    gradient=a@delta-r
    return value,gradient,regularizer

def residual_report(a,r,delta):
    residual=a@delta-r
    norm=float(np.linalg.norm(residual))
    initial=float(np.linalg.norm(r))
    columns=np.linalg.norm(residual,axis=0)
    denominators=np.maximum(1.0,np.linalg.norm(r,axis=0))
    return {"gradient_frobenius":norm,"initial_gradient_frobenius":initial,
      "relative_gradient":norm/max(1.0,initial),
      "per_column_true_gradient":columns.tolist(),
      "per_column_relative_gradient":(columns/denominators).tolist()}

def direct(a,r):
    factor=np.linalg.cholesky(a)
    delta=np.linalg.solve(factor.T,np.linalg.solve(factor,r))
    result=residual_report(a,r,delta)
    result["converged"]=bool(result["relative_gradient"]<=RIDGE_TOLERANCE)
    result["method"]="numpy_cholesky_two_solves"
    return delta,result

def pcg(a,r):
    diagonal=np.diag(a)
    if (diagonal<=0).any() or not np.isfinite(diagonal).all():
        raise ValueError("nonpositive Jacobi preconditioner")
    delta=np.zeros_like(r)
    residual=r.copy()
    z=residual/diagonal[:,None]
    direction=z.copy()
    rz=np.sum(residual*z,axis=0)
    target=RIDGE_TOLERANCE*max(1.0,float(np.linalg.norm(r)))/math.sqrt(r.shape[1])
    active=np.linalg.norm(residual,axis=0)>target
    direction[:,~active]=0
    counts=np.zeros(r.shape[1],dtype=np.int64)
    for iteration in range(CG_MAXIMUM):
        if not active.any():
            break
        product=a@direction
        denominator=np.sum(direction*product,axis=0)
        if (denominator[active]<=0).any() or not np.isfinite(denominator[active]).all():
            raise ValueError("PCG lost positive curvature")
        alpha=np.zeros(r.shape[1]); alpha[active]=rz[active]/denominator[active]
        delta+=direction*alpha
        residual-=product*alpha
        counts[active]+=1
        possible=active&(np.linalg.norm(residual,axis=0)<=target)
        if possible.any():
            true=r[:,possible]-a@delta[:,possible]
            residual[:,possible]=true
            active[possible]=np.linalg.norm(true,axis=0)>target
        new_z=residual/diagonal[:,None]
        new_rz=np.sum(residual*new_z,axis=0)
        scale=np.zeros(r.shape[1]); scale[active]=new_rz[active]/rz[active]
        direction=new_z+direction*scale
        direction[:,~active]=0
        rz=new_rz
    report=residual_report(a,r,delta)
    report.update({"converged":report["relative_gradient"]<=RIDGE_TOLERANCE,
      "method":"independent_column_Jacobi_PCG","per_column_iterations":counts.tolist(),
      "maximum_iterations":CG_MAXIMUM})
    return delta,report

class CrossEntropy:
    def __init__(self,stats,parent_class_logits,rest_logsumexp):
        import torch
        self.torch=torch
        self.stats=stats
        self.h=torch.from_numpy(stats["h"].copy())
        self.z=torch.from_numpy(finite_matrix(parent_class_logits,"parent class logits").copy())
        self.rest=torch.from_numpy(np.asarray(rest_logsumexp,dtype=np.float64).copy())
        self.columns=torch.from_numpy(stats["columns"].astype(np.int64))
        self.protected=torch.from_numpy(stats["protected_gram"].copy())
        if self.z.shape!=(len(self.h),len(stats["classes"])) or self.rest.shape!=(len(self.h),):
            raise ValueError("compressed vocabulary shape mismatch")
        if not torch.isfinite(self.rest).all():
            raise ValueError("nonfinite complement logsumexp")

        self.parent_normalizer=torch.logaddexp(self.rest,torch.logsumexp(self.z,dim=1))
        self.parent_class_probability=torch.exp(self.z-self.parent_normalizer[:,None])

    def loss(self,delta,regularizer,beta,per_example=False):
        torch=self.torch
        scores=self.z+self.h@delta
        normalizer=torch.logaddexp(self.rest,torch.logsumexp(scores,dim=1))
        nll=normalizer-scores[torch.arange(len(scores)),self.columns]
        if per_example:
            return nll
        penalty=(beta*torch.sum(delta*(self.protected@delta))+regularizer*torch.sum(delta*delta))/2
        return nll.mean()+penalty

    def optimization_loss(self,delta,regularizer,beta):
        # Exact same real objective minus the constant parent mean NLL.
        # expm1/log1p preserve small loss differences near a stationary point.
        torch=self.torch
        update=self.h@delta
        bounded=torch.clamp(update,min=-40.0,max=40.0)
        relative_change=torch.sum(self.parent_class_probability*torch.expm1(bounded),dim=1)
        safe=(torch.amax(torch.abs(update),dim=1)<40.0)&(relative_change>-0.5)
        normalized_change=torch.log1p(torch.clamp(relative_change,min=-0.5))
        if not bool(torch.all(safe)):
            outside=~safe
            normalized_change=normalized_change.clone()
            normalized_change[outside]=torch.logaddexp(self.rest[outside],
                torch.logsumexp(self.z[outside]+update[outside],dim=1))-self.parent_normalizer[outside]
        difference=normalized_change-update[torch.arange(len(update)),self.columns]
        penalty=(beta*torch.sum(delta*(self.protected@delta))+regularizer*torch.sum(delta*delta))/2
        return difference.mean()+penalty

    def evaluate(self,delta,rho,beta):
        torch=self.torch
        regularizer=rho*self.stats["variance_scale"]
        value=torch.tensor(np.asarray(delta),dtype=torch.float64,requires_grad=True)
        objective=self.loss(value,regularizer,beta)
        gradient,=torch.autograd.grad(objective,value)
        return float(objective.detach()),gradient.detach().numpy().copy(),regularizer

    def verify_parent(self,parent_nll,parent_gradient):
        torch=self.torch
        zero=torch.zeros((self.h.shape[1],self.z.shape[1]),dtype=torch.float64,requires_grad=True)
        nll=self.loss(zero,0.0,0,per_example=True)
        gradient,=torch.autograd.grad(nll.mean(),zero)
        actual=nll.detach().numpy()
        g=gradient.detach().numpy()
        nll_error=float(np.max(np.abs(actual-parent_nll)))
        gradient_error=float(np.linalg.norm(g-parent_gradient))
        bound=1e-10*max(1.0,float(np.linalg.norm(parent_gradient)))
        if nll_error>1e-10 or gradient_error>bound:
            raise ValueError("zero-update full-vocabulary parent oracle mismatch")
        centered=self.optimization_loss(zero,0.0,0)
        centered_gradient,=torch.autograd.grad(centered,zero)
        centered_error=float(np.linalg.norm(centered_gradient.detach().numpy()-parent_gradient))
        if float(centered.detach())!=0.0 or centered_error>bound:
            raise ValueError("centered optimization loss parent oracle mismatch")
        return {"maximum_per_example_nll_error":nll_error,"gradient_frobenius_error":gradient_error,
                "centered_zero_update_loss":float(centered.detach()),
                "centered_gradient_frobenius_error":centered_error,
                "gradient_error_bound":bound,"all_vocabulary_oracle":True}

    def fit(self,rho,beta):
        torch=self.torch
        regularizer=rho*self.stats["variance_scale"]
        delta=torch.zeros((self.h.shape[1],self.z.shape[1]),dtype=torch.float64,requires_grad=True)
        try:
            initial_value,initial_gradient,_=self.evaluate(delta.detach().numpy(),rho,beta)
            initial_norm=float(np.linalg.norm(initial_gradient))
            if not math.isfinite(initial_value) or not math.isfinite(initial_norm):
                raise ValueError("nonfinite initial objective/gradient")
        except (RuntimeError,ValueError) as error:
            return delta.detach().numpy().copy(),{
              "converged":False,"failure":type(error).__name__+": "+str(error),
              "failure_stage":"initial_evaluation","iterations":0,"closure_evaluations":0,
              "global_fit_evaluations":1,"reserved_postfit_objective_checks":2,
              "maximum_iterations":CE_MAX_ITERATIONS,"maximum_global_fit_evaluations":CE_MAX_EVALUATIONS,
              "terminal_evaluation_attempted":False,"terminal_point_recomputed":False,
              "accepted_point_recomputed":False,"terminal_point_status":"initial_evaluation_failed",
              "step_return_ignored":True,"torch_version":torch.__version__}
        denominator=max(1.0,initial_norm)
        absolute_infinity_tolerance=CE_TOLERANCE*denominator/math.sqrt(delta.numel())
        optimizer=torch.optim.LBFGS([delta],lr=1.0,max_iter=CE_MAX_ITERATIONS,
          max_eval=CE_MAX_EVALUATIONS-4,tolerance_grad=absolute_infinity_tolerance,
          tolerance_change=0.0,history_size=20,line_search_fn="strong_wolfe")
        calls=0
        failure=None
        class EvaluationBudget(RuntimeError):
            pass

        def closure():
            nonlocal calls
            if calls>=CE_MAX_EVALUATIONS-4:
                raise EvaluationBudget("global fit evaluation budget exhausted")
            calls+=1
            optimizer.zero_grad(set_to_none=True)
            loss=self.optimization_loss(delta,regularizer,beta)
            if not torch.isfinite(loss):
                raise ValueError("nonfinite CE objective")
            loss.backward()
            if not torch.isfinite(delta.grad).all():
                raise ValueError("nonfinite CE gradient")
            return loss
        try:
            optimizer.step(closure)
        except (RuntimeError,ValueError) as error:
            failure=type(error).__name__+": "+str(error)
        result=delta.detach().numpy().copy()
        final_evaluation_failure=None
        try:
            value,gradient,_=self.evaluate(result,rho,beta)
            norm=float(np.linalg.norm(gradient))
            if not np.isfinite(result).all() or not math.isfinite(value) or not math.isfinite(norm):
                raise ValueError("nonfinite terminal update/objective/gradient")
        except (RuntimeError,ValueError) as error:
            final_evaluation_failure=type(error).__name__+": "+str(error)
            value=None
            norm=None
        state=optimizer.state.get(delta,{})
        converged=bool(failure is None and final_evaluation_failure is None
                       and norm/denominator<=CE_TOLERANCE)
        report={"converged":converged,"initial_objective":initial_value,"final_objective":value,
          "initial_gradient_frobenius":initial_norm,"gradient_frobenius":norm,
          "relative_gradient":None if norm is None else norm/denominator,
          "strong_convexity_suboptimality_bound":None if norm is None else norm*norm/(2*regularizer),
          "iterations":int(state.get("n_iter",0)),"closure_evaluations":calls,"global_fit_evaluations":calls+2,
          "maximum_iterations":CE_MAX_ITERATIONS,"maximum_global_fit_evaluations":CE_MAX_EVALUATIONS,
          "reserved_postfit_objective_checks":2,"terminal_point_recomputed":final_evaluation_failure is None,
          "terminal_evaluation_attempted":True,"final_evaluation_failure":final_evaluation_failure,
          "accepted_point_recomputed":failure is None and final_evaluation_failure is None,
          "terminal_point_status":("terminal_evaluation_failed" if final_evaluation_failure is not None else "optimizer_returned") if failure is None else "unaccepted_trial_after_optimizer_exception","step_return_ignored":True,"failure":failure,
          "optimization_objective":"original_full_vocabulary_JB_minus_parent_NLL_constant",
          "torch_version":torch.__version__,"tolerance_change":0.0,
          "infinity_stop_tolerance":absolute_infinity_tolerance}
        return result,report
