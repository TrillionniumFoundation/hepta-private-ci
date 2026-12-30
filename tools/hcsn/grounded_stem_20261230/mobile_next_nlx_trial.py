"""New blind stage A, reusing the frozen UI, safety binding and disk transaction."""
import argparse
from pathlib import Path
import json
import sys
import tempfile
import time
from mobile_next_runtime import check,offline,deps,compile_ui,HERE
from mobile_next_model import canonical,digest
from mobile_next_nl_trial import Worker,CONTROL,MODES,one,stock,seal as old_seal
from mobile_next_nlx_field import Linguistic
from mobile_next_nlx_test import examples

SEED=437249


def seal():
    check(old_seal()=='a47aae19a15cc5193c72cdb4bd72ef59264c2e480bfe4e4c14a3d45eaa9fb508','base package')
    raw=(HERE/'mobile_next_nlx_frozen.sha256').read_bytes()
    for line in raw.decode().splitlines():
        h,key=line.split('  ')
        check(key.startswith('mobile_next_nlx_') and Path(key).name==key and
              digest((HERE/key).read_bytes())==h,'changed experiment')
    return digest(raw)


def run(src,dependencies,questions,dev=False):
    offline()
    lock=seal() if not dev else None
    examples()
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
    return dict(schema='hepta.android34.language.v2',seed=seed,dev=dev,lock=lock,model=info,errors=errors,
                questions=digest(canonical(questions)),roles=[dict(w.count) for w in workers],plans=results,
                elapsed=round(time.monotonic()-begin,2),external_devices=0,production=False)


LANGUAGE_SHA='a2c678427781c4b3c1c3c95cce25c3011ea20048e970a2d7daf35b37d382e5be'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('deps',type=Path)
    p.add_argument('questions',type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.src,args.deps,json.loads(args.questions.read_bytes())),
                     sort_keys=True,separators=(',',':'),allow_nan=False))
