"""Replay the fixed anonymized audit with only Python standard library."""
from pathlib import Path
import hashlib,json,sys
from fractions import Fraction as F
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from speech_policy import check,COST,QUERY,TICKS,NAMES,worst_extra
from speech_guard import passage,adverse,drift_gate
import speech_checks,speech_reserve
from speech_guard import select_fixed,fixed_cap

FILES={'speech_original.json':'373ea073b2fbaab71131e45164dcaee3194ecab6a13de0e1352842503cf8bf62',
       'speech_route.json':'2967a8a1f618c8d78d48c2592aaed284b093d4e0c5486cc32d4b87f17bacb0aa',
       'speech_anonymous.json':'e3ffa577f1bef85c095b6267accbfeec26e374c0d0bee7e963de9a0c013c910c'}

def read(name):
    b=(ROOT/name).read_bytes()
    check(hashlib.sha256(b).hexdigest()==FILES[name],name)
    return json.loads(b)

def pressure(c,G):
    q=c['signed']
    out={}
    for tag,v in q.items():
        a,b=map(int,tag.split('_'))
        num,den=v['item_sum'],v['item_abs']
        z=v['equal_sum_q']; y=v['equal_abs_q']
        check(abs(num)<=den and 0<=y[0]<=y[1] and
              z[1]-z[0] in (0,1) and y[1]-y[0] in (0,1),'moment envelope')
        out[tag]=dict(item_radius=F(num,den) if num>0 else None,
                      equal_radius_lower=F(z[0],y[1]) if z[0]>0 else None,
                      equal_item_mean=[F(u,10**7*G*TICKS) for u in z],
                      gate_rho_tenth=drift_gate(c,a,b,F(1,10)))
    return out

def partition(full,original,fresh):
    n=full['n'];g=full['groups']
    check(n==sum(original['class_counts']) and g==original['speakers'],'exposure')
    parent=fresh['origin']['correct']
    check(parent==original['scores']['negative1']['correct'],'frozen origin')
    for key,row in fresh.items():
        check(row['correct']==parent+row['wins']-row['losses'] and
              row['utility']==row['wins']-2*row['losses'] and
              row['changes']>=row['wins']+row['losses'] and
              sum(row[x] for x in ('better','worse','tied'))==g,'published summary')
    raw={}
    for key,label in [('A','ordered_4'),('P','pair_4'),('W','winner_4')]:
        row=fresh[label];w,l,d=[row[k] for k in ('wins','losses','changes')]
        z=100*(w-2*l)-n
        check(full['total'][key]==[w,l,0,z] and full['total']['ask'+key]==[w,0,d,100*w-n-10*d],
              'matching observed arm')
        raw[key]=dict(arm_net_hundredths=z,arm_cost_limit=F(w-2*l,n),
                      verified_bit_price_ceiling=F(100*w-n,100*d),
                      price_for_verification_to_beat_raw=F(2*l,d),
                      no_feedback_worst_hundredths=-200*d-n,
                      dispatch_after_pricing_two_hundredths=z-n,
                      errors=adverse(n,d,w,l),
                      feedback=passage(n,d,w))
        a=raw[key]
        for goal,hit in a['feedback']['first'].items():
            ext=speech_reserve.evaluate(n,d,w,hit['cap'])
            check(ext['p']==hit['p'],'preserve passage probability')
            hit['reserve']=ext
            hit['fixed_equal_cap']=fixed_cap(n,d,w,hit['cap'])
    for key,(w,l,t,value) in full['total'].items():
        check(value==100*(w-2*l)-COST[key]*n-QUERY*t,'billing')
    check(sum(full['union_sizes'])==sum(full['menu_sizes'])==n,'support')
    check(full['menu_sizes'][2]==0 and full['menu_sizes'][1]==fresh['ordered_4']['changes'],
          'P adds no alternative to A')
    check(full['union_sizes'][3]==0 and full['total']['APW'][0]==full['all_gains'] and
          full['total']['APW'][2]==sum(i*u for i,u in enumerate(full['union_sizes']))-full['first_multi_win'],
          'multi-response')
    check(full['ceilings']['raw']['items_hundredths']==99*full['all_gains'],'oracle')
    cc=full['comparisons']; table={}
    for (i,j),zmin in worst_extra().items():
        key=i+'-'+j
        c=cc[key]
        check(c['min_external_hundredths']==zmin and sum(c['paid_group_counts'])==g,
              'external patterns and group signs')
        check(c['signed']['0_0']['item_sum']==100000*(full['total'][i][-1]-full['total'][j][-1]),
              'total contrast')
        table[key]=pressure(c,g)
    return dict(n=n,groups=g,weight_effective_count=F(n*n,full['size_square_sum']),
                verification=raw,shifts=table,
                best_global_gross=max(r['utility'] for r in fresh.values()),
                best_global_with_common_fee=max(0,max(100*r['utility']-n for r in fresh.values())),
                best_correct=max(r['correct'] for r in fresh.values()),
                maximum_correct_with_25_frozen_labels=parent+full['pool_win'],
                maximum_correct_with_four_frozen_labels=parent+full['all_gains'],
                unknown_population='DENY_UNSUPPORTED',live_actions=0)

def main():
    initial=read('speech_original.json');routes=read('speech_route.json');data=read('speech_anonymous.json')
    check(routes['pin']==data['pin'] and data['cost']==COST and
          data['bit_hundredths']==QUERY and data['ticks']==TICKS,'interface')
    selection=dict(unsupported=select_fixed(data),unpriced=select_fixed(data,known_pressure=True),
                   choices={name:select_fixed(data,F(price,1000),feedback=ask,known_pressure=True)
                            for name,price,ask in [('raw',0,False),('ask',0,True),
                                                 ('ask_plus_10',10,True),('ask_plus_20',20,True)]})
    return dict(selection=selection,full=partition(data['full'],initial['official'],routes['full']),
                unique=partition(data['unique'],initial['unique'],routes['unique']),
                independent_checks=speech_checks.run(),reserve_check=speech_reserve.audit(),new_population_count=0,actual_feedback_queries=0)

if __name__=='__main__':
    print(json.dumps(main(),default=str,sort_keys=True,indent=1))
