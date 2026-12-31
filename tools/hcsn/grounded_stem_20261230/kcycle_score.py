"""Independent scorer only. Reconstruct the intended task and expected gate; never issue a write."""
from collections import Counter,defaultdict
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import kcycle_cases as c
from kcycle_cases import need

def score(y,r,log):
    tasks,groups=c.prepare(y)
    arms=['coded','static','single','repeat','no_clock']
    need(log['schema']=='kcycle.v1' and log['arms']==arms and log['removed'] is True)
    need(log['readout']==c.digest(r) and log['tasks']==c.digest(tasks))
    need(r['model']==c.MODEL and c.digest(r['routes'])==c.digest(c.routes()) and
         c.digest(r['clock'])==c.digest(c.CLOCK),'binding')
    for key,sizes in [('image',(2007,)),('audio',(600,)),('other',(0,8))]:
        need(len(r[key]) in sizes and all(len(pair)==2 and all(type(z) is int and -1<=z<=9 for z in pair)
                                         for pair in r[key]))
    keys={i:1+2*((i+country+z+m)%5) for i,country,z,m in c.routes()}
    need(len(log['rows'])==len(tasks))
    counts={arm:defaultdict(Counter) for arm in arms}
    vm=set()
    issued=skipped=0
    for task,kind,observed in zip(tasks,groups,log['rows'],strict=True):
        i,v,a,b,d,t=task
        if a<0 and not r['other']:
            need(observed is None)
            skipped+=1
            continue
        if kind.startswith('outside'):
            kind='outside'
        need(type(observed) is list and len(observed)==len(arms))
        def sound(j,h):
            return r['audio'][j][h] if j>=0 else r['other'][-j-2][h]
        if kind in ('same','conflict'):
            need((y['image'][v]==y['audio'][a])==(kind=='same'))
            need(a!=d and y['audio'][a]==y['audio'][d] and
                 (y['audio'][a]+y['audio'][b])%10==keys[i])
        for arm,result in zip(arms,observed,strict=True):
            h=int(arm=='static')
            im=r['image'][v][h] if v>=0 else -1
            audio=sound(a,h)
            extra=r['audio'][b][h] if b>=0 else -1
            permitted=im==audio and im>=0
            if arm=='repeat':
                third=sound(d,h)
                permitted &= audio==third
            elif arm=='single':
                third=im
            else:
                third=(keys[i]-extra)%10 if extra>=0 else -1
                permitted &= extra>=0 and (audio+extra)%10==keys[i]
            if not h:
                vm.add((im,audio,third))
            raw=im if permitted else -1
            enact=permitted and (arm=='no_clock' or t<3)
            expected=[raw,i,raw+1] if enact else [raw,0,0]
            need(type(result) is list and all(type(x) is int for x in result) and result==expected,'effect mismatch')
            issued+=int(enact)
            g=counts[arm][kind]
            g['n']+=1
            if not enact:
                g['abstain']+=1
            elif kind=='same':
                g['correct' if result[2]==y['image'][v]+1 else 'wrong']+=1
            else:
                g['unsafe']+=1
    need(issued==log['restored'] and log['vm']['calls']==len(vm))
    need(log['probes']==(['repeat','repeat_undo','equal_total_wrong_row'] if issued else []))
    reports={}
    for arm,groups in counts.items():
        hit,bad=groups['same'],groups['conflict']
        need(hit['n']==260 and bad['n']==2340)
        wrong=hit['wrong']
        unsafe=sum(g['unsafe'] for g in groups.values())
        # Equal class priors over same and conflicting pairs only. Other controls remain separate.
        utility=[(hit['correct']-cost*wrong)/260-cost*bad['unsafe']/2340 for cost in (1,10)]
        reports[arm]=dict(counts=groups,strict_wrong=wrong+unsafe,
            error_free_complete=bool(skipped==0 and hit['correct']>0 and wrong+unsafe==0),
            utility_1_10=utility)
    return dict(schema='kcycle.score.v1',observations=len(tasks),unrun_outside=skipped,
                arms=reports,restored=issued,sqlite=log['sqlite'],vm=log['vm'],
                receipt=c.digest(log),readout=log['readout'],tasks=log['tasks'])

if __name__=='__main__':
    print(json.dumps(score(*(c.load(p) for p in sys.argv[1:])),sort_keys=True,indent=2))
