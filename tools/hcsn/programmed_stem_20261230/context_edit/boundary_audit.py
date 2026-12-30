"""Validation of the optional local refusal edit, on the same known panels."""
from pathlib import Path
import json,sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from context_edit import pair_audit as P
from context_edit import boundary as B
from context_edit.boundary import need
from context_edit import audit as A


EXTRA=[
    ('title',4,('Add a meeting named "tea" to my calendar tomorrow',
               '明天在我的日历里添加一个名叫“早茶”的会议','明天在我的日曆裡添加一個名叫「早茶」的會議')),
    ('label',1,('Set an alarm called "daybreak" for six','设置一个叫“日出”的六点闹钟','設定一個叫「日出」的六點鬧鐘')),
    ('direct',4,('Remind me to write down what she said tomorrow',
               '明天提醒我记下她说的话','明天提醒我記下她說的話')),
    ('quoted_deletion',-1,('Translate “delete my next meeting” into Italian',
                     '把“取消我的下次会议”翻译成意大利语','把「取消我的下次會議」翻譯成義大利語')),
    ('report_unquoted',-1,('She said set an alarm for seven',
                       '她说设置一个七点的闹钟','她說設定一個七點的鬧鐘')),
    ('compound',-1,('Remind me to leave tomorrow and set an alarm for six',
                   '明天提醒我出门然后设置六点的闹钟','明天提醒我出門然後設定六點的鬧鐘')),
    ('same_object',-1,('Set an alarm for six and delete my afternoon alarm',
                      '设置六点的闹钟并删除下午的闹钟','設定六點的鬧鐘並刪除下午的鬧鐘'))
]


def probes(items):
    out=[]
    for cue,expected,phrases in items:
        rows=[B.predict(t) for t in phrases]
        out.append(dict(cue=cue,expected=expected,before=[x[0] for x in rows],
                        after=[x[1] for x in rows],triggers=[sorted(x[2]) for x in rows]))
    return dict(cases=out,n=3*len(out),
                correct={k:sum(z==r['expected'] for r in out for z in r[k])
                         for k in ('before','after')})


def run(folder):
    pin=B.verify()
    reports={}
    ref=json.loads((HERE/'FINAL_RESULTS.json').read_bytes())
    for name,rows,scope in A.panels(folder):
        prior=ref['panels'][name]
        labels=prior['labels'][:-1]
        obj=scope or {s:i for i,s in enumerate(labels)}
        tags=[t for _,_,t in rows]
        y=np.array([obj.get(t,-1) for t in tags])
        scores=[B.predict(s) for _,s,_ in rows]
        old,new=np.array([r[:2] for r in scores],dtype='i1').T
        need(np.all((old==new)|(new==-1)))
        if scope is not None:
            old,new=old//3,new//3
        need(A.metrics(y,old,old,labels,tags)['decisions']==prior['metrics']['child']['decisions'])
        marks=A.Counter(k for _,_,d in scores for k in d)
        changed=A.Counter(t for t,a,b in zip(tags,old,new,strict=True) if a!=b)
        reports[name]=dict(labels=prior['labels'],support=prior['support'],triggers=marks,
                           changes=changed,metrics=A.metrics(y,new,old,labels,tags))
    need(pin==B.verify())
    return dict(lock=pin,panels=reports,observed=probes(P.PROBES),extra=probes(EXTRA),
                authority='DENY_ALL',executed=False)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
