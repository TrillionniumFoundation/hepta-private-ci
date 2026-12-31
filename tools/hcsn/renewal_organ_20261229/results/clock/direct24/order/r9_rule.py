"""Law mixture certificates and a certified installation region. All units are ppb."""
from pathlib import Path
import json,sys
from functools import lru_cache
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r9_shift import f,source,LOCK,sha,need
from r9_recover import m,PPM
PANEL='83d6be169ef29a9c3167dfed106a1f8fd426f449a57c4963227c16ca64ca9e19'
S=m.S
def shift():
    blob=(HERE/'r9_shift.json').read_bytes()
    need(sha(blob)==PANEL,'fixed post-lock panel')
    return json.loads(blob)['results']
@lru_cache(1)
def design():return source()['results']
def score(row):
    p=row['perturbed']
    return p['net_lower'],p['old_floor']-1000*p['damage_ceiling']
def worst(rows):
    return [min(x[i] for x in rows)for i in (0,1)]
def ceiling(base,side,minimum=0):
    # Strict inequality, e in parts per billion of whole episodes.
    g=base[0]-minimum
    d=base[1]
    need(g>0 and d>0,'base')
    def cap(x,y):
        if y>0:return S
        return (S*x-1)//(x-y)
    a=cap(g,side[0]-minimum)
    b=cap(d,side[1])
    e=min(a,b)
    def valid(z):
        return ((S-z)*g+z*(side[0]-minimum)>0 and (S-z)*d+z*side[1]>0)
    need(valid(e)and (e==S or not valid(e+1)),'budget boundary')
    return dict(gain=a,damage=b,both=e)
def mixture():
    q=design()
    main=worst([score(x['predecessor'])for x in q.values()])
    extra=shift()
    side=worst([score(x['vs_r8'])for x in extra])
    unknown=[-S,-999*S]
    code=lambda z:dict(floors=z,positive=ceiling(main,z),above_one_ppm=ceiling(main,z,1000))
    return dict(design=main,any=code(unknown),panel=code(side),
         panel_by_law={x['law'][0]:code(score(x['vs_r8']))for x in extra})
@lru_cache(None)
def trial(i,k,ppm):
    name,n,p,h,sw=law=f.TRIALS[i]
    z=design()[name][k]
    q=m.evaluate(z,law,ppm)
    cap=100 if k=='original'else 1000
    floor=50000000 if cap==100 and name in ('static','long')else 0
    return dict(net=q['net'],risk=q['conditional'],orders=q['orders'],
        ok=q['net']>floor and q['old']>cap*q['damage'])
def region():
    def search(keys):
        def all_pass(k):
            return all(trial(i,tag,k)['ok']for i,tag in keys)
        lo=PPM;hi=500
        need(all_pass(lo),'lower')
        while hi>lo+1:
            mid=(hi+lo)//2
            if all_pass(mid):lo=mid
            else:hi=mid
        rows={f.TRIALS[i][0]+'/'+tag:trial(i,tag,lo)for i,tag in keys}
        failed=[f.TRIALS[i][0]+'/'+tag for i,tag in keys if not trial(i,tag,hi)['ok']]
        return dict(certified_ppm=lo,miss_at_next=failed,terms=rows)
    a=[(i,'original')for i in range(6)]
    b=a+[(i,tag)for i in range(6)for tag in ('predecessor','vs_r6')]
    t=b+[(i,'predecessor')for i in range(6,16)]
    return dict(original_six=search(a),triple_six=search(b),plus_previous_all=search(t))
def live_choice(mode,eps_ppb,*,require_one=False):
    # This screen is only relative to R8 and is valid for the locked 150 ppm.
    need(type(eps_ppb)is int and 0<=eps_ppb<=S and mode in ('any','panel'),'episode mix')
    item=mixture()[mode]
    return eps_ppb<=item['above_one_ppm'if require_one else 'positive']['both']
def main():
    budget=mixture()
    for mode in ('any','panel'):
        e=budget[mode]['positive']['both']
        need(live_choice(mode,e)and not live_choice(mode,e+1),'switch')
    return dict(source=LOCK,post=PANEL,ppm=PPM,mixture=budget,radii=region())
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
