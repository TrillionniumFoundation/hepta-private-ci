"""One edited field on known and unseen (official training split) requests."""
from collections import Counter
from hashlib import sha1,sha256
from pathlib import Path
import json,sys
import numpy as np
from scipy.stats import binomtest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from intent_field.field import (TASKS,HERE,ARMS,CHILDREN,load_cached,drive,heads,weights)
from intent.evaluate import read,digest
from intent.weights import tokenize


def full(directory):
    rows=[]
    for f in json.loads((HERE/'SOURCES.json').read_bytes())['files']:
        raw=(directory/Path(f['path']).name).read_bytes()
        if len(raw)!=f['size'] or sha1(b'blob %d\0'%len(raw)+raw).hexdigest()!=f['sha']:
            raise ValueError('unexpected file')
        try:
            source=raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            if digest(raw)!='901ddbe9781d1fdb8196e789c543f80df3d29ca6e237da64947905adcc0312e4':
                raise
            # A UTF-16 surrogate pair was stored as two three-byte units.
            source=raw.decode('utf8','surrogatepass').encode('utf-16-le','surrogatepass').decode('utf-16-le')
        name=Path(f['path']).parent.name
        data=json.loads(source)
        if list(data)!=[name]:
            raise ValueError('unrecognized intent structure')
        for record in data[name]:
            text=''.join(part['text'] for part in record['data'])
            rows.append((text,TASKS.index(name)))
    return rows


def grade(y,base,new):
    cm=np.zeros((7,8),int)
    np.add.at(cm,(y,new),1)
    gain=(new==y)&(base!=y)
    loss=(new!=y)&(base==y)
    a,b=int(gain.sum()),int(loss.sum())
    return dict(correct=int((new==y).sum()),improved=a,regressed=b,
                abstain=int((new==-1).sum()),changed=int((new!=base).sum()),
                shifted_wrong=int(((new!=base)&(new!=y)&(base!=y)).sum()),
                by_class=cm.diagonal().tolist(),confusion=cm.tolist(),
                prediction_digest=digest(new.astype('i1').tobytes()),
                p_greater=binomtest(a,a+b,.5,'greater').pvalue if a+b else 1.)


def evaluate(rows):
    model=load_cached()
    params=weights()
    output=[]
    apps=Counter()
    calls=0
    events=0
    for s,_ in rows:
        x=drive(s,model)
        result,n,phi=heads(x,params)
        output.append(result)
        calls+=n
        events+=len(x)
        apps[tuple((phi[0,7:]>0).astype(int))]+=1
    output=np.stack(output)
    y=np.array([z[1] for z in rows])
    stats={name:{child:grade(y,output[:,0,j],output[:,i,j])
                 for i,child in enumerate(CHILDREN)} for j,name in enumerate(ARMS)}
    main=stats['hia48']
    low=np.min(np.array(main['both']['by_class'])-np.array(main['base']['by_class']))
    gain=main['both']['correct']-main['base']['correct']
    return dict(n=len(y),count_per_class=np.bincount(y,minlength=7).tolist(),
                events=events,hia_calls=calls,active_reserve=apps[(1,0)],active_screen=apps[(0,1)],
                inactive=apps[(0,0)],minimum_class_delta=int(low),net=gain,
                passes_joint=bool(gain>0 and low>=0 and main['both']['p_greater']<.05),
                strictly_beats_same_edits=all(main['both']['correct']>stats[k]['both']['correct'] for k in ARMS[1:]),
                outcomes=stats)


def run(old,new=None):
    seen,_=read(old)
    if new is None:
        return dict(known=True,stats=evaluate(seen))
    src=full(new)
    old_keys={tuple(tokenize(s)) for s,_ in seen}
    ids={tuple(tokenize(s)) for s,_ in src}
    remaining=[row for row in src if tuple(tokenize(row[0])) not in old_keys]
    remaining.sort(key=lambda row:digest(b'new-commands-v1\0'+row[0].encode()))
    return dict(known=False,same_source=True,official_split='train_full',raw=len(src),
      excluded=len(src)-len(remaining),distinct_token_strings=len(ids-old_keys),
      overlaps=len(ids&old_keys),stats=evaluate(remaining))


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,sort_keys=True,allow_nan=False))
