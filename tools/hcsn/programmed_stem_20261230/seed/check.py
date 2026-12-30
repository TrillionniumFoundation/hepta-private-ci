"""Deterministic integration tests. Synthetic fixtures are not held-out performance."""
from pathlib import Path
import sys,json
from concurrent.futures import ThreadPoolExecutor
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from seed.run import TABLE,FACT,ALARM,CALENDAR,MOTION,WEATHER,channels
from seed.runtime import Stem,coded,need,pack,LOCK
from seed.sense import D


def rejected(fn,*args):
    try:fn(*args)
    except ValueError:return True
    raise AssertionError('accepted invalid use')


def raw(d,g,y,xy):
    i=int(np.flatnonzero(y==d)[0])
    return dict(pen=np.rint(50+50*xy[i]).astype(int).tolist(),grid=g[2*i].tolist(),
                pcm=D._render(d).tolist())


def read(s,o):
    result=s.run(o)
    need(result['authority']=='DENY_ALL' and result['external_actions']==0)
    return result['prediction']


def test():
    parent=Stem()
    base=parent.state()
    a=parent.daughter(experimental=True)
    b=parent.daughter()
    need(base==b.state() and base['model']==a.state()['model'])
    for tag in ('sensor_lab','table','rollback','other'):
        rejected(parent.advance,tag,base)
    rejected(a.advance,'table',base)
    token,record=a.issue('sample',FACT)
    rejected(a.issue,'sample',MOTION)
    rejected(b.consume,'sample',token,record)
    rejected(a.consume,'sample',token,dict(record,authority='PERMIT'))
    need(a.consume('sample',token,record)==read(parent,FACT))
    rejected(a.consume,'sample',token,record)
    later,second=a.issue('sample',FACT)
    rejected(a.consume,'sample',token,record)
    unchanged=[FACT,ALARM,CALENDAR,MOTION,WEATHER]
    old=[read(parent,z) for z in unchanged]
    need(old[0]['answer']=='圆环卡' and old[1]['draft']['date']=='2028-02-29')
    need(old[2]['draft']['end_utc']=='2027-02-01T08:45:00Z')
    need(old[3]['actions']==['I_WALK','I_WALK','I_JUMP'] and old[4]['label']=='weather_query')
    need(read(a,TABLE)['value']['fraction']=='2')
    stale=a.state()
    a.advance('table',stale)
    rejected(a.consume,'sample',later,second)
    rejected(a.advance,'sensor_lab',stale)
    rejected(a.advance,'table',a.state())
    need([read(a,z) for z in unchanged]==old)
    need(read(a,TABLE)['value']['fraction']=='4')
    count=0
    for n in range(96):
        t=dict(TABLE,rows=[['Ash',n+3],['Ash',n+4],['Bee',n]])
        if n%2:t['rows'].reverse()
        if n%3==2:
            t['rows']=[r[::-1] for r in t['rows']]
            for k in ['columns','types']:t[k]=t[k][::-1]
        need(read(parent,t)['value']['fraction']==read(b,t)['value']['fraction']=='2')
        need(read(a,t)['value']['fraction']==str(n+3))
        count+=1
    need(read(a,{k:v for k,v in TABLE.items() if k!='rows'})['reason']=='headers_only')
    need(read(a,dict(TABLE,rows=[['Ash','3%']]))['reason']=='untyped_column')
    need(read(b,TABLE)['value']['fraction']=='2')
    xy,y=D.pen_cell.prototypes(False)
    grid,gy=D.rasterize(xy,y)
    cases=[raw(d,grid,y,xy) for d in range(10)]
    for group in (0,1):cases.extend(dict(q24=coded(group)[:,d].tolist()) for d in range(10))
    first=[read(a,z)['digit'] for z in cases]
    a.advance('sensor_lab',a.state())
    second=[read(a,z)['digit'] for z in cases]
    need(first==[0,1,2,3,4,5,6,7,None,9]*3 and second==list(range(10))*3)
    need([read(a,z) for z in unchanged]==old and read(a,TABLE)['value']['fraction']=='4')
    need([read(b,z)['digit'] for z in cases]==first)
    heir=a.daughter()
    need(heir.state()['experimental'] and heir.state()['model']==a.state()['model'])
    rejected(heir.advance,'rollback',heir.state())
    rejected(heir.advance,'table',a.state())
    delta=[read(a,FACT)]
    for k in range(12):
        a.advance('fact_step',a.state())
        delta.append(read(a,FACT))
        need(read(a,TABLE)['value']['fraction']=='4' and read(a,cases[8])['digit']==8)
        need(read(heir,FACT)==read(parent,FACT)==delta[0])
    rejected(a.advance,'fact_step',a.state())
    need(delta[2]==delta[3] and delta[4]['answer']=='三角卡' and delta[5]['status']=='conflict')
    need(a.state()['model']==heir.state()['model'])
    for j in range(11,-1,-1):
        a.advance('rollback',a.state())
        need(read(a,FACT)==delta[j])
    a.advance('rollback',a.state())
    need([read(a,z)['digit'] for z in cases]==first)
    a.advance('rollback',a.state())
    need(a.state()['model']==base['model'] and a.state()['epoch']==28 and parent.state()==base)
    rejected(a.advance,'table',stale)
    rejected(a.consume,'sample',later,record)
    clocks=[]
    for day,t in [('2028-02-29','08:16'),('2029-01-01','00:00'),('2030-12-31','23:59')]:
        for phrase in ['设置闹钟','set an alarm']:
            o=dict(text=f'{phrase} {day} {t}',timezone='UTC')
            signals=channels(a,o)
            need(len(signals)==7 and len({s['group'] for s in signals.values()})==1)
            clocks.append(signals['zh']['group'])
        need(clocks[-1]==clocks[-2])
    need(len(set(clocks))==3)
    for bad in [dict(text='设置闹钟 2027-02-29 08:16',timezone='UTC'),
                dict(ALARM,timezone='Asia/Shanghai'),MOTION,WEATHER,FACT]:
        rejected(a.cue,bad)
    invalid=[None,{},dict(text=' '),dict(TABLE,rows=[]),dict(TABLE,rows=[['A',False]]),
             dict(cases[0],pcm=[0]*200),dict(cases[0],grid=[[False]+[1]*7]*8),
             dict(cases[0],extra=123),dict(q24=[[2**24+1]*384]*3),dict(q24=[]),
             dict(TABLE,columns=[]),dict(text='jump',columns=[]),dict(text='jump',shell=True)]
    for obj in invalid:rejected(a.run,obj)
    with ThreadPoolExecutor(8) as pool:
        snapshot=b.state()
        def attempt(i):
            try:b.advance('fact_step',snapshot)
            except ValueError:return 0
            return 1
        winners=sum(pool.map(attempt,range(32)))
        need(winners==1 and b.state()['epoch']==1)
        def trial(n):
            engine=(a,b,parent,heir)[n%4]
            key='job-%d'%n
            req=unchanged[n%5]
            token,record=engine.issue(key,req)
            need(engine.consume(key,token,record)==old[n%5])
            return int(rejected(engine.consume,key,token,record))
        checked=sum(pool.map(trial,range(192)))
        need(checked==192 and not any(z.receipts for z in [a,b,parent,heir]))
    need(parent.state()==base)
    return dict(lock=LOCK,parent=base,restored=a.state(),branch_isolation=True,
                table_same_template=count,sensor_parent=first,sensor_child=second,
                fixture_story=delta,signals={'cases':len(clocks),'tracks':sorted(signals)},
                invalid_payloads=len(invalid),refused_cues=5,cas=dict(contenders=32,winners=winners),
                concurrent_consumptions=checked,replays_rejected=checked,
                hia48=dict(table_lerp=a.table.base.calls,condition_lerp=a.where.calls,
                           sequence_lerp=parent.program.calls),external_actions=0)


if __name__=='__main__':print(json.dumps(test(),sort_keys=True,indent=1,ensure_ascii=False))
