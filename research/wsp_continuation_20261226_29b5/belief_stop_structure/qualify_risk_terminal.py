"""Small exact checks against independently accumulated tail mass."""
from fractions import Fraction as F
from pathlib import Path
import argparse,json,time
from risk_terminal_reference import terminal_scores,interval_relative_scores


def cvar_loss(payoff,alpha=F(1,20)):
    assert sum(payoff.values(),F())==1
    left=alpha;total=F()
    for reward,mass in sorted(payoff.items()):
        used=min(left,mass);total-=reward*used;left-=used
        if left==0:break
    assert left==0
    return total/alpha


def pmfs(p,c):
    return {0:{-c:F(1)},4:{1-c:1-p,-1-c:p},5:{1-c:p,-1-c:1-p}}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();assert not args.output.exists()
    start=time.process_time();cases=[];decompositions=0;interval_cases=0
    for p in (F(),F(1,8),F(3,8),F(1,2),F(3,5),F(5,8),F(19,20),F(1)):
        for c in (F(),F(3,16)):
            laws=pmfs(p,c);direct={}
            for action,law in laws.items():
                mean=sum((r*v for r,v in law.items()),F())
                direct[action]=mean-F(1,4)*cvar_loss(law)-F(1,100)
            dual={a:None for a in (0,4,5)}
            for eta in (c-2,c-1,c,c+1,c+2):
                scores=terminal_scores(p,c,eta)
                assert scores['submit0']-scores['stop']==scores['relative_submit0']
                assert scores['submit1']-scores['stop']==scores['relative_submit1']
                assert scores['common_offset']==-F(5,2)*max(F(),1-abs(c-eta))
                assert scores['common_offset']<=0
                decompositions+=1
                for action,name in ((0,'stop'),(4,'submit0'),(5,'submit1')):
                    val=scores[name]-F(1,4)*eta-F(1,100)
                    dual[action]=val if dual[action] is None else max(dual[action],val)
            assert direct==dual
            best=min(direct,key=lambda a:(-direct[a],a))
            cases.append({'p':str(p),'fee':str(c),'J':{str(a):str(v) for a,v in direct.items()},'best_terminal_action':best})
    for low,high in ((F(),F(1)),(F(2,5),F(3,5)),(F(7,8),F(1))):
        for eta in (F(-1),F(),F(1)):
            v=interval_relative_scores(low,high,F(),eta)
            for a,key in ((4,'relative_submit0'),(5,'relative_submit1')):
                observations=[terminal_scores(p,F(),eta)[key] for p in (low,(low+high)/2,high)]
                assert v['submit0' if a==4 else 'submit1']==min(observations)
            interval_cases+=1
    example=next(c for c in cases if c['p']=='3/5' and c['fee']=='0')
    assert example['J']['0']=='-1/100' and example['J']['5']=='-3/50' and example['best_terminal_action']==0
    result={'schema':'hepta.wsp.risk-terminal-exact-reference.v1','status':'passed',
            'exact_terminal_population_cases':len(cases),'fixed_eta_decomposition_cases':decompositions,
            'probability_interval_endpoint_cases':interval_cases,'cases':cases,
            'one_decision_example':example,'new_model_calls':0,'new_worlds':0,'training_steps':0,
            'quality_adoption':False,'internal_CPU_seconds':time.process_time()-start,
            'scope':'Exact finite arithmetic examples and terminal fixed-eta formula; no actual policy performance or calibrated intervals.'}
    args.output.mkdir(parents=True);(args.output/'RESULT.public.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='cases'},sort_keys=True))


if __name__=='__main__':main()
