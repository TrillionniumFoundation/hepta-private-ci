"""Transfer frozen choices. Only the two feasible strategy values are needed for matched differences."""
from statistics import mean
from elicit import json,Path,read,sources,sha,TYPES,ACCURACY,Q,require
from verify_fluid import transform


def gains(model,policies):
    values=[[transform(model[t+"_integer"][k])for t in TYPES]for k in TYPES]
    output=[]
    for q,a in zip(ACCURACY,policies,strict=True):
        require(str(q)==a["signal"])
        x,y=a["fixed_units"]
        p=[float((q*x+(1-q)*y)/Q),float(((1-q)*x+q*y)/Q)]
        u=[l*p[i]+r*(1.-p[i]) for i,(l,r)in enumerate(values)]
        regret=max(max(v)-z for v,z in zip(values,u))
        if not output:
            base,initial=u,regret
        output.append([u[0]-base[0],u[1]-base[1],initial-regret])
    return output


def compute():
    ref=read("elicit-orders.json")
    sources(ref)
    names=["elicit_eval.py","elicit-orders.json","fluid-evaluation.json","two-evaluation.json"]
    result={}
    for area,policies in ref["orders"].items():
        data=read(area+"-evaluation.json")
        sources(data)
        rows={}
        for key,r in data["panels"].items():
            parts=[gains(x,plan)for x,plan in zip(r["models"],policies,strict=True)]
            out=[]
            for j,q in enumerate(ACCURACY):
                v=[x[j]for x in parts]
                z=[min(a,b)for a,b,_ in v]
                out.append(dict(signal=str(q),means=[mean(col)for col in zip(*v)],
                                both=sum(x>1.e-12 for x in z),worst=min(z),average_floor=mean(z)))
            rows[key]=out
        result[area]=rows
    return dict(sources={k:sha(k)for k in names},panels=result)


if __name__=="__main__":
    with Path("elicit-results.json").open("x")as f:
        json.dump(compute(),f,sort_keys=True,indent=2,allow_nan=False)
        print(file=f)
