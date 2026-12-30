"""Read only the current calculator LCD. The controller never sees the answer key."""
from live import *
from policy import Controller,Decline,RULES
import re


def glyphs(image):
    xs=[k for k in range(len(image[0])) if any(row[k] for row in image)]
    groups=[]
    for x in xs:
        if not groups or x>groups[-1][-1]+1:
            groups.append([])
        groups[-1].append(x)
    symbols=[]
    for g in groups:
        data=tuple(tuple(row[g[0]:g[-1]+1]) for row in image)
        symbols.append(tuple(r for r in data if any(r)))
    return tuple(symbols)


class LCD:
    def __init__(self,session):
        self.code={}
        self.n=0
        for digit in "0123456789":
            session.press("AC")
            session.press(digit)
            cells=glyphs(session.capture())
            check(len(cells)==1 and session.selection()==digit,"digit calibration")
            self.code[cells[0]]=digit
        for k in ("AC","1","-","2","="):
            session.press(k)
        cells=glyphs(session.capture())
        check(len(cells)==2 and session.selection()=="-1" and self.code[cells[1]]=="1","minus calibration")
        self.code[cells[0]]="-"
        check(len(self.code)==11,"glyph collision")
        self.fingerprint=sha(json.dumps(sorted((v,k) for k,v in self.code.items())).encode())

    def read(self,session):
        cells=glyphs(session.capture())
        out="".join(self.code.get(c,"?") for c in cells)
        txt=session.selection()
        check(re.fullmatch("-?[0-9]+",out) and out==txt,"LCD and private selection disagree")
        self.n+=1
        return int(out)


def pointer_over(p,w):
    p.check_point(w)
    fn=sig(ct.CDLL("libX11.so.6"),"XQueryPointer",I,V,W,V,V,V,V,V,V,V)
    root=W()
    child=W()
    x0,y0,x,y,mask=I(),I(),I(),I(),U()
    ok=fn(p.d,w[1],*(ct.byref(a) for a in (root,child,x0,y0,x,y,mask)))
    return bool(ok and root.value==p.root and 0<=x.value<w[2] and 0<=y.value<w[3])


class Mismatch(Exception):
    pass


class Executor:
    def __init__(self,p,reader):
        self.p=p
        self.reader=reader

    def run(self,ctrl,query,*,inject=None,ack=False,recover=True):
        # The UI accepts only a fixed calculator alphabet. No command interpolation.
        try:
            sequence,condition=ctrl.parse(query)
        except Decline:
            return dict(outcome="refusal",events=[],presses=0)
        trace=[]
        branches=[]
        base=self.p.presses
        reason=[]
        def stage(keys,attempt,count):
            operand=""
            for k in keys:
                check(k in "0123456789+-*/()=","alphabet")
                count+=1
                check(count<=RULES["max_keys"],"length")
                target=k
                if inject:
                    mode,index,replacement=inject
                    if count==index and (not attempt or mode=="persistent"):
                        target=replacement
                if target:
                    check(target in "0123456789+-*/()=" and len(target)==1,"bounded injection")
                    self.p.press(target)
                landed=pointer_over(self.p,self.p.keys[k]) if ack else None
                value=self.reader.read(self.p)
                trace.append([attempt,k,value,landed])
                if ack and not landed:
                    reason.append("pointer mismatch")
                    raise Mismatch()
                if k.isdigit():
                    operand+=k
                    if value!=int(operand) and recover:
                        reason.append("operand mismatch")
                        raise Mismatch()
                else:
                    operand=""
            return count,value
        for attempt in range(1+RULES["retry"]):
            self.p.press("AC")
            check(self.reader.read(self.p)==0,"initial state")
            try:
                n,out=stage(sequence,attempt,0)
                if condition is not None:
                    cut,t,f=condition
                    choice=ctrl.condition(out,cut)
                    branches.append([out,choice])
                    n,out=stage((t if choice else f)+"=",attempt,n)
                break
            except Mismatch:
                if not recover or attempt==RULES["retry"]:
                    out=None
                    break
        self.p.press("AC")
        reset=self.reader.read(self.p)
        check(reset==0,"reset")
        return dict(outcome="result" if out is not None else "aborted",value=out,
                    events=trace,branches=branches,presses=self.p.presses-base,reset=reset,reasons=reason)
