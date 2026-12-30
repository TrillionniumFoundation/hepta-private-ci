"""Handwritten state-machine checks. No service labels are supplied to Session."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_cell.state import Session,Memory,need
from dialogue_cell import spans as X

def run():
    a=Session()
    b=Session()
    first=a.feed('USER','Add a meeting to my calendar tomorrow.')
    need(first['phase']=='first' and first['index']==4)
    a.feed('SYSTEM','What is the title of the event and when does it begin?')
    pending=a.memory
    need(pending.asked>0 and not b.memory.focus>=0)
    fill=a.feed('USER','Project lunch at 1:00 pm.')
    need(fill['phase']=='fill' and fill['index']==4)
    untouched=b.feed('USER','Project lunch at 1:00 pm.')
    need(untouched['phase']!='fill')
    weather=a.feed('USER','What is the weather in Seattle today?')
    need(weather['phase']=='switch' and weather['index']==6)
    b.feed('USER','Set an alarm for tomorrow.')
    b.feed('SYSTEM','What time should I set the alarm?')
    alert=b.feed('USER','6:30 am')
    need(alert['phase']=='fill' and alert['index']==1)
    cancel=b.feed('USER','Never mind')
    need(cancel['phase']=='cancel' and cancel['index']==-1 and b.memory.focus<0)
    need(b.feed('USER','8:00 AM')['phase']!='fill')
    c=Session()
    c.feed('USER','Set an alarm for tomorrow.')
    for _ in range(4):
        c.feed('USER','Okay')
    need(c.feed('USER','8:00 AM')['phase']!='fill')
    d=Session()
    d.feed('USER','Add a meeting to my calendar tomorrow.')
    d.feed('SYSTEM','Which restaurant would you like to book?')
    need(d.memory.focus<0)
    need(d.feed('USER','Cancel my next meeting')['phase']!='cancel')
    invalid=0
    for role,s in [('INTENT','AddEvent'),('USER',42),('USER','w '*513),('USER',{'label':'AddEvent'})]:
        before=d.memory
        try:
            d.feed(role,s)
        except ValueError:
            invalid+=1
        need(d.memory==before)
    need(invalid==4)
    need(all(type(k) is int for k in pending.__dict__.values()))
    probes=[first,fill,untouched,weather,alert,cancel]
    need(all(x['authority']=='DENY_ALL' and not x['executed'] for x in probes))
    return dict(phases=[x['phase'] for x in probes],outputs=[x['index'] for x in probes],
                invalid=invalid,authority='DENY_ALL',executed=False)

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
