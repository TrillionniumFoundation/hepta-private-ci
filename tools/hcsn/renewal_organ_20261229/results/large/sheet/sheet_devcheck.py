from pathlib import Path
import sys,collections,datetime,traceback,time,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sheet_typical import cache
if '--v0'in sys.argv:
    from sheet_math_v0 import propose,same,ARMS
else:
    from sheet_math import propose,same,ARMS
from sheet_control import Native,weights
def test(root,engine=None):
    matrix=weights()
    arms=collections.defaultdict(collections.Counter);issues=collections.Counter();wins=collections.defaultdict(collections.Counter)
    oracle=collections.Counter()
    for t,ans in cache(root):
        positions=t['targets']
        before=[t['sheets'][s].get(a)for s,a in positions]
        expected=dict(zip(positions,ans))
        matched=set();achieved=set()
        def oracle_check(s,c,pairs,p):
            oracle['props']+=1
            hit={(s,a)for (_,a),v in zip(pairs,p[-1])if same(v,expected[s,a])}
            matched.update(hit)
            if len(hit)==len(pairs):achieved.update(hit)
        try:
            out,traces=propose(t,engine,matrix,oracle_check)
        except Exception as e:
            issues[type(e).__name__+str(traceback.extract_tb(e.__traceback__)[-1].lineno)]+=1
            continue
        oracle['ok']+=1
        for a,v in zip(positions,before):
            if same(v,expected[a]):matched.add(a)
        oracle['allcell']+=len(matched)==len(positions)
        oracle['column']+=len(achieved)==len(positions)
        oracle['matched']+=len(matched)
        for arm in ARMS:
            d=out[arm];after=[d.get(p,v)for p,v in zip(positions,before)]
            altered=sum(not same(x,y)for x,y in zip(before,after))
            correct=sum(same(x,y)for x,y in zip(after,ans))
            improve=sum(same(x,y)and not same(x,z)for x,y,z in zip(after,ans,before))
            hurt=sum(not same(x,y)and same(y,z)for x,y,z in zip(after,ans,before))
            n=len(ans)
            arms[arm].update(dict(attempted=int(altered>0),changed=altered,right=correct,improve=improve,hurt=hurt,exact=int(correct==n and altered>0),anygood=int(improve>0 and not hurt)))
            if correct==n and altered>0:wins[arm].update(set(traces[arm]))
    return dict(issues=issues,arms=arms,wins=wins,oracle=oracle)
if __name__=='__main__':print(json.dumps(test(Path(sys.argv[1])),sort_keys=True))