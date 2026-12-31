"""Bounded exact signed rational chains on the v9 integer controller."""
from pathlib import Path
import re
import sys
import threading
from typing import NamedTuple

HERE=Path(__file__).resolve().parent
if str(HERE) not in sys.path:sys.path.insert(0,str(HERE))
from integer_kernel import IntegerMachine,Refuse,position,split_decimal

PAIR=re.compile(r"(-?)(0|[1-9][0-9]{0,63})/(-?)(0|[1-9][0-9]{0,63})")
OPS=("add","sub","diff","mul","div","rdiv")
MAX=64


class Value(NamedTuple):
    negative:bool
    top:str
    bottom:str

    def text(self):
        body=self.top if self.bottom=="1" else self.top+"/"+self.bottom
        return ("-" if self.negative else "")+body


class FractionCell:
    def __init__(self,deps,checkpoint=None,*,base=None):
        self._engine=IntegerMachine(deps,checkpoint,base)
        self.identity=dict(self._engine.identity)
        self._lock=threading.RLock()
        self._counts=self._engine.counts
        self._last_batch=None
        self.last_status=None

    def close(self):
        with self._lock:self._engine=None

    def __enter__(self):return self

    def __exit__(self,*args):self.close()

    def _gcd(self,n,d):
        self._counts["gcd"]+=1
        a,b=n,d
        # 129 decimal digits fit below 2^429. After at most one initial
        # swap, each pair of divisions halves the larger bound or better.
        for _ in range(900):
            if b=="0":return a
            if b=="1":return b
            _,r=self._engine.div(a,b)
            self._counts["euclidean_divisions"]+=1
            a,b=b,r
        raise Refuse("native")

    def _reduce(self,negative,n,d):
        if d=="0":raise Refuse("zero")
        if n=="0":return Value(False,"0","1")
        if d!="1":
            g=self._gcd(n,d)
            if g!="1":
                n,nrem=self._engine.div(n,g)
                d,drem=self._engine.div(d,g)
                if nrem!="0" or drem!="0":raise Refuse("native")
        if max(len(n),len(d))>MAX:raise Refuse("capacity")
        return Value(bool(negative),n,d)

    def _parse(self,s):
        if type(s) is not str or not 1<=len(s)<=131:raise Refuse("invalid")
        match=PAIR.fullmatch(s)
        if match:return self._reduce(match[1]!=match[3],match[2],match[4])
        negative=s.startswith("-")
        parsed=split_decimal(s[1:] if negative else s)
        if parsed is None:raise Refuse("invalid")
        n,scale=parsed
        return self._reduce(negative,n,"1"+"0"*scale)

    def _apply(self,kind,x,y):
        self._counts["rational_nodes"]+=1
        h=self._engine
        if kind=="rdiv":x,y=y,x;kind="div"
        if kind=="div" and y.top=="0":raise Refuse("zero")
        if kind in ("mul","div"):
            top,bot=(y.top,y.bottom) if kind=="mul" else (y.bottom,y.top)
            return self._reduce(x.negative!=y.negative,h.mul(x.top,top),h.mul(x.bottom,bot))
        if kind not in ("add","sub","diff"):raise Refuse("invalid")
        a=h.mul(x.top,y.bottom)
        b=h.mul(y.top,x.bottom)
        d=h.mul(x.bottom,y.bottom)
        sign=x.negative
        if x.negative==(y.negative^(kind!="add")):
            n=h.add(a,b)
        else:
            n,flip=h.sub(a,b)
            sign=sign!=flip
        return self._reduce(False if kind=="diff" else sign,n,d)

    def _visit(self,tree,remaining,depth):
        if type(tree) is str:return self._parse(tree)
        if (depth>=12 or remaining[0]<=0 or type(tree) not in (list,tuple) or len(tree)!=3
                or type(tree[0]) is not str or tree[0] not in OPS):
            raise Refuse("invalid")
        remaining[0]-=1
        try:
            x=self._visit(tree[1],remaining,depth+1)
            y=self._visit(tree[2],remaining,depth+1)
        except Refuse:
            self._counts["skipped_nodes"]+=1
            raise
        return self._apply(tree[0],x,y)

    def _execute(self,fn,*args):
        with self._lock:
            if self._engine is None:raise RuntimeError("closed")
            self._counts["calls"]+=1
            try:
                value=fn(*args)
            except Refuse as exc:
                self.last_status=exc.args[0]
                self._counts[self.last_status]+=1
                return None
            self.last_status="ok";self._counts["ok"]+=1
            return value

    def run(self,op,x,y):
        def invoke():
            if type(op) is not str or op not in OPS:raise Refuse("invalid")
            return self._apply(op,self._parse(x),self._parse(y)).text()
        return self._execute(invoke)

    def canonical(self,s):
        return self._execute(lambda:self._parse(s).text())

    def evaluate(self,tree):
        return self._execute(lambda:self._visit(tree,[63],0).text())

    def divmod(self,x,y):
        """Euclidean convention, for either divisor sign: x = q*y + r, 0 <= r < |y|."""
        def invoke():
            a,b=self._parse(x),self._parse(y)
            if b.top=="0":raise Refuse("zero")
            h=self._engine
            num=h.mul(a.top,b.bottom)
            den=h.mul(a.bottom,b.top)
            q,r=h.div(num,den)
            if a.negative and r!="0":
                q=h.add(q,"1")
                r,bad=h.sub(den,r)
                if bad:raise Refuse("native")
            quotient=self._reduce(a.negative!=b.negative,q,"1")
            left=self._reduce(False,r,h.mul(a.bottom,b.bottom))
            return quotient.text(),left.text()
        return self._execute(invoke)

    def as_decimal(self,s):
        """Exact final display only, never rounds a rational or changes the current expression."""
        def invoke():
            x=self._parse(s)
            n,r=self._engine.div(x.top+"0"*63,x.bottom)
            if r!="0":raise Refuse("nondecimal")
            out=position(n,63)
            if split_decimal(out) is None:raise Refuse("capacity")
            return ("-" if x.negative else "")+out
        return self._execute(invoke)

    def batch(self,rows):
        with self._lock:
            first=self._counts.copy()
            results=[self.run(*row) if type(row) in (tuple,list) and len(row)==3
                     else self.run(None,None,None) for row in rows]
            self._last_batch=self._counts-first
            return results

    def stats(self):
        def summarize(counter):
            fields=("calls","ok","rational_nodes","skipped_nodes","gcd","euclidean_divisions",
                    "invalid","capacity","zero","native","nondecimal","add","sub","mul","div",
                    "digit_add","digit_sub","digit_mul")
            return {k:counter[k] for k in fields}
        with self._lock:
            return {**summarize(self._counts),"last_status":self.last_status,
                    "last_batch":None if self._last_batch is None else summarize(self._last_batch)}
