"""Synthetic interface and boundary checks. Inputs are generated here, never in the model."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np
if __package__:
    from . import field as s
else:
    import field as s

HERE=Path(__file__).resolve().parent
tests=[
("check my alarms",0),("list my alarms",0),("what time is my alarm set for",0),("wake me at nine",1),("delete my alarm",2),
("do I have a meeting",3),("schedule a seminar on my calendar",4),("move my meeting to noon",4),("cancel my appointments",5),
("will it rain tomorrow",6),("please set a reminder alarm for noon",1),
("请查看设置的闹铃",0),("我设定的闹钟是几点",0),("帮我设明早的闹钟",1),("关掉下午的闹钟",2),("明天有什么安排",3),("请在日历上添加活动",4),("取消这周的会议",5),("今天的气温如何",6),
("鬧鐘已經設定了嗎",0),("請加入會議到我的行事曆",4),("移除明天的會議",5),("明天要帶傘嗎",6),
("",-1),("  !!", -1),("delete my shopping list",-1),("turn off the air conditioning",-1),
("don't cancel the appointment",-1),("do not turn off the alarm",-1),("不要删除会议",-1),("请勿取消我的预约",-1),("不要设置闹钟",-1),("别删我的日程",-1),
("what public events are near me",-1),("我附近的活动",-1),("delete my list of tasks",-1),("请删除购物清单中的事项",-1),
("set an oven timer",-1),("发邮件给经理",-1),("search for news about the weather",-1),
("smoke alarm",-1),("what is an alarm",-1),("who invented the calendar",-1),("闹钟和人生日历",-1),
("the best temperature for coffee",-1),("what is the weather and my schedule",-1),
]

def verify():
    convert,index,old,w=s.assets()
    rows=[v for v,_ in tests]
    gold=np.array([v for _,v in tests],dtype="i1")
    for arm in s.ARMS:
        pred=s.predict_batch(iter(rows),arm)
        if not np.array_equal(pred,gold) or pred.dtype!=np.int8:
            raise AssertionError((arm,np.flatnonzero(pred!=gold)))
        if not np.array_equal(s.predict_batch(reversed(rows),arm)[::-1],pred):
            raise AssertionError("cross-utterance state")
        if s.predict_batch([],arm).shape!=(0,):
            raise AssertionError("empty")
    probes=["..."]+rows+["coffee "*512, "weather "*512, "闹"*512]
    for t in probes:
        x=s.encode(t)
        if not 1<=len(x)<=512 or not (np.all(np.rint(x)==x) and np.min(x)>=0 and np.max(x)<=16):
            raise AssertionError("range")
    for t in ["weather",b"data",[None],[123],["闹"*513],["!"*16385]]:
        try:
            s.predict_batch(t)
        except ValueError:
            continue
        raise AssertionError("invalid input accepted")
    try:
        s.predict_batch([],"execute")
    except ValueError:
        pass
    else:
        raise AssertionError("unsupported mode")
    return dict(version=s.VERSION,arms=s.ARMS,synthetic=len(tests),
        support=int((gold>=0).sum()),negative=int((gold<0).sum()),
        addresses=len(index),features=len(s.load()["groups"]),longest=max(map(len,index)),
        script_entries=len(convert),malformed_batches=6,authority="DENY_ALL",executed=False,
        source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
                           ("field.py","parameters.py","WEIGHTS.json","check.py")})


if __name__=="__main__":
    record=(json.dumps(verify(),sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    output=HERE/"CHECK.json"
    if sys.argv[1:]==["--save"]:
        with output.open("xb") as f:
            f.write(record)
    elif output.read_bytes()!=record:
        raise AssertionError("synthetic replay drift")
    print(record.decode())
