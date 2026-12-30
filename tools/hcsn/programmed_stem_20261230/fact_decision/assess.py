"""Score after the decisions were sealed. No oracle policy is exported."""
from pathlib import Path
import sys,json
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from features import sha,pack
from worlds import split,inputs,checked,NAME
from score import gold,normalize
def optimum(cells):
    # For each occupied address choose all its votes or none. Raw question counts, no iid assumption.
    yes=sum(g for g,b in cells.values())
    no=sum(b for g,b in cells.values())
    cap=yes//10
    dp={0:0}
    for g,b in cells.values():
        if not b:continue
        for old,err in list(dp.items()):
            if old+g<=cap:dp[old+g]=max(dp.get(old+g,0),err+b)
    least=min(no-z for z in dp.values())
    best=max(yes-k-4*(no-z) for k,z in dp.items())
    return dict(maximum=sum(max(0,g-4*b) for g,b in cells.values()),floor_90_minimum_errors=least,
            floor_90_maximum=best,all_retained_errors=sum(b for g,b in cells.values() if g),
            mixed=sum(int(g*b>0) for g,b in cells.values()),size=len(cells))
def score(rows,pred,x,dec):
    arms=defaultdict(Counter)
    cells=defaultdict(lambda:[0,0])
    nq=0
    for row in rows:
        answers=gold(row)
        assert answers
        votes=defaultdict(list)
        for _ in row['questions']:
            p=pred[nq]['bound'][0]['agree']
            item=x[nq]
            assert (item is None)==(p is None)
            if p:cells[tuple(item)][int(normalize(p) not in answers)]+=1
            for k,flags in dec.items():
                use=flags[nq]
                assert use in (0,1) and (p or not use)
                status='silent' if not use else 'correct' if normalize(p) in answers else 'wrong'
                votes[k].append(status)
                arms[k][status]+=1
            nq+=1
        for k,v in votes.items():
            arms[k].update(any=int('correct' in v),all=int(set(v)=={'correct'}))
    assert len(pred)==len(x)==nq and all(len(a)==nq for a in dec.values())
    c=arms['agree']['correct']
    for arm in arms.values():
        arm.update(correct=0,wrong=0,silent=0)
        arm['utility']=arm['correct']-4*arm['wrong']
        arm['retain90']=10*arm['correct']>=9*c
    return dict(arms=arms,diagnostic=optimum(cells)),cells
def run(old,ext,out,src,events):
    seal=json.loads((D/'SEAL.json').read_bytes())
    assert sha((events/'WEIGHTS.json').read_bytes())==sha((D/'WEIGHTS.json').read_bytes())==seal['weights']
    z={}
    joined=defaultdict(lambda:[0,0])
    for tag,rows in [('dev',checked((old/NAME).read_bytes())),('new',split(old,ext)[0])]:
        prior=json.loads((D.parent/'fact_world'/(tag.upper()+'_SEAL.json')).read_bytes())
        raw=(out/(tag+'_answers.json')).read_bytes()
        assert sha(raw)==prior['predictions'] and sha(pack(inputs(rows)[1]))==prior['questions']
        b=(src/(tag+'_input.json')).read_bytes()
        a=(events/(tag+'_decisions.json')).read_bytes()
        assert sha(b)==seal['reports'][tag]['inputs'] and sha(a)==seal['reports'][tag]['outputs']
        z[tag],cell=score(rows,json.loads(raw),json.loads(b),json.loads(a))
        for addr,(g,bad) in cell.items():
            joined[addr][0]+=g
            joined[addr][1]+=bad
    z['pooled_diagnostic']=optimum(joined)
    print(json.dumps(z,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*map(Path,sys.argv[1:]))
