"""Allowlist for the six requested tasks only."""
import io,tarfile,sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'fact_return'
sys.path[:0]=[str(HERE),str(OLD),str(HERE.parent)]
import source as S
import trial as T
from program import Resolver,Reject
from source import need,sha

BASE=json.loads((HERE/'BASELINE.json').read_bytes())
need(BASE['scope']==[4,10,15,16,18,20] and BASE['source_sha']==S.PIN,'scope')
for name,pin in BASE['old_reader'].items():
    need(sha((OLD/name).read_bytes())==pin,'frozen parent')


def panels(raw,split):
    need(split in ('train','test') and sha(raw)==S.PIN,'source')
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as tar:
        for task in BASE['scope']:
            items=[n for n in tar.getnames() if n.startswith('tasks_1-20_v1-2/en/qa'+str(task)+'_')
                   and n.endswith('_'+split+'.txt')]
            need(len(items)==1,'identity')
            member=tar.getmember(items[0])
            need(member.isfile() and 0<member.size<12000000,'member')
            yield task,tar.extractfile(member).read()


def old(stream,reader):
    r=T.Reader(reader,'main')
    answers=[]
    for reset,msg in stream:
        if reset:
            r.reset()
        value=r.feed(msg)
        if msg.endswith('?'):
            answers.append(value)
    return answers


def baseline(raw,split):
    from collections import Counter
    resolver=Resolver(T.WEIGHTS)
    out={}
    for task,buf in panels(raw,split):
        vals=old(T.view(buf),resolver)
        labels=T.gold(buf)
        ok=sum(a[0]==b for a,b in zip(vals,labels,strict=True))
        out[task]=dict(n=len(vals),exact=ok,status=Counter(s for _,s in vals),
                       file=sha(buf),digest=sha(json.dumps(vals).encode()))
    return out


if __name__=='__main__':
    archive=S.obtain(sys.argv[1])
    obj=baseline(archive,'train')
    with Path(sys.argv[2]).open('x') as f:
        json.dump(obj,f,sort_keys=True,indent=1)
        f.write('\n')
