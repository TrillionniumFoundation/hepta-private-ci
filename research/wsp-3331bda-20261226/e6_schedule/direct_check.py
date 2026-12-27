"""Replay conditional direct receipts with all auxiliary gradient methods disabled."""
from task import sys,json,HERE,worlds,tag,serial,orbit,digest,Counter,CTX,codec,context
from ahead import prepare
from audit import source
import scipy.optimize
import native
from unittest.mock import patch


def unavailable(*args,**kwargs):
    raise AssertionError('a gradient or simulation scoring path was requested')


def main():
    report=source()
    seeds=worlds.sample(report['seed'],report['n'],'schedule-compiler')
    out={}
    decode=codec.decode
    def public(raw):
        d=decode(raw)
        if 'nominal_raw' in d:
            raise AssertionError('evaluation parameters unavailable')
        return d
    with (patch.object(CTX,'Oracle',unavailable),patch.object(codec,'decode',public),
          patch.object(context,'load_independent',unavailable),
          patch.object(native,'minimize',unavailable),
          patch.object(scipy.optimize,'minimize',unavailable)):
        for name,stress in [('iid',False),('stress',True)]:
            trees=[]
            c=Counter()
            for j,row in enumerate(seeds):
                p=next(orbit(row,stress))
                schedule,batch=prepare(p)
                assert schedule.receipt==tag(serial(batch))
                c[schedule.fallback]+=1
                c['possible_actors']+=len(batch)
                trees.append(serial(batch))
            h=tag(trees)
            assert h==report['plans'][name]['direct']
            out[name]=dict(counts=dict(c),plans=h)
            print(name,c,file=sys.stderr,flush=True)
    return dict(source={k:digest(HERE/k) for k in ('result.json','direct_check.py','ahead.py','audit.py')},
                results=out)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))
