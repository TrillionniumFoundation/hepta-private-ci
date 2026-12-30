"""Fixed synthetic counterfactuals. Inputs here are authored, never taken from a dataset."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from context_edit import context as E

CASES = [
   ('recipient','Remind me to order rice tomorrow',4),
   ('recipient','明天提醒我去买咖啡',4),
   ('recipient','明天提醒我去買咖啡',4),
   ('negated','Do not remind me to order rice tomorrow',-1),
   ('negated','明天不要提醒我去买咖啡',-1),
   ('negated','明天別提醒我去買咖啡',-1),
   ('outside','Order rice tomorrow',-1),
   ('outside','明天去买咖啡',-1),
   ('outside','明天去買咖啡',-1),
   ('inspect','When is my next meeting?',3),
   ('inspect','我的下次会议是几点',3),
   ('inspect','我的下次會議是幾點',3),
   ('declare','Add a meeting to my calendar tomorrow',4),
   ('declare','明天在我的日历里添加一个会议',4),
   ('declare','明天在我的日曆裡添加一個會議',4),
   ('other_object','Set my morning alarm',1),
   ('other_object','设置我的早晨闹钟',1),
   ('other_object','設定我的早晨鬧鐘',1),
   ('public','Are there any events near me this weekend?',-1),
   ('public','周末附近有什么活动',-1),
   ('public','週末附近有什麼活動',-1),
   ('erase','Delete my upcoming meeting',5),
   ('erase','取消我的下次会议',5),
   ('erase','取消我的下次會議',5)
]


def run():
    lock=E.verify()
    records=[]
    for name,text,expected in CASES:
        row,marks=E.evaluate(text)
        call=E.classify(text)
        E.need(call['authority']=='DENY_ALL' and call['index']==row['child'])
        records.append([name,expected,row['field'],row['unscoped'],row['child'],marks])
    for bad in [None,23,False,'x '*513]:
        try:
            E.classify(bad)
        except ValueError:
            continue
        raise ValueError('unsupported request')
    E.need(E.verify()==lock)
    return dict(lock=lock, authority='DENY_ALL', invalid=4,
                format=['case','expected','field','unscoped','child','marks'],
                correct={name:sum(row[1]==row[i] for row in records)
                         for i,name in enumerate(('field','unscoped','child'),2)},
                rows=records)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
