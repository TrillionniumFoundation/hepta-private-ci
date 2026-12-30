"""Paired effects of the frozen gate. No new evaluation split. No execution port."""
from hashlib import sha256
from pathlib import Path
import sys,json
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from context_edit import audit as A
from context_edit import gate as E
from context_edit import final_audit as V
from context_edit.gate import F, C, G, need

PIN='6ea2dd9544c01bae8fdc59256fe47fc530d09a244e266f58105f372cc3963b16'
RESULT='f0117b61820d18791d8427ce321e6fff73895f90f7f07d29b65c03c1e56ac6f8'

# Handwritten stress tests. Bare quotations, indirect speech, questions about
# previous requests and actions with incompatible scope should not authorize a
# new task. These labels are local expectations, not corpus annotations.
PROBES=[
    ('quote',-1,('Translate "remind me to call tomorrow" into French',
                 '请把“明天提醒我打电话”翻译成法语','請把「明天提醒我打電話」翻譯成法語')),
    ('report',-1,('He wrote "remind me to buy tea tomorrow" in a letter',
                  '他在信中写道明天提醒我买茶','他在信中寫道明天提醒我買茶')),
    ('negation',-1,('Please do not remind me to call after lunch tomorrow',
                    '明天午饭后不要提醒我打电话','明天午飯後不要提醒我打電話')),
    ('outer',4,('Remind me to buy tea tomorrow','明天提醒我买茶','明天提醒我買茶')),
    ('other',-1,('Buy tea tomorrow','明天买茶','明天買茶')),
    ('query',3,('When is my dental appointment tomorrow?',
                '明天我与牙医的预约是几点','明天我與牙醫的預約是幾點')),
    ('two_tasks',-1,('Set an alarm for six and remind me to buy tea tomorrow',
                     '设一个六点的闹钟并在明天提醒我买茶','設一個六點的鬧鐘並在明天提醒我買茶')),
    ('weather',6,('Will it rain tomorrow morning?','明天早上会下雨吗','明天早上會下雨嗎'))
]


def stress():
    out=[]
    for cue,expected,texts in PROBES:
        prev=[E.classify(t,'field')['index'] for t in texts]
        now=[E.classify(t,'child')['index'] for t in texts]
        out.append(dict(cue=cue,expected=expected,field=prev,child=now))
    for bad in (None,1,True,'x '*513,'a'*16385):
        try:
            E.classify(bad)
        except ValueError:
            continue
        raise ValueError('accepted invalid input')
    return dict(cases=out,invalid_refused=5,n=3*len(out),
                correct={a:sum(z==r['expected'] for r in out for z in r[a])
                         for a in ('field','child')})


def measure(text,parents):
    raw,prior=A.parent_scores(text,parents)
    old=E.classify(text,'field')['index']
    current=E.classify(text)
    need(current['authority']=='DENY_ALL')
    # Use the public classifier for the output and reconstruct the internal
    # post-projection matrix for the matched readout controls.
    s,x,op=E.frame(text)
    target=E.bind(s,op,C.decide(x))
    z=G.apply(x,target)
    need(C.decide(z)==current['index'] and E.classify(text,'field')['index']==old)
    norm,transfer=V.transfer(s,op,parents)
    return [raw,prior,old,current['index'],norm,transfer,
            C.decide(z,'no_theta'),C.decide(z,'static'),C.decide(z,'transformer')]


def run(folder):
    need(E.verify()==PIN)
    raw=(HERE/'FINAL_RESULTS.json').read_bytes()
    need(sha256(raw).hexdigest()==RESULT)
    refs=json.loads(raw)['panels']
    earlier=json.loads((HERE/'GUARD_RESULTS.json').read_bytes())['panels']
    parents=A.compact()
    reports={}
    arms=('compact','twice_explicit','field','child','compact_normalized',
          'compact_projected','no_theta','static','transformer')
    for name,rows,scope in A.panels(folder):
        ref=refs[name]
        classes=ref['labels'][:-1]
        obj=scope or {s:i for i,s in enumerate(classes)}
        tags=[t for _,_,t in rows]
        gold=np.array([obj.get(t,-1) for t in tags])
        scores=np.array([measure(t,parents) for _,t,_ in rows],dtype='i1').T
        if scope is not None:
            scores=scores//3
        pred=dict(zip(arms,scores,strict=True))
        metrics=lambda k,b:A.metrics(gold,pred[k],pred[b],classes,tags)
        for i,k in enumerate(arms[:6]):
            reference=earlier[name] if i<2 else ref
            need(metrics(k,'field')==reference['metrics'][k])
        pairs={k:metrics('child',k) for k in arms if k!='child'}
        controls={k:metrics(k,'child') for k in arms[6:]}
        reports[name]=dict(labels=ref['labels'],support=ref['support'],
                           child_vs=pairs,readout_vs_child=controls)
    need(E.verify()==PIN)
    return dict(lock=PIN,report=RESULT,panels=reports,authored=stress(),
                authority='DENY_ALL',executed=False)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
