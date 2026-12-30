"""Only the two pinned 1k English tasks. No auxiliary corpora."""
from pathlib import Path
import io,sys,tarfile,json
from collections import Counter
ROOT=Path(__file__).resolve().parent
E=ROOT.parent
sys.path[:0]=[str(ROOT),str(E/'fact_unseen'),str(E/'fact_return'),str(E)]
import evaluate as U
from panels import T,S,Resolver,old,need,sha

LIMITS=(17,19)
def corpus(raw,split):
    need(split in ('train','test') and sha(raw)==S.PIN,'archive')
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as tar:
        for i in LIMITS:
            names=[n for n in tar.getnames() if n.startswith('tasks_1-20_v1-2/en/qa'+str(i)+'_')
                         and n.endswith('_'+split+'.txt')]
            need(len(names)==1,'single member')
            entry=tar.getmember(names[0])
            need(entry.isfile() and 0<entry.size<12000000,'member')
            yield i,tar.extractfile(entry).read()


def examples(stream):
    context=[]
    for reset,msg in stream:
        if reset:
            context=[]
        if msg.endswith('?'):
            yield tuple(context),msg
        else:
            context.append(msg)


def summarize(pred,labels):
    return dict(correct=sum(v==y for (v,_),y in zip(pred,labels,strict=True)),
       wrong=sum(v is not None and v!=y for (v,_),y in zip(pred,labels,strict=True)),
       refused=sum(v is None for v,_ in pred),
       status=Counter(code for _,code in pred),
       digest=sha(json.dumps(pred).encode()))


PINS=json.loads((ROOT/'BASELINE.json').read_bytes())
need(PINS['scope']==list(LIMITS) and PINS['archive']==S.PIN,'scope')
prev=E/'fact_unseen'
need(sha((prev/'MANIFEST.json').read_bytes())==PINS['old_six_lock'],'six task parent')
for name,pin in json.loads((prev/'MANIFEST.json').read_bytes())['hashes'].items():
    if name.endswith('.py') or name in ('WEIGHTS.json','BASELINE.json'):
        need(sha((prev/name).read_bytes())==pin,'six task source')
for name,pin in PINS['step'].items():
    need(sha((E/'step_field'/name).read_bytes())==pin,'step source')


def old_facts(stream):
    stream=list(stream)
    return dict(fact_return=old(stream,Resolver(T.WEIGHTS)),
        fact_unseen=[q['full'] for q in U.live(stream,U.A.Lexicon(),False)])
