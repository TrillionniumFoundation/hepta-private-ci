from heapq import heappush,heappop
from prefix import root
from ..direct_lag_range.sweep import HOUR,clocks
from ..direct_repeated.study import IDS,check,bit
from ..direct_queue.replay import LAGS
from ..direct_reserve_choice.execute import schedule


def rotate(dates,anchor,leader,count,offset=0):
    check(0<=count<=len(dates) and 0<=offset<len(dates),"rotation")
    return tuple(leader if (j-offset)%len(dates)<count else anchor for j in range(len(dates)))


def walk(tasks,times,rate,keyed,anchor,d):
    n,s = [0]*3,[0]*3
    local = {k:([0]*3,[0]*3) for k in tasks} if keyed else {}
    heap,path,updates = [],[],[]
    high,remaining = HOUR,5
    for j,(now,k,t,ends) in enumerate(times):
        while d is not None and heap and heap[0][0]+d<=now:
            end,issued,owner,trial,i = heappop(heap)
            z = bit(tasks[owner][i][trial])
            high = min(high,now-end)
            n[i] += 1
            s[i] += z
            if keyed:
                local[owner][0][i] += 1
                local[owner][1][i] += z
            updates.append((j,issued,z))
        a,b,proposal = -1,1,None
        for i in IDS:
            p = rate[i]
            u = p.numerator+p.denominator*(s[i]+(local[k][1][i] if keyed else 0))
            v = p.denominator*(1+n[i]+(local[k][0][i] if keyed else 0))
            if u*b>a*v:
                a,b,proposal = u,v,i
        chosen = proposal if remaining else anchor
        remaining -= int(chosen!=anchor)
        check(remaining>=0,"reserve")
        heappush(heap,(ends[chosen],j,k,t,chosen))
        path.append(chosen)
    return high,tuple(path),tuple(updates)


def collect(tasks,dates,prior,keyed,anchor,previous,mode):
    times = clocks(dates)
    start,rows = 0,[]
    bound = 1+len(times)*(len(times)-1)*3//2
    while start<=HOUR:
        record = walk(tasks,times,prior,keyed,anchor,start)
        check(start<=record[0]<=HOUR,"continuous sweep")
        rows.append(record)
        start = record[0]+1
    check(len(rows)<=bound,"boundaries")
    lost = walk(tasks,times,prior,keyed,anchor,None)
    for lag in LAGS:
        info,h,choices,events = schedule(tasks,dates,prior,keyed,lag,anchor,60,False)
        name = f"{mode}/{lag}/60/no_credit"
        check(h==previous["roots"][name] and list(info.values())==previous["counts"][name],
              "frozen prior")
        _,path,updates = lost if lag is None else next(item for item in rows if item[0]>=lag*1000000)
        check(tuple(c[2] for c in choices)==path,"prior selections")
        check(tuple(e[3] for e in events if e[0])==tuple(row[2] for row in updates),"prior feedback")
    return rows,lost


def generate(tasks,dates,fitted,anchor,previous):
    controls = {str(v):rotate(dates,anchor,fitted["order"][0],v) for v in range(6)}
    rotations = [rotate(dates,anchor,fitted["order"][0],5,o) for o in range(len(dates))]
    freeze = dict(controls=root(controls),rotations=root(rotations))
    policies = {}
    for mode,keyed in (("global",False),("keyed",True)):
        rows,lost = collect(tasks,dates,fitted["rate"],keyed,anchor,previous,mode)
        policies[mode] = (rows,lost)
        freeze[mode] = dict(intervals=len(rows),paths=len({r[1] for r in rows}),
                            all_records=root(rows),missing=root(lost))
        check(lost[1]==controls["5"],"loss equivalence")
    return freeze,(controls,rotations,policies)
