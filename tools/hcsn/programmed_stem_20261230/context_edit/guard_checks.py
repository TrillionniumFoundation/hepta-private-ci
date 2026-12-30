"""Program-level guard checks on authored examples, with the first attempt retained."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from context_edit import guarded as E
from context_edit.checks import CASES


def run():
    pin = E.verify()
    probes = CASES + [
        ('no_object','What is my credit balance this week?',-1),
        ('no_object','我这个月还能用多少额度',-1),
        ('no_object','我這個月還能用多少額度',-1),
        ('past','I had my dental meeting yesterday',-1),
        ('past','我昨天开过会了',-1),
        ('past','我昨天開過會了',-1),
        ('counterfactual','Remind me to send an email after two hours',4),
        ('counterfactual','两小时后提醒我发邮件',4),
        ('counterfactual','兩小時後提醒我發郵件',4),
        ('fact','What does the word reminder mean?',-1),
        ('fact','提醒的定义是什么',-1),
        ('fact','提醒的定義是什麼',-1)
    ]
    records = []
    for name,text,expected in probes:
        scores,marks = E.evaluate(text)
        call = E.classify(text)
        E.need(call['index']==scores['child'] and call['authority']=='DENY_ALL')
        records.append([name,expected,scores['field'],scores['child_v1'],scores['child'],marks])
    E.need(E.verify()==pin)
    return dict(lock=pin,n=len(records),order=['name','gold','field','child_v1','child','marks'],
                correct={name:sum(row[1]==row[i] for row in records)
                         for i,name in enumerate(('field','child_v1','child'),2)},
                rows=records,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
