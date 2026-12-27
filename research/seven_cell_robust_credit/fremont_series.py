"""Account for all live attempts without combining partial runs into a success."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_evidence import WORDS,frames,prefix
from fremont_reference import YEARS,amount,decision,recorded,source
from scale_audit import check
from settle_observed_check import build_pin,canonical
from settle_split_check import digest


def relay_digest(stream):
    h = sha256()
    for frame in stream:
        h.update(wire(frame))
    return h.hexdigest()


def relay(item):
    state = item["status"]
    batch = item["frames"]
    check(item["year"] in YEARS and item["attempt"]>0 and 0<=batch<=32)
    check(item["ack_pairs"]==batch//4 and len(item["stamps"])==(batch+3)//4)
    check(all(map(canonical,item["stamps"])) and len(set(item["stamps"]))==len(item["stamps"]))
    if state=="complete":
        check(item["end"]==item["channel"] and not item["abort_sent"] and
              item["interrupted"] is None and canonical(item["end"]) and batch==32)
    else:
        check(state=="interrupted" and item["end"] is None and item["interrupted"] and
              item["abort_sent"] and canonical(item["channel"]))
    times = item["latency_ms"]
    if times is None:
        return None
    check(all(type(ms)==int and ms>=0 for _,ms in times))
    check(sum(tag=="wbegin" for tag,_ in times)==1)
    if state=="complete":
        for i in range(16):
            for tag in ("rr","we","rb","ws"):
                n = sum(key==tag+str(i) for key,_ in times)
                check(n==1 if tag.startswith("w") else n>=1)
        check(sum(tag=="wclose" for tag,_ in times)==1)
    return max(times,key=lambda pair:pair[1])


def totals(rows):
    return [sum(col) for col in zip(*rows,strict=True)]


def account(items):
    return {p:totals([v[p] for v in items]) for p in "ABC"}


def count(header):
    for phase,(n,h,r,c) in header.items():
        check(all(type(x)==int for x in (n,h,r,c)) and 0<=h<=n and 0<=r<=n)
        check(20*r<=c<=20*r+1000000*(n-r))
        if phase=="A":
            check(n%6==0 and h==r==n//2)


def completed(item,a,b,*,build=None):
    year = item["year"]
    check(a["role"]=="AC" and b["role"]=="B" and a["mode"]==b["mode"]==f"fremont{year}")
    check(build in (None,"reference","selector") and a["binary"]==build_pin(build))
    check(all(canonical(t) for t in (a["control"],a["protocol"],a["source"],b["source"])))
    check(a["channel"]==b["channel"]==item["channel"] and a["stamps"]==b["stamps"]==item["stamps"])
    cases = a["cases"]
    check(wire(cases)==wire(b["cases"]) and len(cases)==8)
    for p,s,u in cases:
        check(type(p)==type(s)==type(u)==int and p in (0,1) and
              (s in range(-5,6,2) if p else s==0) and u==int(s>2))
    counts = {**a["counts"],**b["counts"]}
    count(counts)
    check(set(a["counts"])=={"A","C"} and set(b["counts"])=={"B"})
    check([counts[p][0] for p in "ABC"]==[48,80,8])
    check(counts["B"][2]==5*sum(row[0] for row in cases) and
          counts["C"][2]==sum(row[2] for row in cases))
    check(5*sum(row[0] for row in cases)<=counts["B"][1]<=80-5*sum(row[0] for row in cases))
    check((counts["B"][1]-5*sum(row[0] for row in cases))%2==0)
    for arr,n in ((a["elapsed_ns"],8),(a["exchange_ns"],16),(a["roundtrip_ns"],80),(b["service_ns"],16)):
        check(len(arr)==n and all(type(t)==int and t>0 for t in arr))
    delays = []
    for i,t in enumerate(a["elapsed_ns"]):
        exchanges = a["exchange_ns"][2*i:2*i+2]
        service = b["service_ns"][2*i:2*i+2]
        check(all(u>v for u,v in zip(exchanges,service,strict=True)) and sum(exchanges)<t)
        delays.append([t,sum(exchanges),sum(service)])
    return counts,delays


def interrupted(item,a,b):
    check(a["role"]=="AC" and b["role"]=="B" and a["stopped"] and b["stopped"])
    check(item["year"]==a["year"]==b["year"] and set(a["counts"])=={"A","C"} and set(b["counts"])=={"B"})
    for r in (a,b):
        check(set(r["rows"])==set(r["counts"]) and all(map(canonical,r["rows"].values())))
    counts = {**a["counts"],**b["counts"]}
    count(counts)
    reason = a["failure"]
    i = reason["slot"]
    check(i in range(8) and reason["code"]!=0 and canonical(reason["digest"]))
    check(i*6<=counts["A"][0]<=(i+1)*6 and i<=counts["C"][0]<=i+1 and
          i*10<=reason["b_calls"]<=counts["B"][0]<=(i+1)*10)
    check(i<=item["ack_pairs"]<=i+1 and counts["B"][0]>=item["ack_pairs"]*10)
    return counts,reason


def reconstruct(root,item,a,b):
    """Offline only, after the embargo on C. Match even the charges from incomplete runs."""
    y = item["year"]
    mode = f"fremont{y}"
    ids,table,_ = source(root,y,"ABC")
    rows = {p:[] for p in "ABC"}
    blocks,messages,actual = [],[],[]
    for i,(tr,va,te) in enumerate(zip(table["A"],table["B"],table["C"],strict=True)):
        rule,s = decision(tr,va)
        desired = [1,0]*3+[rule["train"],0]*5+[rule["selected"]]
        actual.append([rule["train"],s,rule["selected"]])
        block = []
        for j,flag in enumerate(desired):
            name,index = ("A",j//2) if j<6 else ("C",0) if j==16 else ("B",(j-6)//2)
            t = table[name][i][index]
            hit = int(flag==(amount(t)>20))
            word = WORDS[flag]
            action = prefix(ids,i,j)+word
            rows[name].append([len(rows[name]),action,hit,flag,20 if flag else amount(t)])
            if name=="B":
                block.append([word,hit,"","new"])
        blocks.append(block)
        if i<len(item["stamps"]):
            stamp = item["stamps"][i]
            actions = [r[1] for r in rows["B"][-10:]]
            bits = [r[2] for r in rows["B"][-10:]]
            flags = "".join(str(r[3]) for r in rows["B"][-10:])
            code = digest(wire([mode,i,actions,stamp]))
            key = [mode,i,digest(wire([mode,i,actions,bits])),stamp]
            messages.extend([["outputs",mode,i,flags,stamp,code],["scored",*key,bits],
                             ["replayed",*key],["verified",*key]])
    check(relay_digest(messages[:item["frames"]])==item["channel"])
    if item["status"]=="complete":
        check(frames(mode,ids,blocks,item["stamps"])==(item["channel"],a["cases"]))
        check(a["cases"]==actual)
    for role in (a,b):
        for p,v in role["counts"].items():
            piece = rows[p][:v[0]]
            check(v==[len(piece),*(totals([r[2:] for r in piece]) if piece else [0]*3)])
            if item["status"]!="complete":
                check(role["rows"][p]==digest(wire(piece)))
    return actual


def report(records,root=None,*,scope=YEARS,final=True):
    seen = set()
    stamps = set()
    done = {}
    first,retries,failures,clock = [],[],[],[]
    mids,worst = [],{}
    details = {}
    for item in records:
        y,n = item["year"],item["attempt"]
        check(y in scope and 1<=n<=10 and (y,n) not in seen and y not in done)
        check(n==1 or (y,n-1) in seen)
        seen.add((y,n))
        slow = relay(item)
        tag = item["file"]
        check(tag and tag.replace("_","").isalnum())
        if slow is not None:
            worst[f"{y}.{n}"] = slow
        check(stamps.isdisjoint(item["stamps"]))
        stamps.update(item["stamps"])
        a,b = [recorded("fremont_"+side+"_"+tag+".json") for side in ("ac","b")]
        if item["status"]=="complete":
            result,delays = completed(item,a[str(y)],b[str(y)])
            clock.extend(delays)
            done[y] = n
            if n==1:
                mids.extend(delays)
            a,b = a[str(y)],b[str(y)]
        else:
            result,why = interrupted(item,a,b)
            failures.append(dict(year=y,n=n,reason=why,acks=item["ack_pairs"],cost=result))
        if root is not None:
            reconstruct(root,item,a,b)
        (first if n==1 else retries).append(result)
        details[f"{y}.{n}"] = dict(stamps=len(item["stamps"]),counts=result,channel=item["channel"])
    check(len(first)==len(scope) and all((y,1) in seen for y in scope))
    if final:
        check(set(done)==set(scope))
    def clocks(entries):
        return dict(slots=len(entries),within_4s=sum(t<=4000000000 for t,_,_ in entries),
                    sums_ns=totals(entries),max_ns=max(t for t,_,_ in entries),
                    min_ns=min(t for t,_,_ in entries))
    good = [details[f"{y}.{n}"]["counts"] for y,n in done.items()]
    return dict(attempts=details,finished=done,interrupts=failures,first=account(first),
                first_complete=clocks(mids),completed=account(good),all_complete=clocks(clock),
                retry=account(retries) if retries else {},all=account(first+retries),
                panels=len(stamps),slowest_operation_ms=worst,
                terminal_calls=27*len(clock),terminal_records=54*len(clock),
                receipts=6*len(clock)+sum(t["C"][2] for t in good),restores=2*len(clock))


if __name__=="__main__":
    attempts = recorded("fremont_relay.json")
    result = report(attempts,Path(sys.argv[1]) if len(sys.argv)>1 else None)
    print(json.dumps(result,sort_keys=True,indent=2))
