"""Rebuild all paired protocol digests offline, without reopening private scoring material."""
from hashlib import sha256
import json
import sys

from cache_tasks import encoded,require
from panel_compare import load,records,YEARS
from settle_store import token

EPOCH = "40e09e6735f7b5e63761c60795ee4ca52325da63000000000000000000000001"


def verify():
    q,r,a,b = (load("score_readback_"+k) for k in ("requests","replies","ac","b"))
    require(len(q)==len(r)==a["recorded"]==a["cached"]==96 and a["receipts"]==960,"count")
    require(a["requests"]==b["requests"]==token(encoded(q)),"requests")
    require(a["answers"]==b["answers"]==token(encoded(r)),"replies")
    require(a["rejected"]==576 and len(a["channels"])==12,"trials")
    require(b["interruptions"]==[[2013,False,"ready",114,0,0],[2013,True,"intent",92,3,2]],"cuts")
    ac = records("paired_single","ac")
    peer = records("paired_single","b")
    reads,one,two,tests = 0,0,0,0
    seen = set()
    for i,(year,row,left,right) in enumerate(zip(YEARS,b["years"],ac,peer,strict=True)):
        require(row["year"]==year and row["slots"]==row["committed"]==8 and row["cold"]==16,"cold")
        require(row["checks"]==48,"negative")
        channel = sha256()
        paid = 0
        for j in range(8):
            u,v = q[8*i+j],r[8*i+j]
            require(u[0]==v[0]==EPOCH,"scope")
            x,y = u[1],v[1]
            mode = "fremont"+str(year)
            require(x[:3]==["outputs",mode,j] and y[:3]==["scored",mode,j],"pair")
            require(x[3] in ("00"*5,"10"*5) and type(y[5])==list and len(y[5])==10,"valid")
            require(all(type(t)==int and t in (0,1) for t in y[5]),"score")
            require(x[4]==y[4]==left["result"]["stamps"][j]==right["result"]["stamps"][j] and
                    x[4] not in seen,"stamp")
            seen.add(x[4])
            key = y[1:-1]
            for item in (x,y,["replayed",*key],["verified",*key]):
                channel.update(encoded(item))
            paid += x[3].count("1")
        require(channel.hexdigest()==left["result"]["channel"]==right["result"]["channel"]==
                a["channels"][i],"protocol")
        require(row["reads"]==paid==5*row["batches"]==5*len(right["payments"]),"debits")
        reads += paid
        one += row["committed"]
        two += row["cold"]
        tests += row["checks"]
    require((reads,one,two,tests)==(195,96,192,576),"totals")
    return dict(score_exits=one,cold_queries=two,paid_reads=reads,reject_ac=a["rejected"],
                reject_b=tests,channels=len(a["channels"]),c_execution=False)


if __name__=="__main__":
    sys.stdout.buffer.write(encoded(verify()))
