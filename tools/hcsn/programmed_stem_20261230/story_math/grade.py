"""Score a previously frozen stream; never execute a model or send a label back."""
import json,sys
from collections import Counter
from pathlib import Path
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).resolve().parent))
from split import h,pack,capture,divide
def reference(cmd):
    if not cmd:return None
    op,x,y=cmd
    a,b=sorted([int(x),int(y)])
    if op=='diff':return str(b-a)
    if op=='add':return str(b+a)
    if op=='mul':return str(b*a)
    if op=='div':return str(b//a) if a and b%a==0 else None
    raise ValueError(op)
def grade(events,records):
    totals={};by_len={};ops={};agree={};fail=Counter()
    def summarize(rows):
        n=Counter(rows)
        return dict(right=n['Y'],wrong=n['X'],silent=n['-'],utility=n['Y']-4*n['X'])
    decisions={}
    for name in events[0]:
        counts=[];buckets={};vocab={};miss=0
        for row,line in zip(events,records,strict=True):
            z=row[name];a=z['answer'];cmd=z['command']
            miss+=a!=reference(cmd)
            state='-' if a is None else 'Y' if Decimal(a)==Decimal(str(line['Answer'])) else 'X'
            counts.append(state)
            buckets.setdefault(row['guard']['n'],[]).append(state)
            vocab.setdefault(cmd[0] if cmd else 'stop',[]).append(state)
            if name=='guard' and state=='-':fail[z['why'] if z['why'] not in ('two','focused') else 'head_stop']+=1
        decisions[name]=counts
        totals[name]=summarize(counts)
        totals[name]['disagreement']=miss
        by_len[name]={k:summarize(v) for k,v in buckets.items()}
        ops[name]={k:summarize(v) for k,v in vocab.items()}
    for name,values in decisions.items():
        agree[name]=dict(Counter(''.join(z) for z in zip(values,decisions['guard'],strict=True)))
    g=totals['guard']
    checks=dict(coverage=5*(g['right']+g['wrong'])>=len(records),
            positive=g['utility']>0,baseline=g['utility']>totals['first']['utility'],
            exact=g['disagreement']==0)
    return dict(total=len(records),totals=totals,by_length=by_len,ops=ops,transition_to_guard=agree,
        silent_reasons=fail,checks=checks,limited=all(checks.values()))
def main(raw,pred,mode,seal):
    assert mode in ['dev','hold']
    data=pred.read_bytes()
    if mode=='hold':assert h(data)==seal
    run=json.loads(data)
    assert h(pack(run['events']))==run['report']['decisions']
    xs=capture(raw)
    split=divide(xs)
    records=[x for x,p in zip(json.loads(raw.read_bytes()),split,strict=True) if p==mode]
    assert h(pack([[x['Body'],x['Question']] for x in records]))==run['report']['input']
    s=grade(run['events'],records)
    s.update(report=run['report'],sealed=h(data))
    print(json.dumps(s,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4] if len(sys.argv)>4 else None)
