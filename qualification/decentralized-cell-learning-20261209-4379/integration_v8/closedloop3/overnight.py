"""Retrospective benchmark audit. Reuse the frozen parent policy family without writing it."""
from collections import Counter
from datetime import date,timedelta
from hashlib import sha256
import sys,json
from world import D,load,require,canonical,PATCH_SHA256,OLD,NEW,PINS
from reference import Relational

T=D.parent/'teacher'
TEACHER={
    'traces.py':'4441c76f5933a01fc2139bfcc3c362ecee4747e6d52c107498a8adb7dbf5ab32',
    'learner.py':'20a65ef9440d0efb6f2115bef2425eefe9378e8f50e5a7db05faef5e62632745',
    'flight.py':'ec8487c89dd77b89902c93472e779d0dae763e4a69f3129efd8294603dd7e614',
    'flight_test.py':'cfe3d5d735cc15d83d42d2dcab134b8e1ec48999f377fa94f072231a07ecfceb',
    'flight_plan.json':'92f2529210e7f0fbdf2934990413dd391c7314cdeb0fd9ab43070f77ea444f12',
    'policy_plan.json':'4c767e8f95faa9e760ff45929e23c45a527969e81f92dedde8dda6c45792425c',
    'flight_dev.json':'62ad385674bddbd5075d1744faf2ffd216438ed3dd37547e3bdd436de09e1588',
    'flight_result.json':'4d20873350c2b16145ba2973de5c0c01ba7b6a462f82eb8fbbfb05d588241c36'}
for k,v in TEACHER.items():require(sha256((T/k).read_bytes()).hexdigest()==v,'upstream '+k)
sys.path.insert(0,str(T))
import flight_test as ft
sys.path.pop(0)
require(ft.D==T,'teacher module path')

def from_table(ref,r):
    """Independent date-indexed enumeration of all direct and connecting economy offers."""
    p,q,d=r
    direct={(code,):(cap['economy'],fare['economy'])
            for code,_,_,cap,fare in ref.edges.get((p,q,d),[])}
    conn={}
    for mid in ref.next[p]:
        for n1,_,land,c1,f1 in ref.edges.get((p,mid,d),[]):
            day=(date.fromisoformat(d)+timedelta(days=int('+1' in land))).isoformat()
            for n2,take,_,c2,f2 in ref.edges.get((mid,q,day),[]):
                if land<=take:
                    conn[n1,n2]=(min(c1['economy'],c2['economy']),f1['economy']+f2['economy'])
    return direct,conn

def from_tool(method,inv,r):
    rows=json.loads(method(inv,*r))
    allrows={}
    for row in rows:
        legs=row if type(row)==list else [row]
        names=tuple(v['flight_number'] for v in legs)
        allrows[names]=(min(v['available_seats']['economy'] for v in legs),
                        sum(v['prices']['economy'] for v in legs))
    require(len(allrows)==len(rows),'duplicated legs')
    return allrows,rows

def cheapest(rows):
    prices=[p for n,p in rows.values() if n>0]
    return (min(prices,default=None),len(prices))

def panel():
    data,s,methods=load()
    ref=Relational(data)
    inv={'flights':data['flights']}
    city=sorted({x['origin'] for x in data['flights'].values()})
    x,y={},{}
    stats={}
    for part in ('fit','fit_future','dev','dev_future','test','test_future'):
        x[part]={}
        y[part]={}
        c=Counter()
        for r in ft.orders(city,part):
            d,_=from_tool(methods['D'],inv,r)
            raw,rows=from_tool(methods['C'],inv,r)
            corrected,alt=from_tool(methods['K'],inv,r)
            require((d,corrected)==from_table(ref,r),'date-indexed answer mismatch')
            require(raw.keys()==corrected.keys(),'availability support changed')
            for pair,fixed in zip(rows,alt):
                a,b=pair
                xx,yy=fixed
                night=a['date']!=b['date']
                require(a==xx and b['date']==yy['date'] and b['flight_number']==yy['flight_number'],
                        'changed route')
                require(night or b==yy,'unexpected non-overnight change')
                c.update(connection_rows=1,overnight_rows=int(night),
                         second_leg_record_changed=int(b!=yy),
                         second_economy_price_changed=int(b['prices']['economy']!=yy['prices']['economy']),
                         second_economy_seats_changed=int(b['available_seats']['economy']!=yy['available_seats']['economy']))
            direct=cheapest(d)
            p=cheapest(raw)
            q=cheapest(corrected)
            x[part][r]=[direct,p]
            y[part][r]=[direct,q]
            def minimum(a,b):
                return min((v[0] for v in (a,b) if v[0] is not None),default=None)
            c.update(queries=1,
                     changed_any_offer=int(raw!=corrected),
                     changed_connection_min=int(p[0]!=q[0]),
                     changed_connection_count=int(p[1]!=q[1]),
                     changed_connection_presence=int((p[0] is None)!=(q[0] is None)),
                     changed_overall_min=int(minimum(direct,p)!=minimum(direct,q)),
                     changed_direct_wins_ties_flag=int(ft.win(direct,p)!=ft.win(direct,q)),
                     changed_best_presence=int((minimum(direct,p) is None)!=(minimum(direct,q) is None)),
                     price_delta_when_both_exist=int(p[0] is not None and q[0] is not None and p[0]!=q[0]),
                     corrected_join_mismatch=0)
        stats[part]=dict(c)
    total=Counter()
    for z in stats.values():total.update(z)
    require(total['queries']==5320,'population')
    return x,y,dict(total=dict(total),splits=stats)

def replay(rows,old):
    train=list(rows['fit'].items())
    models=ft.build(train)
    chosen=old['selection']
    arms=list(old['panels']['test'])
    out={}
    for group in ['test','fit_future']:
        cache={k:({},Counter()) for k in arms}
        if group=='fit_future':
            for k,(mem,h) in cache.items():
                if not k.startswith(('share','warm')):continue
                for r,(a,b) in train:
                    if k=='warm_first_only':
                        mem[r[:2]]=int(a[0] is None)
                    elif ft.win(a,b) or ft.win(b,a):
                        mem[r[:2]]=int(not ft.win(a,b))
                    h[r[:2]]+=1
        seq=('test','test_future') if group=='test' else ('fit_future',)
        for part in seq:
            stream=sorted(rows[part],key=lambda r:(r[2],r[0],r[1]))
            out[part]={}
            def invoke(kind,r):
                return rows[part][r][kind]
            for arm in arms:
                logs=ft.deploy(stream,invoke,arm,models,*cache[arm])
                report=ft.report(logs,rows[part])
                out[part][arm]={k:v for k,v in report.items() if k!='by'}
    require(set(chosen.values())<=set(arms),'selection')
    return out

def audit():
    old=json.loads((T/'flight_result.json').read_text())
    x,y,detail=panel()
    original=replay(x,old)
    corrected=replay(y,old)
    for part,arms in original.items():
        for arm,s in arms.items():
            require(all(v==old['panels'][part][arm][k] for k,v in s.items()),'original replay')
    return dict(source_blob=PINS['airline/tools/search_onestop_flight.py'],patched_sha256=PATCH_SHA256,
                old_line=OLD.decode(),new_line=NEW.decode(),panel=detail,
                selection=old['selection'],original_exact_replay=True,
                original=original,corrected_refit=corrected)

if __name__=='__main__':
    result=audit()
    print(result['panel']['total'])
    for part,panel0 in result['original'].items():
        print(part,[(k,v['hits'],result['corrected_refit'][part][k]['hits']) for k,v in panel0.items()])
    (D/'OVERNIGHT.json').write_text(json.dumps(result,indent=1,sort_keys=True)+'\n')
