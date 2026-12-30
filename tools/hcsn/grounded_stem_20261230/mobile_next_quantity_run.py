"""Disclosed development regression on an isolated API 34 app. No new blind examples."""
import argparse
from collections import Counter
import itertools
import json
from pathlib import Path
import sys
import tempfile
import time
from mobile_next_runtime import HERE,check,offline,deps,compile_ui
from mobile_next_model import digest,canonical
from mobile_next_trial import Worker,update,bytes_of,total
from mobile_next_nl_trial import stock,one
from mobile_next_nl_test import DEV,REFUSE,STATIONS
from mobile_next_nl_eval import parse_reference
from mobile_next_nlx_trial import seal as previous_seal
from mobile_next_nlx_eval import observed,desired
from mobile_next_nlx_field import analytic as prior_word
from mobile_next_quantity_field import Linguistic,analytic,W,MINIMUM
from mobile_next_quantity_cases import table,cases,expected

OLD=(('first',141703,'93d78e4213b0ae10648887fdcf1dd2ed341decdaaf83557942c09565350a4db3'),
     ('second',437249,'3d984beb42293b5973aef98c0ff26e6e93eda0837ced33235edc9445e713bdca'))


def seal():
    check(previous_seal()=='66a64ac9efbb15287a9d53f8de500d0becb91939baec645fd14b494a065e80f9','previous lock')
    raw=(HERE/'mobile_next_quantity_frozen.sha256').read_bytes()
    for line in raw.decode().splitlines():
        pin,name=line.split('  ')
        check(name.startswith('mobile_next_quantity_') and Path(name).name==name and
              digest((HERE/name).read_bytes())==pin,'regression source')
    return digest(raw)


def proof():
    low=high=0
    max_veto=-12289
    veto=0
    for f in itertools.product((0,1),repeat=14):
        s=[sum(a*b for a,b in zip(row,f,strict=True)) for row in W]
        low=min(low,min(s))
        high=max(high,max(s))
        if any(f[7:]):
            max_veto=max(max_veto,max(s))
            veto+=1
    check(low>=-12288 and high<=4096 and max_veto<MINIMUM and veto==16256,'hard veto bound')
    return dict(count=16384,veto=veto,veto_max=max_veto,bounds=[low,high])


def old_inputs(one_raw,two_raw):
    for raw,(key,seed,pin) in zip((one_raw,two_raw),OLD,strict=True):
        check(digest(raw)==pin,'prior release changed')
        for i,s in enumerate(parse_reference(raw)):
            rows=stock(i,seed)
            yield key,i,observed(rows),s['q'],(s['intent'],s['station'],s['n'])
    rows=stock(0,9031)
    for i,(q,kind,j,n) in enumerate(DEV):
        yield 'initial',i,observed(rows),q,(kind,STATIONS[j],n)
    for i,q in enumerate(REFUSE):
        yield 'initial',len(DEV)+i,observed(rows),q,('refuse',None,None)


def replay(model,one_raw,two_raw):
    traces=[]
    for name,i,view,q,ref in old_inputs(one_raw,two_raw):
        answer,t=model.linguistic(q,view)
        inferred=(t['op'],answer[0],t['n']) if answer else ('refuse',None,None)
        check(analytic(q,view)==inferred,'physical and integer intent')
        traces.append(dict(source=name,case=i,correct=inferred==ref,previous_correct=prior_word(q,view)==ref,
                           decision=inferred,trace=t))
    return traces


def summary(data):
    counts=Counter()
    for p in data['prior']:
        counts[p['source']+'_n']+=1
        counts[p['source']+'_semantic']+=int(p['correct'])
        counts[p['source']+'_previous']+=int(p['previous_correct'])
        counts[p['source']+'_degraded']+=int(p['previous_correct'] and not p['correct'])
    for case,log in zip(cases(),data['actual'],strict=True):
        key=case['kind']
        truth=expected(case)
        counts['plans']+=1
        counts[key+'_n']+=1
        if not log['completed']:
            continue
        new=(log['index'],log['value']) if log['dispatch'] else None
        counts[key+'_correct']+=int(truth==new)
        counts['correct']+=int(truth==new)
        counts['wrong_writes']+=int(new is not None and new!=truth)
        counts['writes']+=int(new is not None)
        counts['omissions']+=int(new is None and truth is not None)
    return dict(counts)


def run(repo,jars,first,second):
    offline()
    locked=seal()
    cp=deps(jars)
    start=time.monotonic()
    result=dict(type='android.quantity.regression.v1',lock=locked,blind=False,formal_scores_unchanged=True,
                production=False,proof=proof(),prior=[],actual=[],errors=[])
    workers=[]
    with tempfile.TemporaryDirectory(prefix='mobile-next-') as d:
        folder=Path(d)
        try:
            compile_ui(folder,cp)
            for role in ('first','second'):
                workers.append(Worker(folder,role,jars,cp))
            check(workers[0].p.pid!=workers[1].p.pid,'worker independence')
            model=Linguistic(repo,folder)
            result['model']=model.info
            print('physical',model.info['linguistic'],file=sys.stderr,flush=True)
            result['prior']=replay(model,first.read_bytes(),second.read_bytes())
            for worker in workers:
                check(worker.reply(limit=450)=='ready 34','SDK level')
            print('prior done',len(result['prior']),file=sys.stderr,flush=True)
            for i,s in enumerate(cases()):
                log=dict(case=i,lang=s['lang'],task=s['task'],q=digest(s['q'].encode()),completed=False)
                result['actual'].append(log)
                seed=437249+73*(s['source']-i)
                # Equalize each contrast's initial UI. The model receives the ordinary live view.
                check(stock(i,seed)==table(s),'same starting table')
                one(folder,workers,model,i,'regression',s['q'],log,seed)
                log['completed']=True
                if (i+1)%6==0:
                    print('processed',i+1,file=sys.stderr,flush=True)
        except Exception as ex:
            result['errors'].append(type(ex).__name__+(' '+str(ex)[:100] if type(ex) is ValueError else ''))
        finally:
            for worker in workers:
                try:
                    worker.end()
                except Exception as ex:
                    result['errors'].append('exit '+type(ex).__name__)
    for i in range(len(result['actual']),72):
        result['actual'].append(dict(case=i,completed=False,error='skipped_after_fault'))
    result['calls']=[dict(p.count) for p in workers]
    result['seconds']=round(time.monotonic()-start,2)
    result['summary']=summary(result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['repo','jars','first','second']:
        p.add_argument(k,type=Path)
    print(json.dumps(run(**vars(p.parse_args())),sort_keys=True,separators=(',',':'),allow_nan=False))
