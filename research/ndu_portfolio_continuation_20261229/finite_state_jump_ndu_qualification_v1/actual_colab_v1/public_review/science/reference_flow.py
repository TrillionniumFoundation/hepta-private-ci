"""Independent generator ODE reference; does not import the moment-backup implementation."""
from decimal import Decimal as D
from cases import REFERENCE_STEPS, NUMERIC_ALLOWANCE

def logcosh(value):
    return ((value.exp()+(-value).exp())/2).ln()

def reference_constants(m):
    q=m["qbar"];M=m["M"]
    B=q*M+m["R"]+m["beta"]*((1+q*M*M).sqrt()-1)+m["rho"]*M+m["lam"]*logcosh(M)
    L=2*q*(1+m["beta"]*M)+m["rho"]+m["lam"]
    return B,L

def field(m,values,budget):
    budget.tick("flow_evaluations")
    result=[]
    for i,choices in enumerate(m["actions"]):
        scores=[]
        for a in choices:
            differences=[values[j]-values[i] for j in range(m["n"])]
            drift=sum((q*d for q,d in zip(a["q"],differences)),D(0))
            gamma=sum((q*d*d for q,d in zip(a["q"],differences)),D(0))
            scores.append(drift+a["r"]-m["beta"]*((1+gamma).sqrt()-1))
        result.append(max(scores)-m["rho"]*values[i]-m["lam"]*logcosh(values[i]))
    if any(not x.is_finite() for x in result):raise ValueError("finite generator field")
    return tuple(result)

def closed_form(m):
    rho,T=m["rho"],m["T"];discount=(-rho*T).exp()
    if m["reference"]=="decay":
        if m["n"]!=1 or any(m[k]!=0 for k in ("qbar","beta","lam","R")):
            raise ValueError("closed decay assumptions")
        return tuple(discount*x for x in m["g"])
    if (m["reference"]!="two_state_linear" or m["n"]!=2 or m["beta"]!=0 or m["lam"]!=0
            or any(len(a)!=1 for a in m["actions"])):
        raise ValueError("closed two-state assumptions")
    a=m["actions"][0][0];b=m["actions"][1][0]
    if a["r"]!=b["r"]:raise ValueError("uniform reward closed form")
    forward,back=a["q"][1],b["q"][0];rate=forward+back
    mean=(back*m["g"][0]+forward*m["g"][1])/rate
    mixing=(-rate*T).exp();running=a["r"]*(1-discount)/rho
    return tuple(discount*(mean+mixing*(v-mean))+running for v in m["g"])

def reference(m,budget,evidence):
    if m["reference"]!="euler":
        values=closed_form(m)
        row={"model":m["name"],"kind":"closed_form_Decimal_evaluation","value":values,
             "exact_arithmetic_truncation_bound":D(0),"roundoff_bound":None,"reference_steps":0}
        evidence.write("REFERENCE_"+m["name"]+".json",row);return row
    B,L=reference_constants(m);h=m["T"]/REFERENCE_STEPS
    if h*L>1:raise ValueError("predeclared explicit Euler monotonicity CFL")
    v=m["g"];path=[v];largest=D(0)
    evidence.emit("REFERENCE_CHECKPOINTS",{"model":m["name"],"step":0,"value":v})
    try:
        for k in range(1,REFERENCE_STEPS+1):
            budget.tick("reference_steps")
            hv=field(m,v,budget);largest=max(largest,*map(abs,hv))
            v=tuple(x+h*y for x,y in zip(v,hv));path.append(v)
            if any(x< -m["M"] or x>0 for x in v) or largest>B+NUMERIC_ALLOWANCE:
                raise ArithmeticError("reference box or field bound")
            if k%128==0:evidence.emit("REFERENCE_CHECKPOINTS",
                {"model":m["name"],"step":k,"value":v,"largest_field":largest})
    except BaseException as error:
        try:evidence.write("REFERENCE_FAILED_"+m["name"]+".json",
            {"error_type":type(error).__name__,"error":str(error),"path":path,"step":len(path)-1})
        except BaseException:pass
        raise
    contraction=1-m["kappa"]*h
    remainder=(L*B/2)*h*(1-contraction**REFERENCE_STEPS)/m["kappa"]
    row={"model":m["name"],"kind":"independent_explicit_generator_Euler","value":v,
         "h":h,"reference_steps":REFERENCE_STEPS,"CFL_product":h*L,
         "exact_arithmetic_truncation_bound":remainder,"roundoff_bound":None,
         "largest_field":largest,"B":B,"L":L}
    evidence.write("REFERENCE_"+m["name"]+".json",dict(row,path=path))
    return row
