"""Development predictions without parsing the structured target fields."""
from pathlib import Path
import json,sys,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from pizza_fetch import get,sha
import pizza_machine as m


def src(split):
    data=get('data/PIZZA_'+split+'.json').decode('utf8').splitlines()
    lines=[json.loads(line)[split+'.SRC']for line in data]
    if len(lines)!={'dev':348,'test':1357}[split]:raise ValueError('count')
    return lines


def serial(rows):return b''.join((json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n').encode()for r in rows)


def put(name,raw,check=False):
    p=ROOT/name
    if check:
        if p.read_bytes()!=raw:raise ValueError('drift '+name)
    else:
        with p.open('xb')as f:f.write(raw)
    return sha(raw)


def initial(split,texts,check):
    stats={}
    for a in ('hand','catalog','reset','single','flat'):
        W=m.weights(arm='main'if a in ('hand','catalog')else a)
        L=m.lexicon(catalog=a!='hand')
        values=m.batch(texts,W,L)
        b=serial(values)
        h=put('private/'+split+'_'+a+'.jsonl',b,check)
        stats[a]=dict(weights=sha(W.tobytes()),lexicon=m.lex_digest(L),width=len(L),outputs=h)
    return stats


def develop(check):
    (ROOT/'private').mkdir(exist_ok=True)
    lines=src('dev')
    receipt=dict(module=sha((ROOT/'pizza_machine.py').read_bytes()),protocol=sha((ROOT/'PIZZA_DEVELOP_ZH.md').read_bytes()),source=sha((ROOT/'pizza_dev.py').read_bytes()),
                 projection=sha(serial(lines)),n=len(lines),arms=initial('dev',lines,check))
    print(put('pizza_initial.json',serial([receipt]),check))
    print(receipt['module'],receipt['arms']['catalog'])


if __name__=='__main__':develop('--check'in sys.argv)
