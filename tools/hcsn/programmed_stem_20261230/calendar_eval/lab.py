"""Author-specified desktop form smoke cases. No personal calendar or clock."""
from pathlib import Path
import sys,json
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from bilingual.cell import draft
from bilingual_slots.strict import strict_consume
from calendar_form.contract import canonical,load,require,envelope,SCHEMA

CONTEXT=dict(now='2027-04-14T18:20:00+08:00',timezone='Asia/Shanghai')
# Repeated alarm is intentional. Queries include the empty state.
CASES=[
 '设置明天早上七点的闹钟',
 'Set an alarm at 7 am tomorrow.',
 'Create calendar event “Atlas” tomorrow from 9 am to 10 am.',
 '明天下午三点添加“复核”日程，持续四十五分钟',
 'Show my calendar tomorrow',
 '查询明天的闹钟',
 'Delete calendar event “Atlas”',
 '取消明天早上七点的闹钟',
 'Show my alarms',
 '取消日程“复核”',
 'Show my calendar tomorrow',
 'Set an alarm for tomorrow',
 '不要删除闹钟',
 'Create an event tomorrow at 9 am for an hour.',
]
ACTIONS=('added','conflict','added','added','listed','listed','removed','removed','listed','removed','listed')
VISIBLE=(1,1,2,3,2,1,2,1,0,0,0)

def build():
    output=[]
    trace=[]
    for i,text in enumerate(CASES):
        route=draft(text)
        r=strict_consume(route,text,**CONTEXT)
        trace.append(dict(row=i,task=route['task'],calls=route['hia_calls'],
                    status=r['status'],veto=r['veto'],review=r['review']))
        if r['draft'] is not None:
            require(i<len(ACTIONS))
            output.append({k:r[k] for k in ('task','status','draft','authority','executed')})
        else:
            require(i>=len(ACTIONS))
    doc=envelope(schema=SCHEMA,requests=output)
    require(len(load(canonical(doc)))==len(ACTIONS))
    require(output[0]==output[1])
    require([v['draft']['start_utc'] for v in output[:4]]==['2027-04-14T23:00:00Z']*2+
                      ['2027-04-15T01:00:00Z','2027-04-15T07:00:00Z'])
    require(output[2]['draft']['title']=='Atlas' and output[3]['draft']['title']=='复核')
    return doc,envelope(context=CONTEXT,trace=trace,sha256=sha256(canonical(doc)).hexdigest(),
                         calls=sum(v['calls'] for v in trace))

if __name__=='__main__':
    data,summary=build()
    if sys.argv[1:]==['input']:
        print(canonical(data).decode())
    elif not sys.argv[1:]:
        print(json.dumps(summary,sort_keys=True,indent=1))
    else:
        raise ValueError('unexpected inputs')
