"""One bounded JSON request or the offline demo. Does not contact any app or service."""
from pathlib import Path
import sys,json,argparse,base64
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from seed.runtime import Stem,coded,need,pack

TABLE=dict(text='What was the lowest number of votes for Ash?',columns=['name','votes'],
           types=['text','real'],rows=[['Ash',5],['Ash',4],['Bee',2]])
FACT=dict(text='服务拂晓的终端输出哪种卡？')
ALARM=dict(text='设置闹钟 2028-02-29 08:16',timezone='UTC')
CALENDAR=dict(text='设置日历会议“项目讨论” 2027-02-01 08:15 持续30分钟',timezone='UTC')
MOTION=dict(text='jump after walk twice')
WEATHER=dict(text='check weather')


def channels(s,o,data=False):
    def item(t):
        result=dict(size=len(t.body),sha256=sha256(t.body).hexdigest(),group=t.key.hex())
        if data:result['base64']=base64.b64encode(t.body).decode()
        return result
    return {t.which:item(t) for t in s.cue(o)}


def demo():
    s=Stem()
    c=s.daughter(experimental=True)
    cases=[TABLE,FACT,ALARM,CALENDAR,MOTION,WEATHER,dict(q24=coded(1)[:,8].tolist())]
    def read(a):
        return [a.run(z)['prediction'] for z in cases]
    start=s.state()
    before=read(s)
    steps=[]
    for change in ('table','sensor_lab','fact_step','fact_step'):
        steps.append(c.advance(change,c.state()))
    after=read(c)
    signals=channels(c,ALARM)
    for _ in steps:c.advance('rollback',c.state())
    need(read(c)==before==read(s) and s.state()==start and c.state()['model']==start['model'])
    return dict(parent=start,initial=before,daughter=after,edits=steps,
                rollback=c.state(),tracks=signals,external_actions=0,authority='DENY_ALL')


def unique(pairs):
    need(len(dict(pairs))==len(pairs))
    return dict(pairs)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--demo',action='store_true')
    p.add_argument('--table-edit',action='store_true',help='apply the single selected row on a fresh fork')
    p.add_argument('--cue',choices=['digest','payload'])
    args=p.parse_args()
    if args.demo:
        if args.table_edit or args.cue:p.error('demo takes no switches')
        result=demo()
    else:
        data=sys.stdin.buffer.read(1048577)
        try:
            need(0<len(data)<=1048576)
            obj=json.loads(data.decode('utf-8'),object_pairs_hook=unique)
            need(type(obj)==dict and len(pack(obj))<=1048576)
            s=Stem()
            if args.table_edit:
                s=s.daughter(experimental=True)
                s.advance('table',s.state())
            result=s.run(obj)
            if args.cue:result['tracks']=channels(s,obj,args.cue=='payload')
        except (ValueError,TypeError,ArithmeticError,RecursionError):
            print('{"status":"rejected","external_actions":0,"authority":"DENY_ALL"}')
            return 2
    print(pack(result).decode())
    return 0


if __name__=='__main__':raise SystemExit(main())
