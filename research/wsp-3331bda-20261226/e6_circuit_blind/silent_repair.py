"""A post-load runtime bias is not an input crossing. No fitting labels."""
from study import NAMES,probes,alg,load,anonymize,actor,record,held,HERE,digest
from harness import CTX,np,json,predictions,encode,observed_cfg,state,sha256
from controls import reread,deviation
from copy import deepcopy

GRID=1<<24


def measured(policy,query):
    p,s=query
    q=np.asarray(policy.predict(p,s)['q'])
    return np.sort(q[CTX.legal(p,s)])


def energy(q):
    return float(q@q)


def extra(plan,delta):
    candidate=deepcopy(plan)
    n=candidate['network']
    if delta=='flip':
        n['w2'][2]=[-v for v in n['w2'][2]]
        n['b2'][2]*=-1
    else:n['b2'][2]+=delta
    return candidate


def solve(q,base,read,observed_sum):
    # Inputs are predicted repair scores, each predicted clean sum of squares,
    # the two rounded scalar responses, and the optional first signed sum-difference.
    if abs(q[0]-q[1])<=1.e-8:raise alg.Refuse('lack of excitation')
    d=read/GRID-base
    p=(d[0]-d[1])/(2*(q[0]-q[1]))
    return float(p),float(observed_sum)


def case(key,controls,verify):
    model,pin=load(key)
    t,g,T,secret=anonymize(model,NAMES.index(key))
    reference=observed_cfg(model,secret,(0,0),secret['route'],secret['sign'])
    p=controls[-1][0]
    probes4=[(p,state(p,actions,None))for actions in ([2],[2,1])]
    assert all(alg.legal(*s)==(0,2)for s in probes4)
    records=[]
    prediction=predictions(actor(reference),verify)
    fingerprint=None
    for delta in (0.,.25,-.5,1.,'flip'):
        damaged=encode(extra(reference,delta))
        live=reread(damaged)
        inputs,y,bit=record(live,controls,secret['bus'])
        if fingerprint is None:fingerprint=(inputs,y,bit)
        assert np.array_equal(inputs,fingerprint[0])and np.array_equal(y,fingerprint[1])and bit==fingerprint[2]
        # The diagnosis code receives no signs, class IDs, trusted output order,
        # pre-fault responses or reference activation values.
        order,slots=alg.decode_bus(g,T,np.asarray(model['confusion']),controls,inputs)
        book,tail,_=alg.observations(t,inputs,controls)
        wire,role,polarity=alg.diagnose(book,tail,y,bit)
        assert wire==(0,0)
        net=alg.rewire(t,slots,role,polarity)
        w,b,a,d=(np.asarray(net[k])for k in ('w1','b1','w2','b2'))
        wait=[];repair=[];baseline=[]
        for public,s in probes4:
            x=alg.features(public,s,alg.canonical(T,order),np.asarray(model['confusion']))
            z=a@np.tanh(w@x+b)+d
            wait.append(z[0]);repair.append(z[2])
            baseline.append(z[0]**2+z[2]**2+2*np.tanh(z[3]/2)**2)
        seen=[measured(live,pair)for pair in probes4]
        quant=np.rint(np.array(list(map(energy,seen)))*GRID).astype(np.int64)
        signed=np.rint(GRID*sum(seen[0]))/GRID-wait[0]-repair[0]
        double,total=solve(repair,baseline,quant,signed)
        slope=abs(repair[0]-repair[1])
        radius=(1/GRID+2.e-10)/(2*slope)
        if delta!='flip':
            assert abs(double-delta)<radius and abs(total-delta)<.5/GRID+1.e-10
            rival=extra(reference,-2*repair[0]-delta)
            value=energy(measured(actor(rival),probes4[0]))
            assert abs(value-energy(seen[0]))<1.e-11
            assert abs(-2*repair[0]-2*delta)>1.e-7
            ambiguous=bool(np.rint(value*GRID)==quant[0])
        else:
            assert abs(double)<radius
            ambiguous=None
        # A disagreement of the two estimators blocks the constant-bias repair.
        compatible=bool(abs(double-total)<radius+.5/GRID+2.e-10)
        assert compatible==(delta!='flip')
        restored=None
        if compatible:
            packed=encode(dict(model,network=net))
            assert packed==encode(reference)
            restored=deviation(prediction,predictions(reread(packed),verify))
            assert restored['max_score']==0.
        records.append(dict(type=delta,visible_on_three=False,one_square_twin=ambiguous,
                      inferred_signed=total,inferred_two_squares=double,compatible=compatible,
                      before=deviation(prediction,predictions(live,verify)),after=restored))
    return dict(source=pin,levels=list(map(float,repair)),error_bound_square=radius,controls=records)


def main():
    queries=probes()[0]
    verify=held()
    out={k:case(k,queries,verify)for k in NAMES}
    return dict(files={f:digest(f)for f in ('seal.json','REPAIR_SCOPE.md','silent_repair.py')},
               states=len(verify),results=out)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))
