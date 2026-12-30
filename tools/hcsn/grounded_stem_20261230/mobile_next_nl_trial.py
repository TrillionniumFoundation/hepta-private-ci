"""Blind stage A. Accepts an ordered JSON array of request strings and no answer metadata."""
import argparse
from pathlib import Path
import json
import random
import sys
import tempfile
import time
from mobile_next_runtime import check,offline,deps,compile_ui,HERE
from mobile_next_model import canonical,digest
from mobile_next_trial import (Worker,STATIONS,seal as old_seal,bytes_of,update,total,audit,disk)
from mobile_next_nl_field import Linguistic
from mobile_next_nl_test import CONTROL,tests

SEED=141703
MODES=('drop_head','early_redirect','late_redirect','lost_save')


def seal():
    check(old_seal()=='928e3033eed159d64bf1f5e07d5210766c8b48223750ef19855e94efcbb4e9e8','base package')
    raw=(HERE/'mobile_next_nl_frozen.sha256').read_bytes()
    for line in raw.decode().splitlines():
        h,key=line.split('  ')
        check(key.startswith('mobile_next_nl_') and Path(key).name==key and
              digest((HERE/key).read_bytes())==h,'changed experiment')
    return digest(raw)


def stock(case,seed):
    rng=random.Random(seed+case*73)
    names=list(STATIONS)
    rng.shuffle(names)
    # All rows have the same opening inventory, forcing a row-specific postcondition.
    inventory=rng.randrange(40,71)
    return [[name,inventory,rng.randrange(5,16),0] for name in names]


def one(folder,workers,model,case,mode,q,log,seed):
    writer,reader=workers
    rows=stock(case,seed)
    site=folder/f'stock{case:02}.tsv'
    with site.open('xb') as f:
        f.write(bytes_of(rows))
    screen,log['before']=audit(case,site,rows,writer,False)
    answer,log['parse']=model.linguistic(q,screen,mode=='drop_head')
    log['dispatch']=False
    if answer is not None:
        label,value=answer
        original=log['parse']['slot']
        other=(original+1)%6
        request=rows[other][0] if mode=='early_redirect' else label
        proposed,log['edit']=model.choose(screen,3,request)
        ok,log['binding']=model.bind(screen,log['parse'],proposed)
    else:
        ok=False
    if not ok:
        writer.close()
        _,log['verified']=audit(case,site,rows,reader,False)
        reader.close()
        check(log['before']==log['verified'],'changes during abstention')
        return

    # Only the fault arm changes the selected row after the independent binding check.
    chosen=other if mode=='late_redirect' else proposed
    edited=json.loads(writer.reply(f'enter {chosen} {value}'))
    committed=update(rows,chosen,value)
    intended=update(rows,original,value)
    check([node['stock'] for node in edited[:6]]==[row[1] for row in committed] and
          disk(site,rows)==log['before']['file'],'premature persistence')
    button,log['save']=model.choose(edited,2,'Save')
    check(button==6,'no Save')
    log.update(dispatch=True,index=chosen,value=value)
    if mode=='lost_save':
        # Simulate losing the callback value at the host boundary. Never retry a write blindly.
        writer.reply(f'tap {button}')
    else:
        check(writer.reply(f'tap {button}')=='written 1','save callback')
    writer.close()
    view,log['saved']=audit(case,site,committed,reader,True)
    if mode=='lost_save':
        retry,log['retry']=model.choose(view,2,'Save')
        check(retry<0 and log['retry']['gate'][2]==0,'duplicate save')
    observed=view[original]['sum']
    goal=intended[original][1]+intended[original][2]
    check(total(committed)==total(intended) and (observed==goal)==(committed==intended),'sum')
    # This status means "matches the proposed command". It cannot judge the interpretation.
    key=(case%3+1,1,(case//3)%2+1)
    ack,log['status']=model.observe(key,observed,goal)
    undo,log['undo']=model.choose(view,2,'Undo')
    check(undo==7 and reader.reply(f'tap {undo}')=='written 1','undo callback')
    reader.close()
    _,log['restored']=audit(case,site,rows,writer,False)
    writer.close()
    check(log['before']==log['restored'],'unrestored')
    _,log['revoke']=model.observe(key,None,None,previous=ack)
    log['chain']=digest(canonical([log[k] for k in ('before','saved','status','restored','revoke')]))


def run(src,dependencies,questions,dev=False):
    offline()
    lock=seal() if not dev else None
    tests()
    check(type(questions) is list and len(questions)==(3 if dev else 36)
          and all(type(q) is str and 1<=len(q)<=240 for q in questions),'questions only')
    seed=607 if dev else SEED
    plans=[('blind',q) for q in questions]
    controls=CONTROL[:1] if dev else CONTROL
    plans.extend((mode,q) for q,_,_,_ in controls for mode in MODES)
    cp=deps(dependencies)
    results=[]
    workers=[]
    errors=[]
    info={}
    begin=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='mobile-next-') as d:
        folder=Path(d)
        try:
            compile_ui(folder,cp)
            for role in ('first','second'):
                workers.append(Worker(folder,role,dependencies,cp))
            check(workers[0].p.pid!=workers[1].p.pid,'process independence')
            model=Linguistic(src,folder)
            info=model.info
            check(info['linguistic']==LANGUAGE_SHA,'language parameters')
            for worker in workers:
                check(worker.reply(limit=450)=='ready 34','SDK')
            print('Ready',file=sys.stderr,flush=True)
            for number,(mode,q) in enumerate(plans):
                log=dict(case=number,mode=mode,q=digest(q.encode()),completed=False)
                results.append(log)
                try:
                    one(folder,workers,model,number,mode,q,log,seed)
                    log['completed']=True
                except Exception as e:
                    log['error']=type(e).__name__
                    if type(e) is ValueError:
                        log['detail']=str(e)[:100]
                    raise
                print(number,mode,'done',file=sys.stderr,flush=True)
        except Exception as e:
            errors.append(type(e).__name__+((' '+str(e)[:100]) if type(e) is ValueError else ''))
        finally:
            for worker in workers:
                try:
                    worker.end()
                except Exception as e:
                    errors.append('exit '+type(e).__name__)
    for number in range(len(results),len(plans)):
        mode,q=plans[number]
        results.append(dict(case=number,mode=mode,q=digest(q.encode()),completed=False,error='skipped_after_fault'))
    return dict(schema='hepta.android34.language.v1',seed=seed,dev=dev,lock=lock,model=info,errors=errors,
                questions=digest(canonical(questions)),roles=[dict(w.count) for w in workers],plans=results,
                elapsed=round(time.monotonic()-begin,2),external_devices=0,production=False)


LANGUAGE_SHA='103518fb47d0325f971bfc7859947c39ddb519cdc32091d8652c69ca5f7b844d'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('deps',type=Path)
    p.add_argument('questions',type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.src,args.deps,json.loads(args.questions.read_bytes())),
                     sort_keys=True,separators=(',',':'),allow_nan=False))
