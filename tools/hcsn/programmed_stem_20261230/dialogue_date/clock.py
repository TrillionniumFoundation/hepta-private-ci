"""Integer calendar decoder. A full Gregorian cycle, inclusive 1800..2199."""
import re,sys,json,math
from pathlib import Path
from datetime import date,timedelta
from bisect import bisect_right
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
import hia_theta as theta
W=json.loads((ROOT/'ROWS.json').read_text())
MONTH=W['months']
DAY=W['days']
LOW=W['minyear']
HIGH=W['maxyear']
FN=theta._native_lerp()
CALLS=0
def guard(x):
    if not x:raise ValueError('calendar input or equality failure')
def prod(n,w):
    global CALLS
    guard(type(n)==type(w)==int and 0<=n<=4096 and 0<=w<=4096)
    u=FN(0,n<<12,w<<12)
    CALLS+=1
    guard(u==n*w)
    return u
def leap(y):return int(y%4==0 and (y%100!=0 or y%400==0))
def years(y):
    z=y-1
    return prod(z,365)+z//4-z//100+z//400
Y0=[years(y) for y in range(LOW,HIGH+2)]
M0=[[sum(DAY[:m])+int(m>=2)*b for m in range(13)] for b in range(2)]
def ordinal(x):
    y,m,d=x
    guard(LOW<=y<=HIGH and 1<=m<=12 and 0<d<=DAY[m-1]+int(m==2)*leap(y))
    return years(y)+M0[leap(y)][m-1]+d-1
def cells(x):
    guard(Y0[0]<=x<Y0[-1])
    i=bisect_right(Y0,x)-1
    y=LOW+i
    u=x-Y0[i]
    v=M0[leap(y)]
    j=bisect_right(v,u)-1
    return y,j+1,1+u-v[j]
def stamp(s):
    m=re.search(r'\b([0-9]{1,2}) ([A-Za-z]+), ([0-9]{4})$',s)
    guard(m)
    day,month,y=m.groups()
    x=(int(y),MONTH.index(month.title())+1,int(day))
    guard(cells(ordinal(x))==x)
    return x
def decode(x,n,unit,backend='hia'):
    y,m,d=x
    guard(type(n)==int and abs(n)<=4096 and unit in W['span'])
    if backend=='hia':
        shift=prod(abs(n),W['span'][unit])*(1 if n>=0 else -1)
        if unit in ('month','year'):
            q=prod(y-LOW,12)+m-1+shift
            a,r=divmod(q,12)
            guard(LOW<=LOW+a<=HIGH)
            return LOW+a,r+1,1
        return cells(ordinal(x)+shift)
    guard(backend=='direct')
    t=date(y,m,d)
    if unit in ('month','year'):
        years,months=divmod(t.month-1+n*(12 if unit=='year' else 1),12)
        s=t.replace(year=t.year+years,month=1+months,day=1)
    else:s=t+timedelta(days=n*dict(day=1,week=7,fortnight=14)[unit])
    return s.year,s.month,s.day
def cycle():
    start=CALLS
    seen=shift=0
    for k in range(Y0[0],Y0[-1]):
        x=cells(k)
        guard(ordinal(x)==k and date(*x).toordinal()==k+1)
        seen+=1
        for sign,unit in ((1,'day'),(-1,'day'),(-1,'week'),(1,'month'),(-1,'month'),(-1,'year')):
            expected=decode(x,sign,unit,'direct')
            if LOW<=expected[0]<=HIGH:
                guard(decode(x,sign,unit)==expected)
                shift+=1
    guard(seen==146097)
    return dict(inverse=seen,shift=shift,calls=CALLS-start,source_calls=len(Y0),invalid=invalid())
def invalid():
    n=0
    for d in ((1900,2,29),(2000,2,30),(2100,2,29),(2023,13,1),(2200,1,1),(1799,12,31)):
        try:ordinal(d)
        except ValueError:n+=1
    guard(n==6)
    return n
if __name__=='__main__':print(json.dumps(cycle(),indent=1,sort_keys=True))
