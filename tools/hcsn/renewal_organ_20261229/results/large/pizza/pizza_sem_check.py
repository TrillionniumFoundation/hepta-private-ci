"""Second implementation by disjoint index sets. Also evaluates exploratory paths."""
from pathlib import Path
from collections import defaultdict,Counter
import hashlib,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_sem_judge import data,read,sha,require,bind
EXTRA='d014a1996b17f39c9afbeaacf45b24c6193533b8380a0de9704516136f98af78'
RESULT='bd2421343b4d57b968074a99d71cdc46137123bfb2cd87fffc6a2dc752491b8c'
def score(d):
    ref,obs,seal=bind(d)
    article=read(d/'pizza_sem_result.json',RESULT)
    extra=read(d/'pizza_sem_extra.json',EXTRA)
    hypotheses=read(d/'output/extra.json',extra['proposed'])
    index=defaultdict(set)
    names=['','COUNT','SIZE','','TOPPING','STYLE','AMOUNT','DRINK','PACK','VOLUME','OMIT']
    keys={}
    for i,((x,s,y,h,f,g))in enumerate(ref):
        keys[i]=y[0]
        index['all'].add(i);index[h].add(i);index[h+'_'+s].add(i)
        if h=='paraphrase':
            index['p_'+f].add(i)
            if len(x['focus'])>8:index['bad_format'].add(i)
    def check(pid,old):
        ok={i for i,k in enumerate(pid)if names[k]==keys[i]}
        bad={i for i,k in enumerate(pid)if k!=0 and i not in ok}
        rejected=index['all']-ok-bad
        lost={i for i in rejected if names[old[i]]==keys[i]}
        stopped={i for i in rejected if old[i]and i not in lost}
        return [index['all'],ok,bad,rejected,lost,stopped]
    checks=0
    for name,maps in obs['results'].items():
        raw=obs['proposals'].get(name,[0]*len(ref))
        for method,v in maps.items():
            sets=check(v,raw)
            registered=article['arms'][name][method]['by']
            for label,stats in registered.items():
                require(stats==[len(s&index[label])for s in sets])
                checks+=1
    finding={}
    for name,payload in hypotheses.items():
        p=payload['prediction']
        sets=check(p,obs['results']['edited']['robust'])
        edits={i for i,b in enumerate(payload['ephemeral'])if b}
        groups={}
        for label,ids in index.items():
            groups[label]=[len(t&ids)for t in sets]+[len(edits&ids),len(edits&ids&sets[1]),len(edits&ids&sets[2])]
        finding[name]=groups
    return dict(verified_groups=checks,program=sha(Path(__file__).read_bytes()),sealed=EXTRA,original=RESULT,
                columns=['n','correct','wrong','empty','lost_compared_with_original_robust','blocked_in_original_robust','writes','correct_writes','incorrect_writes'],
                posthoc=finding)
if __name__=='__main__':
    work=Path(sys.argv[1]);q=score(work)
    b=data(q)
    with (work/'pizza_sem_check.json').open('xb')as f:f.write(b)
    print(sha(b),q['verified_groups'])
    for k,m in q['posthoc'].items():print(k,m['all'],m['paraphrase'],m['twin'],m['broken'],m['p_novel'])
