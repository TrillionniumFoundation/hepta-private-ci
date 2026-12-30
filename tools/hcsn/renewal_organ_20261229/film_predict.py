"""Sealed question-only transfer with a bidirectional multi-object cell."""
from pathlib import Path
import json,sys,time
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_graph import Cinema,mm,digest,check
from film_roles import Roles
HERE=Path(__file__).resolve().parent
PINS={'kb.txt':'9b4d3b3066266075ad1577b4beed68e6e112e76e1a29ed2cb00a2896d2b792af',
      'vanilla_train_templates.txt':'41643e0114149558471051a779642554143ad2d6e2280b48e18e415c33b95642',
      'blind_questions.jsonl':'d7d7e1909bd55eeba90bf37e925afafe292e859760ab63476844e5f7eaa67875'}
ARMS=('pulse','exact','bag','reset')
def file(p):return digest(p.read_bytes())
def dump(p,data):
    with p.open('xb') as z:z.write((json.dumps(data,sort_keys=True,indent=1)+'\n').encode())
    return file(p)
def body():
    deps='film_graph.py film_roles.py film_predict.py film_routes.txt hia_q38.py hia_q38.hepta mq_memory.py mq_facts.py mq_synapse.py mq_synapse_load.py core_small.py weights/mq_synapse.json'
    pins={n:file(HERE/n) for n in deps.split()}
    return digest(json.dumps(pins,sort_keys=True,separators=(',',':')).encode()),pins
def read(d,name):
    b=(d/name).read_bytes()
    check(digest(b)==PINS[name],name)
    return b.decode('utf8').splitlines()
def project(t):
    i=t.find('[');j=t.rfind(']')
    if not 0<=i<j:return None,None
    return t[i+1:j],t[:i]+'[]'+t[j+1:]
def evaluate(d,out,smoke):
    clock=time.monotonic()
    identity,pins=body()
    engine=mm.CarryNative()
    g=Cinema(read(d,'kb.txt'),engine)
    forms=read(d,'vanilla_train_templates.txt')
    model=Roles(forms,(HERE/'film_routes.txt').read_text(),HERE/'weights'/'mq_synapse.json')
    if smoke:
        test=Counter()
        for form,path in model.exact.items():
            j=model.parse(form,set('ADWGYLTRVadwgyltrv'))
            test['exact']+=j['exact']==path
            test['pulse']+=j['pulse']==path
            test['bag']+=j['bag']==path
        for i in range(1,len(g.words),100):
            for r in sorted(g.domain[i]):
                for v in g.expand(i,r)[:3]:
                    check(i in g.expand(v,r.swapcase()),'inverse')
                    test['inverse']+=1
        return dict(smoke=test,info=g.info,program=identity,peak=model.peak,
                    hia=engine.calls,seconds=time.monotonic()-clock)
    out.mkdir(mode=0o700)
    start=time.monotonic()
    questions=read(d,'blind_questions.jsonl')
    check(len(questions)==78186,'mixed')
    count=Counter()
    files={a:(out/(a+'.jsonl')).open('xb') for a in ARMS}
    try:
        for item in questions:
            subject,form=project(json.loads(item))
            idx=g.code.get(subject)
            if idx is None:
                count['unknown']+=1
                plans=dict.fromkeys(ARMS)
            else:plans=model.parse(form,g.domain[idx])
            for arm in ARMS:
                names=g.read(subject,plans[arm])
                check(len(names)==len(set(names)),'repeat')
                files[arm].write((json.dumps(names,ensure_ascii=False,separators=(',',':'))+'\n').encode())
                count['returned_'+arm]+=bool(names)
    finally:
        for f in files.values():f.close()
    check(g.bank.fingerprint()==g.start,'weight change')
    stats=dict(program=identity,sources=pins,graph=g.info,inputs=PINS,n=len(questions),
              outputs={k:file(out/(k+'.jsonl')) for k in ARMS},counts=count,hia=engine.calls,
              score_error=model.peak,patterns=len(model.cache),gpu=False,
              seconds=time.monotonic()-clock,after_setup=time.monotonic()-start)
    return dict(seal=dump(out/'receipt.json',stats),capture=stats)

if __name__=='__main__':
    check(len(sys.argv)==3,'projection folder and fresh destination or --smoke')
    print(json.dumps(evaluate(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[2]=='--smoke'),sort_keys=True,indent=1))
