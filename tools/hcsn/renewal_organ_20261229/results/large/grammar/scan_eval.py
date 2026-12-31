"""Only run after prediction hashes exist. Outputs contain counts and file identities."""
from pathlib import Path
import sys,json,collections,numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from scan_fetch import sha,META,get
from scan_hia import check
from scan_predict import rows,keep
from scan_machine import encode,ACTIONS
SEAL='015663edabed02336f58f8ca681ac3e44a3ca4d7a231e53929e4ca7252e377c6'


def read_outputs():
    b=(ROOT/'scan_predictions.json').read_bytes()
    check(sha(b)==SEAL,'seal')
    seal=json.loads(b)
    preds={}
    for name,h in seal['files'].items():
        p=(ROOT/'private_outputs'/(name+'.jsonl')).read_bytes()
        check(sha(p)==h,name)
        data=[json.loads(x)for x in p.splitlines()]
        check(len(data)==seal['n'] and all(row is None or (1<=len(row)<=48 and all(type(i)is int and 1<=i<=6 for i in row))for row in data),'malformed')
        preds[name]=data
    return preds


def key(path):
    b=get(path)
    out={}
    table={w.encode():i for i,w in enumerate(ACTIONS)if i}
    for line in b.splitlines():
        left,mark,right=line.partition(b' OUT: ')
        check(mark and left.startswith(b'IN: '),'format')
        x=encode(left[4:].decode('ascii'))
        tokens=right.strip().split()
        check(all(t in table for t in tokens),'action vocabulary')
        y=[table[t]for t in tokens]
        check(x not in out and len(y)>0,'answer uniqueness')
        out[x]=y
    return out


def group(ix,pred,y):
    ans={}
    for k,values in pred.items():
        exact=blank=length=0
        for i in ix:
            row=values[i]
            exact+=int(row==y[i])
            blank+=int(row is None)
            length+=int(row is not None and len(row)==len(y[i]))
        ans[k]=dict(exact=exact,blank=blank,matched_length=length)
    return dict(n=len(ix),answers=sum(len(y[i])for i in ix),arms=ans)


def audit():
    pred=read_outputs()
    words=rows();lookup={x:i for i,x in enumerate(words)}
    gold=key('tasks.txt')
    check(list(gold)==words,'task order')
    y=list(gold.values())
    allrows=list(range(len(words)))
    parts={}
    universe=collections.Counter()
    sources={}
    for path,_,_ in META['blobs']:
        sources[path]=sha(get(path))
        if not path.endswith('.txt')or path=='tasks.txt':continue
        ref=key(path)
        check(all(gold.get(x)==ref[x]for x in ref),'partition conflict')
        ids=[lookup[x]for x in ref]
        universe.update(ids)
        parts[path]=group(ids,pred,y)
    # Cross-check directly in the original byte vocabulary, bypassing integer reference conversion.
    direct={}
    for k in ('direct','hia'):
        count=0
        for val,row in zip(pred[k],get('tasks.txt').splitlines(),strict=True):
            if val is None:continue
            raw=b' '.join(ACTIONS[i].encode('ascii')for i in val)
            count+=int(raw==row.split(b' OUT: ',1)[1].strip())
        direct[k]=count
    all_groups=group(allrows,pred,y)
    for k,v in direct.items():check(all_groups['arms'][k]['exact']==v,'cross')
    metric=lambda fn:group([i for i,x in enumerate(words)if fn(x)],pred,y)
    forms={'single':metric(lambda x:12 not in x and 13 not in x),
           'forward':metric(lambda x:12 in x),'reverse':metric(lambda x:13 in x),
           'repeat':metric(lambda x:10 in x or 11 in x),'circular':metric(lambda x:9 in x),
           'opposite':metric(lambda x:8 in x)}
    return dict(seal=SEAL,source=sources,all=all_groups,exact_cross=direct,tests=parts,forms=forms,
                membership={str(n):sum(universe[i]==n for i in allrows)for n in range(len(parts)+1)},
                unique_action_strings=len({tuple(x)for x in y}))


if __name__=='__main__':
    result=audit()
    data=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
    keep(ROOT/'scan_score.json',data,'--check'in sys.argv)
    print(sha(data),result['all'],result['membership'],result['unique_action_strings'])
    for k,v in result['tests'].items():print(k,v['n'],v['arms']['direct']['exact'],v['arms']['hia']['exact'])
