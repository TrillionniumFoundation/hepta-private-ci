"""Small-domain exhaustive checks, argument boundaries and deliberately missing responses."""
from contextlib import redirect_stdout
import io
from itertools import product
import json
from pathlib import Path
import sys

from duty_live import Native,Decisions
from duty_score import serve
from sense_prepare import check,digest
from sharp import INVALID,Kernel


def negative():
    # Requests past a prefix, duplicate reports, repeat primary and invalid direction.
    base = [[0,0,1,-1]]
    cases = [[[0,0,0,-1]],[[0,1,0,-1]],[[0,0,0,0]]]
    cases.extend(base+[row] for row in ([0,0,1,0],[0,0,0,1],[0,0,1,-1],[0,2,0,-1],
                                        [1,0,1,-1],[0,0,0,False],[0,4,0,0]))
    cases.append(base+[[0,0,0,0],[0,0,0,0]])
    first = [[0,i,1,-1] for i in range(6)]
    cases.extend([first+[[0,6,0,-1]],first+[[0,3,0,0]]])
    for sequence in cases:
        buf = io.StringIO()
        old = sys.stdin
        sys.stdin = io.StringIO("".join(json.dumps(x)+"\n" for x in sequence))
        try:
            with redirect_stdout(buf):
                serve([[[[0,1]] for _ in range(7)]],[[[1] for _ in range(7)]],[[0,1]])
            raise AssertionError
        except ValueError:
            check(len(buf.getvalue().splitlines())==len(sequence)-1,"refuse exactly bad item")
        finally:
            sys.stdin = old
    return len(cases)


def tests(credit,folder):
    api = Native(folder)
    bound = Kernel(credit)
    n,m,p=0,0,0
    try:
        for q,u in [(0,0),(1,0),(1,1)]:
            for i in range(4):
                x,y = 2+q+u,5-q-u
                want = [x+y,q*y+(2-q)*x,u*y+(1-u)*x,x+y][i]
                check(api.call("factor",q,i)==want,"formula")
        top = 4*7*10000*128**4
        for a,b,c,d in product([0,1,2,3,10000,top,top+1,INVALID],repeat=4):
            z = api.ops["duty_decide"](a,b,c,d)
            expect = INVALID if a>b or c>d or max(b,d)>top else 1 if a>d else 0 if b<=c else 2
            check(z==expect,"judgement")
            n += 1
        for k in range(1,129):
            for total,mul,c in product([0,1,k*10000-1,k*10000,k*10000+1,INVALID],
                                       [0,1,3,128**3,128**3+1,INVALID],range(9)):
                z = api.ops["duty_term"](total,k,mul,c)
                valid = total<=k*10000 and 1<=mul<=128**3 and 1<=c<=7
                check(z==(total*mul*c if valid else INVALID),"term")
                m += 1
        for v in (0,129,INVALID):
            check(api.ops["duty_term"](0,v,1,1)==INVALID,"count")
        for q,i in [(2,0),(0,4),(INVALID,0),(1,INVALID)]:
            check(api.ops["duty_factor"](q,i)==INVALID,"bad factor")
        for prices in product(range(-3,4),repeat=4):
            a,b,c,f = prices
            q = int(a>0)
            u = int(q and b>0)
            right = a+q*b+u*c+f
            left = a+(2-q)*b+(1-u)*c+f
            value = sum(api.call("factor",q,j)*v for j,v in enumerate(prices))
            check(right*(5-q-u)+left*(2+q+u)==value,"algebraic comparison")
            p += 1
        class Unavailable:
            def ask(self,path,slot,role,pos,count):
                if pos==-1:
                    return [6666]
                raise LookupError
        # One partial match permits an alternative score below or above the observed score.
        trace = Decisions(0,"width",Unavailable(),[[[3,1]]],[0,1],api,bound)
        try:
            trace.run()
            raise AssertionError("approved without response")
        except LookupError:
            check(len(trace.book)==1 and trace.events[-1][-1]==2 and not trace.asked,"stop before action")
        return dict(ternary=n,terms=m,algebra=p,bad_requests=negative(),unavailable="stopped",
                    source=digest(Path(__file__)))
    finally:
        api.close()
        bound.close()


if __name__=="__main__":
    print(json.dumps(tests(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
