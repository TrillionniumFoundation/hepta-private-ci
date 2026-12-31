"""One-way handoff and aggregate scoring for a previously registered solver."""
from pathlib import Path
from fractions import Fraction as F
import json,re,sys,hashlib
D=Path(__file__).resolve().parent
L=json.loads((D/'LOCK.json').read_bytes())

def require(ok):
    if not ok:raise ValueError('challenge submission mismatch')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def number(token):
    if token is None:return None
    require(type(token) is str and 1<=len(token)<=512 and
            re.fullmatch(r'-?(?:0|[1-9][0-9]*)(?:[.][0-9]+|/[1-9][0-9]*)?',token))
    return F(token)

def check(raw):
    z=json.loads(raw.decode('utf8'))
    require(type(z) is list and len(z)==L['rows'])
    return [number(x) for x in z]

def release(source,destination,solver_lock):
    require(re.fullmatch(r'[0-9a-f]{64}',solver_lock))
    require(sha((source/'source.json').read_bytes())==L['source_sha256'])
    data=(source/'questions.json').read_bytes()
    require(sha(data)==L['questions_sha256'])
    texts=json.loads(data)
    require(type(texts) is list and len(texts)==L['rows'] and all(type(s) is str for s in texts))
    destination.mkdir(mode=0o700,exist_ok=False)
    with (destination/'questions.json').open('xb') as f:f.write(data)
    return dict(questions=sha(data),submission_model=solver_lock,rows=len(texts))

def summarize(records):
    n=len(records)
    known=sum(r is not None for r,_ in records)
    attempts=sum(r is not None and y is not None for r,y in records)
    right=sum(y is not None and r==y for r,y in records)
    wrong=sum(y is not None and r!=y for r,y in records)
    false=sum(r is None and y is not None for r,y in records)
    value=right-4*wrong
    return dict(n=n,solvable=known,answered_solvable=attempts,right=right,wrong=wrong,
                abstentions=n-right-wrong,rejected_correctly=n-known-false,
                false_answers=false,net=value,positive=value>0,
                coverage_ok=known>0 and 20*attempts>=3*known,
                passed=known>0 and 20*attempts>=3*known and not false and value>0)

def score(private,submission,expected):
    raw=submission.read_bytes()
    require(sha(raw)==expected)
    predicted=check(raw)
    gold=(private/'labels.json').read_bytes()
    require(sha(gold)==L['reference_sha256'])
    records=json.loads(gold)
    require(len(records)==L['rows'])
    pairs=[(number(row['target']),p) for row,p in zip(records,predicted,strict=True)]
    lang={k:summarize([pair for pair,row in zip(pairs,records,strict=True) if row['lang']==v])
        for k,v in [('en','e'),('zh','z')]}
    require({k:v['n'] for k,v in lang.items()}==L['languages'])
    all_=summarize(pairs)
    require(all_['solvable']==L['solvable'])
    return dict(total=all_,language=lang,pass_joint=all(v['passed'] for v in lang.values()),
                submission=expected,reference=L['reference_sha256'])

def smoke():
    require(number(None) is None and number('0.25')==number('1/4'))
    for x in (0,True,1.2,'1/0','',[],{},'2m','1e3',' 5','NaN'):
        try:number(x)
        except ValueError:pass
        else:raise ValueError('noncanonical value accepted')
    probe=summarize([(F(1),F(1)),(F(2),None),(None,None),(None,F(0))])
    require(probe['net']==-3 and probe['wrong']==probe['false_answers']==probe['rejected_correctly']==1)
    require(not probe['passed'])
    return dict(protocol=L['protocol'],rows=L['rows'],self_test=True)

if __name__=='__main__':
    mode=sys.argv[1] if len(sys.argv)>1 else 'smoke'
    if mode=='smoke':out=smoke()
    elif mode=='validate':
        data=Path(sys.argv[2]).read_bytes()
        out=dict(rows=len(check(data)),sha256=sha(data))
    elif mode in ('release','score'):
        f=release if mode=='release' else score
        out=f(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    else:raise ValueError('unknown operation')
    print(json.dumps(out,sort_keys=True,indent=1))
