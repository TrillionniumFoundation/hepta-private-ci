import replay as v
from revsec import second

def combine():
    d,events,logs=v.inspect()
    earlier=d['probe']['commits']
    v.require([c['elapsed_ns']for c in earlier]==[6127494593,10278203360],'first durations')
    v.require([c['expired']for c in earlier]==['false','true'],'first deadlines')
    v.require(all(c['outcome']=='ok'for c in earlier),'commit returned')
    v.require('released retry publication: Invalid("discovery absolute deadline")'in logs[1],'retry publication')
    v.require('live TCP discovery against reopened directory: Invalid("discovery absolute deadline")'in logs[0],'before request')
    v.require(not any(e['stage']=='request_deadline' for e in events),'no first exchange')
    v.require([e['stage']for e in events if e['role']=='server']==['server_loop_start','ready_sent'],'ready only')
    start=next(e for e in events if e['role']=='caller' and e['sequence']=='20')
    end=next(e for e in events if e['role']=='caller' and e['sequence']=='21')
    v.require(end['deadline_ns']==start['deadline_ns']and start['remaining_ns']=='Some(9999798777)'and end['remaining_ns']=='Some(0)','caller deadline')
    d['first_overrun_ns']=earlier[-1]['elapsed_ns']-9999798777
    d['reverse'],more,raw=second(d)
    rev=d['reverse']
    v.require([row['exit'] for row in rev['attempts']]==[0,101],'second results')
    v.require('persist original directory row: Invalid("discovery absolute deadline")'in raw[0],'initial durable row')
    [write]=rev['probe']['commits']
    v.require(write['elapsed_ns']==11042987080 and write['expired']=='true'and write['outcome']=='ok','second setup write')
    v.require(len(more)==8 and more[-2]['remaining_ns']=='Some(9776526861)' and not any(e['stage']=='request_deadline'for e in more),'second budget')
    d['second_overrun_ns']=write['elapsed_ns']-9776526861
    all_events=[dict(order=key,**e)for key,items in [('first',events),('reverse',more)]for e in items]
    return d,all_events,raw
