"""Hand-known signed-event boundaries, without any recorded world or model."""
from collections import Counter
import copy
from fractions import Fraction as F
import verify_distribution as vd


def rational(n, d=1):
    return {'numerator':str(n),'denominator':str(d)}


def fixture():
    rows=[]
    for world in vd.WORLDS:
        for word,terms in ((0,[(-1,3,1,4),(1,3,3,4)]),
                           (5,[(-1,3,-1,4),(0,1,1,1),(1,3,-3,4)]),
                           (vd.MAXIMUM+1,[(0,1,-1,1)])):
            rows.append({'kind':'endpoint','world':world,'parameter_word':word,
                         'parameter_word_hex':f'{word:016x}','term_count':len(terms)})
            for reward,calls,n,d in terms:
                rows.append({'kind':'delta','world':world,'parameter_word':word,
                             'reward':rational(reward),'calls':calls,'mass_change':rational(n,d)})
    return rows


def run():
    calls=returns=refusals=0
    observations=[]
    def accept(label, rows, word, expected):
        nonlocal calls,returns
        calls+=1;counts=Counter();got=vd.world_event_pmfs(iter(rows),word,counts);returns+=1
        assert list(got)==list(vd.WORLDS) and all(p==expected for p in got.values())
        observations.append({'case':label,'returned':True,'worlds':len(got),'counts':dict(counts)})
    def refuse(label, rows, word):
        nonlocal calls,refusals
        calls+=1;counts=Counter()
        try:vd.world_event_pmfs(iter(rows),word,counts)
        except ValueError as exc:
            refusals+=1;observations.append({'case':label,'refused':True,'error':str(exc),'counts':dict(counts)})
        else:raise AssertionError('Expected refusal: '+label)
    original=fixture()
    for word in (0,4):accept('before endpoint '+str(word),original,word,{(F(-1),3):F(1,4),(F(1),3):F(3,4)})
    for word in (5,vd.MAXIMUM):accept('at or beyond endpoint '+str(word),original,word,{(F(),1):F(1)})
    refuse('empty event stream',[],0)
    refuse('boolean parameter',original,True)
    refuse('past finite parameter domain',original,vd.MAXIMUM+1)
    refuse('missing final delta',original[:-1],5)
    broken=copy.deepcopy(original);broken[0]['term_count']=3;refuse('incorrect declared term count',broken,5)
    broken=copy.deepcopy(original);broken[1],broken[2]=broken[2],broken[1];refuse('wrong atom order',broken,5)
    broken=copy.deepcopy(original);broken[1]['mass_change']=rational(1,2);refuse('nonunit initial event mass',broken,5)
    broken=[r for r in original if r['world']!='0064'];refuse('missing interior world',broken,5)
    assert (calls,returns,refusals)==(12,4,8)
    return {'schema':'hepta.selected-actor-distribution.hand-wire.v1','passed':True,
            'top_level_calls':calls,'returns':returns,'expected_refusals':refusals,
            'observations':observations,'actual_worlds_read':0,'new_root_forward_calls':0,
            'new_model_calls':0,'new_TEST_queries':0}
