"""Handwritten role swaps. Created after both model locks. No natural records."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_state import model as M,safe as C,source as S
from context_transfer.model import need
from collections import Counter


def run():
    names=('edited','explicit','anchor','revised','precise')
    tally={m:Counter() for m in names}
    for clock in ('3 pm','4:20 pm','noon','18:20'):
        for title in ('Project review','Reading circle'):
            text='Add an event called "'+title+'" to my calendar at '+clock+'.'
            # Neither location nor day has been requested or approved for the new event.
            for speaker in ('USER','SYSTEM'):
                for clear in (False,True):
                    for m in names:
                        tally[m]['cleared' if clear else 'uncleared']+=1
                    rows=[]
                    for day,address in [('Friday','14 Oak Street'),('Monday','26 Birch Road')]:
                        history=((speaker,'The hotel is available on '+day+' at '+address+'.'),)
                        if clear:
                            history+=(('USER','Never mind.'),)
                        old=M.prior.run(history,text)
                        base=M.run(history,text,old)
                        both=base|C.prediction(history,text,old,base)
                        public=C.review(history,text)
                        need(public['fields']==both['revised'][1] and not public['executed'])
                        need(not public['confirmed'] and public['authority']=='DENY_ALL')
                        turns=(*history,('USER',text))
                        converted={}
                        for m in names:
                            proposed=[]
                            for p in both[m][1]:
                                if not p:
                                    proposed.append(None)
                                else:
                                    j,a,b=p[:3]
                                    proposed.append(turns[j][1][a:b])
                            converted[m]=tuple(proposed)
                        rows.append(converted)
                    for m in names:
                        before,after=[v[m] for v in rows]
                        linked=bool(before[0]!=after[0] and before[3]!=after[3])
                        full=bool(all(before) and all(after))
                        field='cleared' if clear else 'uncleared'
                        tally[m][field+'_changed_both']+=int(linked)
                        tally[m][field+'_two_complete']+=int(full)
                        if clear:
                            need(not linked)
    return dict(modes=tally,authority='DENY_ALL',executed=False)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True))
