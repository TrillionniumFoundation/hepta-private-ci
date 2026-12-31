"""Run inside a fresh private workspace with an intact R2Q copy and frozen outputs."""
from pathlib import Path
import sys,os,argparse,copy
HERE=Path(__file__).resolve().parent
def main():
    p=argparse.ArgumentParser()
    p.add_argument('step',choices=['bounds','derive','replay','score','office','stability','fetch','plan','predict','judge','enroll','scope','scope-office','return','veto','bridge-office'])
    for key in ('data','source','dest','sheet','legacy','clock','direct','tools','deps'):
        p.add_argument('--'+key,type=Path,required=True)
    for key in ('pack','calc','corpus'):p.add_argument('--'+key,type=Path)
    for key in ('seal','dev-seal','train-seal','dev-pin','train-pin'):p.add_argument('--'+key)
    p.add_argument('--split',choices=['train','dev'],default='train')
    a=p.parse_args()
    os.umask(0o077)
    if a.step=='fetch':
        sys.path.insert(0,str(HERE))
        from r3q_spider_fetch import fetch
        print(fetch(a.corpus)['sha256'])
        return
    sys.path[:0]=[str(z.resolve())for z in (HERE,a.legacy,a.sheet,a.direct,a.clock,a.tools)]
    from r3q_audit import analyze
    from r3q_replay import replay,score
    from r3q_facets import derive
    from sheet_split import check,sha
    tr=copy.copy(a);dev=copy.copy(a)
    for v,name in ((tr,'train'),(dev,'dev')):
        v.split=name;v.out=v.source/name
        v.pin=getattr(a,name+'_pin')
    t=tr if a.split=='train'else dev
    if a.step=='bounds':
        a.dest.mkdir(mode=0o700)
        analyze(tr);analyze(dev)
    elif a.step=='derive':derive(tr,dev)
    elif a.step=='replay':replay(t)
    elif a.step=='score':score(t,a.seal)
    elif a.step in ('office','scope-office','bridge-office'):
        sys.path.append(str(a.calc.resolve()))
        from r3q_calc import office
        import rq_xcalc,calc_local
        for m,expect in [(rq_xcalc,'20b1c4bb564b4654416cd6f9f61f29577ad7c3512d3a691b1202427dd106a0b9'),
           (calc_local,'d9114867bfab337de38748ee2ccb60c88115421f408cc57d30be048f1dae7327')]:
            check(sha(Path(m.__file__).read_bytes())==expect,'Calc scripts')
        if a.step=='office':office(t,a.seal)
        elif a.step=='bridge-office':
            from r3q_bridge_calc import replay as run_bridge
            run_bridge(tr,a.train_seal,dev,a.dev_seal,a.seal)
        else:
            from r3q_spider_calc import replay as run_calc
            run_calc(a,a.seal)
    elif a.step=='veto':
        from r3q_veto import inspect
        inspect(tr,a.train_seal,dev,a.dev_seal,a.seal)
    elif a.step=='return':
        from r3q_return import inspect
        inspect(t,a.seal)
    elif a.step=='enroll':
        from r3q_anchor import inspect
        inspect(t,a.seal)
    elif a.step=='scope':
        from r3q_spider_scope import inspect
        inspect(a,a.seal)
    elif a.step=='stability':
        from r3q_sanity import smoke
        from r3q_holdout import inspect
        smoke(tr);inspect(tr,a.train_seal,dev,a.dev_seal)
    elif a.step in ('plan','predict'):
        from r3q_spider_main import plan,predict
        if a.step=='plan':plan(a)
        else:predict(a,a.seal)
    elif a.step=='judge':
        from r3q_spider_judge import judge
        judge(a,a.seal)
if __name__=='__main__':main()
