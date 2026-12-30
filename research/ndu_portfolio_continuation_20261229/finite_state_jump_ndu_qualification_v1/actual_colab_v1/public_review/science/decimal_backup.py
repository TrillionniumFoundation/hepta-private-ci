"""Moment backup for this qualification only; no deployment authority."""
from decimal import Decimal as D
from cases import delta_guard, NUMERIC_ALLOWANCE, ROOT_RESIDUAL_LIMIT
LN2 = D(2).ln()

def logcosh_tanh(value):
    a=abs(value);e=(-2*a).exp()
    lc=a+(1+e).ln()-LN2;th=(1-e)/(1+e)
    return lc,th if value>=0 else -th

def constants(m):
    q,M,beta,rho,lam,R=(m[k] for k in ("qbar","M","beta","rho","lam","R"))
    B=q*M+R+beta*((1+q*M*M).sqrt()-1)+rho*M+lam*logcosh_tanh(M)[0]
    E=beta*q*q*M*M/2;L=2*q*(1+beta*M)+rho+lam
    C_T=E+(rho+lam)*(B+E*m["delta_max"])
    return {"B":B,"E":E,"L":L,"C_T":C_T,"C":C_T+L*B/2}

def box(m,values):
    if len(values)!=m["n"] or any(not isinstance(x,D) or not x.is_finite()
            or x< -m["M"] or x>0 for x in values):
        raise ValueError("actual continuation must remain in the declared box")

class Kernel:
    def __init__(self,budget,evidence):
        self.budget=budget;self.evidence=evidence;self.last=None
    def h(self,m,delta,value):
        lc,th=logcosh_tanh(value)
        return ((1+delta*m["rho"])*value+delta*m["lam"]*lc,
                1+delta*(m["rho"]+m["lam"]*th))
    def inverse(self,m,delta,rhs):
        if m["lam"]==0:
            self.budget.tick("closed_solve_calls")
            value=rhs/(1+delta*m["rho"])
            return value,(1+delta*m["rho"])*value-rhs,0
        self.budget.tick("nonlinear_solve_calls")
        lo=-m["M"];hi=D(0)
        if self.h(m,delta,lo)[0]-rhs>NUMERIC_ALLOWANCE or rhs>NUMERIC_ALLOWANCE:
            raise ValueError("root bracket and invariant domain")
        value=rhs/(1+delta*m["rho"])
        if not lo<=value<=hi:value=(lo+hi)/2
        for iteration in range(1,97):
            self.budget.tick("root_iterations")
            lhs,derivative=self.h(m,delta,value);residual=lhs-rhs
            if not residual.is_finite() or derivative<=0:raise ValueError("finite increasing root equation")
            if abs(residual)<=ROOT_RESIDUAL_LIMIT:return value,residual,iteration
            if residual<0:lo=value
            else:hi=value
            proposal=value-residual/derivative
            value=proposal if lo<proposal<hi else (lo+hi)/2
        raise ArithmeticError("fixed96 safeguarded Newton iterations exhausted")

    def action(self,m,i,action,values,delta,tag):
        self.budget.tick("backup_calls");box(m,values);delta_guard(m,delta)
        row={"tag":tag,"state":i,"values":values,"delta":delta,"action":action,"complete":False}
        self.last=row
        try:
            q=action["q"];rate=sum(q,D(0))
            p=[delta*x for x in q];p[i]=1-delta*rate
            if any(x<0 for x in p) or sum(p,D(0))!=1:
                raise ValueError("exact nonnegative probability row")
            mu=sum((p[j]*values[j] for j in range(m["n"])),D(0))
            var=sum((p[j]*(values[j]-mu)**2 for j in range(m["n"])),D(0))
            second=sum((p[j]*values[j]**2 for j in range(m["n"])),D(0))
            b=sum((q[j]*(values[j]-values[i]) for j in range(m["n"])),D(0))
            gamma=sum((q[j]*(values[j]-values[i])**2 for j in range(m["n"])),D(0))
            rhs=mu-m["beta"]*delta*((1+var/delta).sqrt()-1)+delta*action["r"]
            value,residual,iterations=self.inverse(m,delta,rhs)
            identities={"mean":mu-values[i]-delta*b,
                        "variance":var/delta-gamma+delta*b*b,
                        "second_moment":var-second+mu*mu}
            ok=(var>=0 and -m["M"]<=value<=0 and abs(residual)<=ROOT_RESIDUAL_LIMIT
                and all(abs(x)<=NUMERIC_ALLOWANCE for x in identities.values()))
            row.update(probabilities=p,mu=mu,variance=var,second_moment=second,b=b,gamma=gamma,
                rhs=rhs,value=value,residual=residual,iterations=iterations,
                identities=identities,complete=True,passed=ok)
            self.evidence.emit("ACTION_BACKUPS",row)
            if not ok:raise ArithmeticError("moment identity, root residual or box gate")
            return value
        except BaseException as error:
            row.update(error_type=type(error).__name__,error=str(error)[:1024])
            try:self.evidence.emit("ACTION_FAILURES",row)
            except BaseException as secondary:row["retention_error"]=type(secondary).__name__
            raise

    def step(self,m,values,delta,tag,policy=None):
        if policy is not None and (len(policy)!=m["n"] or any(type(a) is not int
                or not 0<=a<len(m["actions"][i]) for i,a in enumerate(policy))):
            raise ValueError("fixed finite policy row")
        output=[];selected=[]
        for i,actions in enumerate(m["actions"]):
            labels=range(len(actions)) if policy is None else (policy[i],)
            candidates=[(a,self.action(m,i,actions[a],values,delta,
                        tag+":s"+str(i)+":a"+str(a))) for a in labels]
            best=max(candidates,key=lambda pair:pair[1])
            selected.append(best[0]);output.append(best[1])
        result=tuple(output);box(m,result)
        self.evidence.emit("STEP_RESULTS",{"tag":tag,"input":values,"output":result,
            "selected":selected,"delta":delta,"fixed_policy":policy})
        return result,tuple(selected)
