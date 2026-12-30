"""Exact whole-sentence memory supplied with an oracle key for one-slot replies."""
from hashlib import sha256
from pathlib import Path
from collections import Counter
import json
import woz_reply as gen
import woz_reply_ref as ref
import woz_reply_parse as inv

ROOT=Path(__file__).resolve().parent


def key(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False)


def check(ok,why):
    if not ok:
        raise ValueError(why)


def verify():
    frozen=json.loads((ROOT/'woz_reply_freeze.json').read_text())
    for module in (gen,ref,inv,gen.h):
        p=Path(module.__file__)
        check(sha256(p.read_bytes()).hexdigest()==frozen['pins'][p.name],'source pin')
    check(frozen['weights']==gen.PIN,'coefficients')
    return frozen['expected']


def main():
    expected=verify()
    e=gen.h.CarryNative()
    book={}
    items=Counter()
    digest=sha256()
    failures=[]
    for cur,old,d,act,l in ref.unary():
        want=ref.expected(cur,old,d,act,l)
        goal=key(want)
        check(len(want['items'])==1 and goal not in book,'unique unary meaning')
        text=gen.reply(cur,d,act,l,previous=old,engine=e)
        parsed=inv.parse(text)
        if parsed!=want and len(failures)<3:
            failures.append((want,text,parsed))
        book[goal]=text
        digest.update((goal+'\n'+str(text)+'\n').encode())
        kind=next(iter(want['items'].values()))[0]
        items['total']+=1
        items[kind]+=1
        items['roundtrip']+=int(parsed==want)
    check(len(book)==expected['unary'],'unary coverage')
    stats=Counter()
    for service,sample,codes,cur,old in ref.snapshots():
        for l in ref.LANGS:
            for act in ref.ACTS:
                answer=ref.expected(cur,old,service,act,l)
                text=book.get(key(answer))
                parsed=inv.parse(text)
                k=0 if answer is None else len(answer['items'])
                group=('abstain','unary','multi','multi')[k]
                for which in [group,'total',act]:
                    stats[which]+=1
                    stats[which+'_exact']+=int(parsed==answer)
    check(stats['total']==expected['trials'],'lookup cases')
    print(json.dumps(dict(source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                         book_sha256=digest.hexdigest(),weights=gen.PIN,engine=e.backend,
                         native_calls=e.calls,unique_utterances=len(set(book.values())),
                         unary=dict(items),book=dict(stats),failures=failures),indent=2,sort_keys=True))


if __name__=='__main__':
    main()
