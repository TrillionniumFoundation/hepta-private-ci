"""Presealed exact-rational simultaneous population bounds for the new batch."""
from fractions import Fraction as F
import math

COUNT=128
DOMAINS=('iid','ood')
LABELS=('safe_q79','fista','adam')
CONTRASTS=(('safe_q79','original'),('fista','original'),('adam','original'),('safe_q79','fista'),('safe_q79','adam'))
CAP={'iid':F(616,1000),'ood':F(1201,1000)}
ROOT=F(153093109,10**9)


def band(lo,hi):
    assert lo<=hi
    return {'lo':str(lo),'hi':str(hi),'display':[float(lo),float(hi)]}


def constants(known_count):
    exp_lower=sum(F(6**k,math.factorial(k)) for k in range(20))
    assert exp_lower>400 and ROOT**2>F(6,256)
    assert 2*len(CONTRASTS)==10
    lost=512*COUNT*(F(1,3*48**6-known_count-COUNT+1)+F(1,3*72**6-known_count-COUNT+1))
    return {'familywise_alpha':'1/20','simultaneous_intervals':10,'n_per_domain':COUNT,
            'log_argument':400,'log_upper':6,'exp6_lower':str(exp_lower),
            'sqrt_upper':str(ROOT),'conditional_lost_history_collision_upper':str(lost),
            'collision_upper_display':float(lost),'all_missing_history_excluded':False}


def summarize(worlds,known_count):
    assert len(worlds)==256
    expected={(d,i) for d in DOMAINS for i in range(COUNT)}
    mapped={(w['domain'],w['ordinal']):w for w in worlds};assert set(mapped)==expected and len(mapped)==len(worlds)
    out={'constants':constants(known_count),'estimand':'uniform declared public marginal after the fixed known-history exclusion',
         'domains':{},'candidate_selection':False}
    for domain in DOMAINS:
        rows=[mapped[(domain,i)] for i in range(COUNT)];D=2+CAP[domain];radius=2*D*ROOT;contrasts=[]
        for a,b in CONTRASTS:
            pairs=[]
            for row in rows:
                x=row['models'][a]['independent_gain'];y={'lo':'0','hi':'0'} if b=='original' else row['models'][b]['independent_gain']
                low,high=F(x['lo'])-F(y['hi']),F(x['hi'])-F(y['lo'])
                assert low<=D and high>=-D
                pairs.append((low,high))
            low=sum((v[0] for v in pairs),F())/COUNT;high=sum((v[1] for v in pairs),F())/COUNT
            ci=band(max(-D,low-radius),min(D,high+radius))
            contrasts.append({'candidate':a,'baseline':b,'finite_mean_gain':band(low,high),
                'simultaneous_95_percent_population_interval':ci,'half_width_exact':str(radius),
                'positive_roots':sum(l>0 for l,h in pairs),'negative_roots':sum(h<0 for l,h in pairs),
                'zero_roots':sum(l==h==0 for l,h in pairs),'positive_population_gain_certified':F(ci['lo'])>0})
        out['domains'][domain]={'n':COUNT,'contrasts':contrasts,'models':{m:{
            'changed_actions':sum(w['models'][m]['changed_actions'] for w in rows),
            'negative_states':sum(w['models'][m]['negative_states'] for w in rows),
            'unresolved_states':sum(w['models'][m]['unresolved_states'] for w in rows),
            'all_state_retention':all(w['models'][m]['all_state_retention'] for w in rows)} for m in LABELS}}
    return out
