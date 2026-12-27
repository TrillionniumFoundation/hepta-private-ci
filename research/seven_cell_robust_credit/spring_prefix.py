"""Single-pass bounded prefix differences for validated calendar batches."""
from collections import deque
from datetime import date
from spring_native import CONFIG, NAMES, S


def prefix(table,batch,choice,op=None,cache=False):
    left,right,share=choice
    if share==16:
        left=right
    if left==right or not share:
        share=0
        right=left
        if left==NAMES[1] and op is None:
            return [table[g]*16 for _,xs in batch for _,g,_ in xs]
    width,a=CONFIG[NAMES.index(left)] or (0,4)
    other,b=CONFIG[NAMES.index(right)] or (0,4)
    t1,t2=[p*a for p in table],[p*b for p in table]
    tag1,tag2=4096*(a==16),4096*(b==16)
    mix=16-share
    total=[0]*48
    ring=deque([total]*56,maxlen=56)
    last=None
    week={}
    response=[]
    memo={}
    for stamp,xs in batch:
        day=date.fromisoformat(stamp).toordinal()
        if last is not None and day>last+1:
            ring.extend([total]*min(56,day-1-last))
        last=day
        previous=week.get(day-7)
        now=[None]*24
        week[day]=now
        if len(week)>7:
            del week[next(iter(week))]
        total=total.copy()
        before=ring[-width] if width else total
        prior=ring[-other] if other else total
        for h,g,x in xs:
            now[h]=x
            if previous and previous[h] is not None:
                total[g]+=65 if abs(x-previous[h])>20 else 1
            l=total[g]-before[g]
            if op is not None:
                r=total[g]-prior[g]
                p=table[g]
                if cache:
                    key=(p,l,r)
                    v=memo.get(key)
                    if v is None:
                        v=memo[key]=op(p,l+tag1,r+tag2,share)
                else:
                    v=op(p,l+tag1,r+tag2,share)
            else:
                v=mix*((t1[g]+(l>>6)*S)//(a+(l&63)))
                if share:
                    r=total[g]-prior[g]
                    v+=share*((t2[g]+(r>>6)*S)//(b+(r&63)))
            response.append(v)
        ring.append(total)
    return response
