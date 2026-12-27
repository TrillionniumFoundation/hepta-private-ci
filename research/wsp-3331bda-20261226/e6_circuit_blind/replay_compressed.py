"""A closed numerical interface and actual 20-bit indistinguishability witness."""
from harness import *
from controls import fixtures,same,reread,deviation
from study import NAMES,manifest
from agent import Agent
import integer,tempfile


def wire_case(policy,exam,perm,bits):
    inputs,scores,bit=record(policy,exam,perm)
    codes=np.rint(inputs*512).astype(np.int64)
    levels=np.rint(alg.energy(scores)*(1<<bits)).astype(np.int64)
    return codes,levels,bit


def check(agent,cfg,truth,exam):
    n=correct=verified=0
    for name,wire,route,sign in fixtures(truth):
        raw=encode(observed_cfg(cfg,truth,wire,route,sign))
        x,E,bit=wire_case(reread(raw),exam,truth['bus'],21)
        response=agent.diagnose(E,bit)
        n+=1
        correct+=int(same(response,(wire,route,sign)))
        inferred=encode(dict(cfg,network=agent.current_network(response)))
        verified+=int(inferred==raw)
    return dict(n=n,located=correct,restored_effective=verified)


def indistinguishable(agent,cfg,truth,exam,pair):
    actors=[];labels=[];measurements=[]
    for row in pair:
        i,k=divmod(row,len(alg.ROUTES))
        wire=tuple(alg.CROSS[i])
        sign=1 if agent.tail[row]>0 else -1
        raw=encode(observed_cfg(cfg,truth,wire,alg.ROUTES[k],sign))
        a=reread(raw)
        x,E,bit=wire_case(a,exam,truth['bus'],20)
        assert bit==1
        labels.append(dict(wire=list(map(int,wire)),route=alg.ROUTES[k].tolist(),sign=sign,
             archive=sha256(raw).hexdigest()))
        actors.append(a)
        measurements.append((x,E,bit))
    assert all(np.array_equal(a,b) for a,b in zip(*measurements,strict=True))
    try:agent.diagnose(E,bit,bits=20)
    except alg.Refuse:pass
    else:raise AssertionError('indistinguishable interfaces must not be accepted')
    B=held()
    gap=deviation(*[predictions(a,B)for a in actors])
    return dict(traces=labels,code=E.tolist(),bit=bit,held_difference=gap,rejected=True)


def main():
    assert json.loads((HERE/'seal.json').read_bytes())==manifest()
    report=json.loads((HERE/'precision.json').read_bytes())
    exam=probes()[0]
    out={}
    with tempfile.TemporaryDirectory(dir=HERE)as d:
        exe=integer.build(d)
        for key in NAMES:
            cfg,pin=load(key)
            ts,g,T,secret=anonymize(cfg,NAMES.index(key))
            X=np.stack([bus_values(p,s,actor(cfg))for p,s in exam])[:,secret['bus']]
            X9=np.rint(X*512).astype(np.int64)
            agent=Agent(exe,ts,g,T,np.array(cfg['confusion']),exam,X9)
            out[key]=check(agent,cfg,secret,exam)
            if key=='e6':
                pair=report['results'][key]['status'][20]['pair']
                out[key]['collision']=indistinguishable(agent,cfg,secret,exam,pair)
    return dict(results=out,files={s:digest(s)for s in
                 ('agent.py','replay_compressed.py','seal.json','precision.json')})


if __name__=='__main__':print(json.dumps(main(),indent=2,sort_keys=True))
