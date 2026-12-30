"""Compile one predicted value into two distinct reversible local sessions."""
from bilingual.cell import draft
from bilingual_slots.strict import strict_consume, StrictSandbox
from digit_pipeline.pipeline import check,encode,tag

CONTEXT=dict(now='2027-04-14T18:20:00+08:00',timezone='Asia/Shanghai')


def exercise(d,lang):
    check(type(d) is int and 0<=d<=9 and lang in ('en','zh'))
    clock=f'07:0{d}'
    expected=f'2027-04-14T23:0{d}:00Z'
    text=((f'Set an alarm at 7:0{d} am tomorrow.' if lang=='en' else f'设置明天{clock}的闹钟'),
          f'Show my alarms tomorrow at {clock}', f'Delete my alarm for {clock} tomorrow')
    box=StrictSandbox()
    trace=[]
    for j,s in enumerate(text):
        packet=draft(s)
        value=strict_consume(packet,s,**CONTEXT)
        check(packet['task']=='alarm_'+('set','query','remove')[j] and
              value['status']=='draft' and value['draft']['start_utc']==expected)
        result=box.step(packet['task'],s,request=j+1,rev=min(j,1),**CONTEXT)
        check(result['status']==('simulated_add','simulated_query','simulated_remove')[j])
        if j==0:
            first=result['record']
            check(first['object']=='alarm' and first['start_utc']==expected)
        elif j==1:
            check(result['records']==[first])
        else:
            check(result['id']==first['id'] and box.snapshot()['records']==[])
        trace.append(result)
    for j,records in enumerate(([first],[])):
        trace.append(box.undo(request=j+4,rev=j+2))
        check(trace[-1]['status']=='undone' and box.snapshot()['records']==records)
    return tag(encode(trace))
