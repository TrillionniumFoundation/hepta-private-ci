"""Answer only a recognized typed continuation. No label access or fallback after failure."""
from .binding import normal,locate,parse,surface
from .checker import verify
from .page import Field,Reject,need,F
from quantity_bridge import Cell

class Chain:
    def __init__(self,symbolic,bridge,chain):
        self.cell=Cell(symbolic,bridge)
        self.ops=Field(chain)

    def prove(self,text):
        try:
            try:t=normal(text)
            except Reject:
                if surface(text) is None:return None,'outside',None
                raise
            pos=locate(t)
            if pos is None:return None,"outside",None
            actions=parse(t,pos)
            leaf=self.cell.answer(t[:pos])
            need(leaf is not None,"unbound_leaf")
            x=F(leaf)
            tree={"op":"core","span":[0,pos],"value":leaf}
            for op,v,i,j in actions:
                x,cert=self.ops.step(op,x,v)
                tree={"op":op,"left":tree,"operand":str(v),"span":[i,j],
                      "value":str(x),"evidence":list(map(str,cert))}
            need(abs(x)<=10**12 and x.denominator<=10**6,"output_limit")
            need(verify(text,tree)==str(x),"failed_check")
            return str(x),"issued",tree
        except Reject as err:return None,str(err),None
        except (ValueError,ArithmeticError,TypeError,IndexError,KeyError,RecursionError):
            return None,"invalid",None

    def answer(self,text):
        return self.prove(text)[0]

    def apply(self,text,previous):
        x,reason,_=self.prove(text)
        if reason=="outside":return previous
        return x
