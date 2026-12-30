"""Pre-holdout controls. Deliberately different dates, slot swaps, and unrelated permission."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import booking_reg_policy as m
import json

SCENES=[
("restaurant","I need a table at Canyon Star for five people on March 2, 2029 at 8:30 pm.",
 "Shall I book the table now?", "Yes, go ahead.", "May I book the hotel room now?",
 "May I repeat the reservation details?", "Shall I book the table at 7:15 pm?", "No, please do not.",
 "Yes, only if it's outdoors.", "Switch to the train instead.", "Change it to six people."),
("hotel","2030年8月22日到绿洲云杉酒店，两个人、一间房住三晚。", "我现在可以提交酒店预订吗？",
 "好的，请办理。","我可以帮您预订餐桌吗？","我可以朗读一遍预订单吗？","可以帮您预订两间房吗？",
 "不，别替我办。","只有如果能免费取消才可以。","现在改查机票吧。","请把房间数改为两间。")]


def audit():
    report=[]
    for service,user,question,yes,other,read,change,no,cond,off,move in SCENES:
        rows=[(question,yes,True),(other,yes,False),(read,yes,False),(change,yes,False),
              (question,no,False),(question,cond,False),(question,off,False),(question,move,False),
              ("",yes,False)]
        for j,(q,t,want) in enumerate(rows):
            result=m.resolve([["USER",user],["SYSTEM",q]],t)
            if result["commit"]!=want:
                report.append([service,j,result["commit"]])
    return dict(checked=len(SCENES)*9,failed=report,device_actions=0)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True))
