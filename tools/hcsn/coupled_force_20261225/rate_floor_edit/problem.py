"""A fixed three-coordinate minimum quadratic edit with a convex rate floor."""
from pathlib import Path
import sys
from time import perf_counter, process_time
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"continuous_rate"))
from rate import ContinuousRate


class BudgetStop(RuntimeError):
    pass


class Problem:
    def __init__(self,operator,base,diagonal,lower,upper,target):
        self.operator=operator
        self.base,self.diagonal,self.lower,self.upper=[np.array(v,dtype=float,copy=True)
            for v in [base,diagonal,lower,upper]]
        if any(v.shape!=(3,) or not np.isfinite(v).all() for v in
               [self.base,self.diagonal,self.lower,self.upper]):
            raise ValueError("finite three-coordinate edit contract required")
        if (np.any(self.diagonal<=0) or np.any(self.lower>=self.upper) or np.any(self.base<self.lower)
                or np.any(self.base>self.upper) or np.any(self.lower[1:]<0)):
            raise ValueError("positive diagonal cost and feasible nonnegative-force box required")
        if target.get("kind") not in ["log_rate","maximum_corner"]:
            raise ValueError("explicit log_rate or symbolic maximum_corner target required")
        if target["kind"]=="log_rate" and not np.isfinite(target.get("value",np.nan)):
            raise ValueError("finite log-rate target required")
        if not (np.all(operator.basis[:,0]>0) and np.all(operator.basis[:,1:]<0)):
            raise ValueError("fixed quadrature must retain strict coordinate monotonicity")
        self.target=dict(target)
        self.corner=np.array([self.lower[0],self.upper[1],self.upper[2]])
        self.constant=None
        self.strong_convexity=float(min(self.diagonal))

    def quadratic(self,x):
        delta=np.asarray(x)-self.base
        return float(.5*np.dot(self.diagonal*delta,delta)),self.diagonal*delta

    def constraint(self,result):
        if self.constant is None:
            raise RuntimeError("target constant has not been initialized")
        return -result["log_rate"]+self.constant,-result["gradient_log_rate"]

    def initialize(self,corner_result):
        self.constant=(self.target["value"] if self.target["kind"]=="log_rate"
                       else corner_result["log_rate"])

    def residual(self,x,gradient):
        residual=np.array(gradient,copy=True)
        residual=np.where(x==self.lower,np.minimum(residual,0),residual)
        residual=np.where(x==self.upper,np.maximum(residual,0),residual)
        return residual


class Tracker:
    def __init__(self,problem,*,max_calls=1000,max_seconds=30.):
        self.problem,self.max_calls,self.max_seconds=problem,max_calls,max_seconds
        self.started,self.cpu=perf_counter(),process_time()
        self.attempts=self.completed=self.interval_attempts=self.interval_completed=0
        self.history=[]
        self.best=None

    def guard(self,native=True):
        if native and self.attempts>=self.max_calls:
            raise BudgetStop("full_evaluation_cap")
        if perf_counter()-self.started>=self.max_seconds:
            raise BudgetStop("wall_cap")

    def evaluate(self,x,purpose):
        self.guard()
        self.attempts+=1
        started,cpu=perf_counter(),process_time()
        row=dict(kind="quadrature",purpose=purpose,attempt=self.attempts,status="failed")
        try:
            result=self.problem.operator.evaluate(x)
            self.completed+=1
            row.update(status="completed",log_rate=result["log_rate"])
            if self.problem.constant is not None:
                c,_=self.problem.constraint(result)
                q,_=self.problem.quadratic(x)
                row.update(constraint=c,quadratic=q)
                self.consider(x,result)
            return result
        except Exception as error:
            row.update(error_type=type(error).__name__,error=str(error))
            raise
        finally:
            row.update(call_seconds=perf_counter()-started,call_cpu_seconds=process_time()-cpu)
            self.history.append(row)

    def consider(self,x,result):
        c,_=self.problem.constraint(result)
        q,_=self.problem.quadratic(x)
        if c<=-1e-10 and (self.best is None or q<self.best["quadratic"]):
            self.best=dict(parameters=np.asarray(x).copy(),quadratic=q,constraint=c)

    def interval(self,function,*arguments,**keywords):
        self.guard(False)
        self.interval_attempts+=1
        started,cpu=perf_counter(),process_time()
        row=dict(kind="interval",attempt=self.interval_attempts,status="failed")
        try:
            value=function(*arguments,**keywords)
            self.interval_completed+=1
            row["status"]="completed"
            return value
        except Exception as error:
            row.update(error_type=type(error).__name__,error=str(error))
            raise
        finally:
            row.update(call_seconds=perf_counter()-started,call_cpu_seconds=process_time()-cpu)
            self.history.append(row)

    def audit(self):
        return dict(evaluation_attempts=self.attempts,evaluation_completed=self.completed,
            interval_attempts=self.interval_attempts,interval_completed=self.interval_completed,
            seconds=perf_counter()-self.started,cpu_seconds=process_time()-self.cpu,
            history=self.history,best_completed_feasible=None if self.best is None else {
                **self.best,"parameters":self.best["parameters"].tolist()})
