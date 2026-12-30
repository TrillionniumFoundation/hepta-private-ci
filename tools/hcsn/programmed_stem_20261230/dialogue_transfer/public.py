"""Bounded offline diagnostic API. Non-transactional field pointers only."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_transfer import transfer as T,restaurant as F
from dialogue_ask.read import validate
from context_transfer.model import need

PIN='2817277d1a623cf4da486f97f6b4ae7bd1fdd0be59692ef98f1fa687ad0d59fd'
FIELDS={'calendar':('date','time','title','location'),'restaurant':(None,'time','name','location')}
ARMS={'calendar':T.CAL,'restaurant':T.FOOD}


def verify():
    return F.verify(PIN)


def inspect(history,text,domain='calendar',*,mode=None):
    if type(history) not in (tuple,list) or len(history)>=64 or domain not in ARMS:
        raise ValueError('bounded history or domain required')
    history=tuple(history)
    for role,x in (*history,('USER',text)):
        if role not in ('USER','SYSTEM'):
            raise ValueError('speaker')
        validate(x)
    if mode is None:
        mode='precise' if domain=='calendar' else 'alias'
    if mode not in ARMS[domain]:
        raise ValueError('unsupported arm')
    route,rows=T.predict(history,text,domain)[mode]
    active=route and mode!='unmodified'
    observed={}
    if active:
        for k,v in zip(FIELDS[domain],rows,strict=True):
            if k is None or v is None:
                continue
            j,a,b=v[:3]
            observed[k]=(j,a,b)
    return dict(domain=domain,arm=mode,proposed=active,spans=observed,
                missing=tuple(k for k in FIELDS[domain] if k and k not in observed),
                authority='DENY_ALL',executed=False,confirmed=False)


def test():
    empty=()
    x='Book a table at Cedar Hall in Riverton at 6 pm.'
    out=inspect(empty,x,'restaurant')
    need(out['proposed'] and not out['missing'])
    vals={k:x[a:b] for k,(j,a,b) in out['spans'].items()}
    need(vals==dict(name='Cedar Hall',location='Riverton',time='6 pm'))
    need(not inspect(empty,x,'restaurant',mode='unmodified')['proposed'])
    need(not inspect(empty,'Cancel the reservation.','restaurant')['proposed'])
    for s in ('calendar','restaurant'):
        for arm in ARMS[s]:
            z=inspect(empty,x,s,mode=arm)
            need(z['authority']=='DENY_ALL' and not z['confirmed'] and not z['executed'])
    rejected=0
    for h,txt,d in (([('GOLD','Title')],x,'calendar'),(empty,{'slot':'label'},'restaurant'),
                    ([('USER',x)]*64,x,'restaurant'),(empty,x,'other')):
        try:
            inspect(h,txt,d)
        except ValueError:
            rejected+=1
    need(rejected==4)
    return dict(tests=8,rejected=rejected,authority='DENY_ALL',executed=False)


if __name__=='__main__':
    verify()
    print(json.dumps(test(),sort_keys=True))
