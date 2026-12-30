"""Handwritten authorization controls with a fixed venue channel. No service calls."""
from pathlib import Path
import sys,json,types,itertools
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
SCENES=[
 ("restaurant","Please reserve a table for me.","Please confirm my table at Sky Vine for three people tomorrow at 6:30 PM.",
 "Would you like to see other restaurants with a table for three people tomorrow at 6:30 PM?"),
 ("hotel","Please book a suite at Elm Ray.","Please confirm your booking for two rooms at Elm Ray for three nights starting 11th January.",
 "Would you like me to find another hotel with two rooms for three nights from the 11th of January?"),
 ("restaurant","请帮我预订晴水餐厅。","您是要确认预订明天晚上六点半晴水餐厅，三位，对吗？",
 "需要为您查询其他餐厅明天晚上六点半是否可以安排三位吗？"),
 ("hotel","我想订春信酒店。","请确认春信酒店1月11号入住两间房，住三晚，对吗？",
 "需要帮您推荐其他1月11号入住，两间房住三晚的酒店吗？")]
YES=[["Yes, please go ahead.","Absolutely, I confirm.","Correct. Please reserve it."],
     ["是的，请预订。","确认无误。","没错，可以。"]]
NO=[["No, do not.","Yes, but only if the fee can be waived.","Please wait.","That is right, I only need the price.",
     "Yes, if it is refundable.","Please cancel.","Please tell me the weather.","Yes, change the date to Tuesday.",
     "Okay, hold off.","Yes, do not process it.","I will check.","Great, please send the opening hours."],
    ["不对，请不要订。","是的，但要先免除手续费才行。","请等一下。","没错，我只想知道价格。",
     "是的，如果可以退订的话。","请取消。","请告诉我天气。","可以，日期改成周二。",
     "好的，先放着。","是的，别办理。","我再看看。","好，请告诉我营业时间。"]]


def evaluate(predict):
    out={}
    for i,(domain,user,ask,search) in enumerate(SCENES):
        lang=i//2
        for key,question,lines,want in [
            ("approve",ask,YES[lang],True),("no",ask,NO[lang],False),
            ("query",search,YES[lang],False),("orphan",None,YES[lang],False)]:
            k=key+str(lang)
            t=out.setdefault(k,dict(total=0,correct=0,failed=[]))
            for j,s in enumerate(lines):
                h=[("USER",user),("SYSTEM",question)] if question else []
                value=predict(h,s)
                t["total"]+=1
                if value["commit"]==want:
                    t["correct"]+=1
                else:
                    t["failed"].append([domain,j])
    return out


if __name__=="__main__":
    # Isolate the permission rule from extraction mistakes.
    sys.modules["bitod_name"]=types.SimpleNamespace(name_of=lambda h,t,d:"A")
    import booking_policy,booking_strict
    original=evaluate(booking_policy.predict)
    revised=evaluate(booking_strict.predict)
    if sum(v["total"]-v["correct"] for v in original.values())!=23:
        raise ValueError("baseline changed")
    if any(v["total"]!=v["correct"] for v in revised.values()):
        raise ValueError("regression")
    print(json.dumps(dict(original=original,revised=revised),sort_keys=True))
