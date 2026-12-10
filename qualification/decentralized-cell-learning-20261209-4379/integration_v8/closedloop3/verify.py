"""Offline aggregate checks. With --full, also re-run each experiment in a clean interpreter."""
import os,sys,json,subprocess
from hashlib import sha256
from world import Action,Witness,D,require,canonical
from reference import Answer
from learners import ARMS
from run import frozen,table
from repair import certificate

def read(name):
    return json.loads((D/(name+'.json')).read_text())

def sanity():
    # Minimal constructed evidence, including missing receipt, negative and incorrect fare.
    u,b=Action('U'),Action('B',0)
    d=Action('D',0,0)
    t={(k,i):set() for k in 'DC' for i in (0,1)}
    answer=Answer(1,{0:t})
    allcalls=[u,b,*[Action(k,0,i) for k,i in t]]
    require(answer.grade({0:None},allcalls)=='ok','negative')
    require(answer.grade({0:None},allcalls[:-1])=='missing_probes','unsupported negative')
    require(answer.grade({},allcalls)=='wrong_scope','scope')
    require(answer.grade({0:None},[u])=='missing_records','missing booking')
    t['D',0].add(((1,),17))
    witness=Witness('D',0,(1,),17)
    require(answer.grade({0:witness},[u,b,d])=='ok','witness')
    require(answer.grade({0:witness},[u,b])=='missing_witness','unbound receipt')
    require(answer.grade({0:witness._replace(price=18)},[u,b,d])=='invalid_quote','wrong fare')
    require(answer.grade({0:None},allcalls)=='missed_quote','false negative')

def verify():
    sanity()
    require(sha256((D/'LOCK.json').read_bytes()).hexdigest()==
        '316be60304e34c36b700d73701b18209a31939b24423676076440b3031c7022e','lock pin')
    frozen()
    v=read('MODEL')['values']
    model=dict(active={(k,tuple(z)):a for (k,z),a in v['active']})
    for key in ('hit','back','weight'):
        model[key]={j:value for j,(_,value) in enumerate(v[key])}
    check=certificate(model)
    repair=read('REPAIR')
    require(check==repair['proof'],'score certificate')
    report=read('RESULT')
    require(report['train']==read('TRAIN'),'train summary')
    for r in report.values():r['policies']={arm:r['policies'][arm] for arm in ARMS}
    require(table({k:report[k] for k in ['train','dev','test','extra']})==
            (D/'SUMMARY.csv').read_text(),'table')
    for k,n in [('train',20),('dev',7),('test',7),('extra',466)]:
        row=report[k]
        base=row['base']
        require(base['owners']==n and base['tasks']==n*3,'tasks')
        require(base['floor']==base['tasks']+base['bookings']+base['positives']+4*base['negatives'],'floor')
        policies=row['policies']
        require(set(policies)==set(ARMS),'arms')
        require(policies['packed']['path_digest']==policies['cells']['path_digest'],'packed')
        for arm,x in policies.items():
            require(x['tasks']==sum(v for k,v in x.items() if k.startswith('end_')),'outcomes')
            require(x['reads']==sum(v for k,v in x.items() if k.startswith('read_')),'reads')
            require(x['paid']==x['complete_reads']+65*(x['tasks']-x['success']),'failure charge')
            require(x['complete_floor']<=x['complete_reads'],'floor')
        variants=repair['streams'][k]['variants']
        require(len(variants)==18,'post hoc checks')
        for arm,a in variants.items():
            require(a['floor']==base['floor'] and a['success']==base['tasks'],'recovery')
            require(a['floor']<=a['reads']<=a['max_certificate_reads'],'bound')
            require(len(set(a['added']))==len(a['added'])<=25,'growth bound')
        require(variants['broadcast']['reads']==policies['no_graph']['reads'],'broadcast')
        require(variants['warm_grow']['path_sha256']==variants['warm_fallback']['path_sha256'],'repairs')
    previous=read('OVERNIGHT')
    require(previous['original_exact_replay'] and previous['panel']['total']['queries']==5320,'audit')
    require(previous['panel']['total']['corrected_join_mismatch']==0,'date table')
    require(read('DIAGNOSTIC')['corrected']['invalid_witness']==0,'train evidence')
    print('ok: frozen artifacts, synthetic negative controls, bounds and summary consistency')

def full():
    jobs=[
        ('DIAGNOSTIC','from diagnostic import *;value=diagnostic(*load())'),
        ('RESULT','from run import *;value=reproduce()'),
        ('REPAIR','from repair import *;value=exercise()'),
        ('OVERNIGHT','from overnight import *;value=audit()')]
    for label,code in jobs:
        stmt=code+";from world import D,canonical,require;import json;require(json.loads(canonical(value))==json.loads((D/'"+label+".json').read_text()),'replay mismatch')"
        subprocess.run([sys.executable,'-B','-c',stmt],check=True,cwd=D)
        print('ok: '+label,flush=True)

if __name__=='__main__':
    verify()
    if sys.argv[1:]==['--full']:full()
    elif sys.argv[1:]:raise SystemExit('use --full or no argument')
