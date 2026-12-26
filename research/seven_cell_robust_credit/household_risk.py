"""Corresponding integer risks for all six views at a fixed information budget."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import sys

from meter_source import check,packed
from quarter_bare import mapped

LOCK = "676483fd5c8eb2dd778e6b91cc1e7df1ac85abe92000cc4f9b0e4d020d29de75"


def route(panel,gepa,weight,kernel):
    check(len(panel)==6 and gepa in panel and type(weight)==int and 0<=weight<=4,"decision")
    risks = {}
    for name,values in panel.items():
        check(len(values)==74 and all(type(x)==int and 0<=x<=1000000 for x in values),"panel")
        total = sum(values)
        out = []
        for i in range(37):
            local = values[i]+values[i+37]
            value = kernel(local,total-local,weight)
            check(value==36*weight*local+(4-weight)*(total-local),"integer agreement")
            out.append(value)
        risks[name] = out
    choices = [min(panel,key=lambda a:(risks[a][i],a!=gepa)) for i in range(37)]
    return choices,sha256(packed(risks)).hexdigest()


def test(folder):
    handles = []
    cases = 0
    try:
        fn = mapped(folder,LOCK,"household",handles)["household_risk"]
        for x,y,k in product((0,1,1000000,1999999,2000000),(0,1,36000000,71999999,72000000),range(5)):
            check(fn(x,y,k)==k*36*x+(4-k)*y,"boundary")
            cases += 1
        bad = 2**64-1
        invalid = [(2000001,0,0),(0,72000001,4),(0,0,5),(bad,1,1),(0,bad,4),(0,1,bad)]
        check(all(fn(*q)==bad for q in invalid),"invalid")
        panel = {str(i):[0]*74 for i in range(6)}
        for k in range(5):
            check(route(panel,"5",k,fn)[0]==["5"]*37,"retain tie")
        panel["5"][0] = 1
        check(route(panel,"5",0,fn)[0]==["5"]+["0"]*36,"omit self")
        check(route(panel,"5",4,fn)[0]==["0"]+["5"]*36,"self only")
        for i,row in enumerate(panel.values()):
            row[:] = [(31+i)*(j+7)%41 for j in range(74)]
        picks = []
        for k in range(5):
            r,digest = route(panel,"4",k,fn)
            for i,name in enumerate(r):
                def compare(arm):
                    s = sum((k*36 if j%37==i else 4-k)*v for j,v in enumerate(panel[arm]))
                    return s,arm!="4",int(arm)
                check(name==min(panel,key=compare),"direct sum")
            picks.append(dict(calls=222,counts=dict(Counter(r)),digest=digest))
        return dict(native=LOCK,boundaries=cases,rejected=len(invalid),ties=5,extreme=2,tests=picks)
    finally:
        while handles:
            os.close(handles.pop())


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=2))
