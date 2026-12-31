"""Second pass after a failure on an antecedent. Never mutates the original gate."""
import re
from fractions import Fraction as F
from .binding import normal,locate,parse,ENDING
from .model import Chain
from .page import Reject,need
from .checker import verify,number,check_node
from quantity_bridge import Cell

INDEX="[0-9一二三四五六七八九十]+"
TERM="第"+INDEX+"项"
SUFFIX="(?:前"+INDEX+"项(?:的|之)?和|"+TERM+")"
NUM=r"[+-]?\d+(?:\.\d+)?(?:/\d+)?"
SUM=re.compile("(?:"+TERM+"(?:,|及|与其|与|和|[+]))*"+TERM+
               r"(?:的和|之和)(?:为|是|等于|=)"+NUM+"(?=[,且又则而求问试和与已])")
LAST=re.compile(SUFFIX)

FULL=re.compile("(?:"+SUFFIX+"|首项|公差|公比)")
def resolve(text,endpoints=FULL):
    s=normal(text)
    first=locate(s)
    need(first is not None,"not activated")
    assignment=next((m for m in SUM.finditer(s) if m.start()<first<m.end()),None)
    need(assignment is not None,"not a numeric sum assignment")
    questions=list(re.finditer(r"求|问|则",s[assignment.end():]))
    need(questions)
    last=assignment.end()+questions[-1].end()
    head=endpoints.search(s,last)
    modifiers=r"[:,]?(?:此|该|其|这个|上述|本)?(?:等差|等比)?(?:数列|级数)?(?:的|之)?"
    need(head and re.fullmatch(modifiers,s[last:head.start()]),"head")
    k=head.end()
    # The assignment has no authority to hide an unparsed command in the prefix.
    ctx=s[:k]
    need(not re.search(r"倒数|相反数|绝对值|平方根|取整|倍|次方|再|立方|然后|减去|加上|除以|乘以",ctx))
    leaf,active,accepted,reason,_=Cell(None,None).trace(ctx)
    need(leaf is not None and accepted==("progression",),"uncertified series prefix")
    actions=() if ENDING.fullmatch(s[k:]) else parse(s,k)
    return s,k,leaf,actions

def certify(text,proof):
    if type(proof) is not dict or "program" not in proof:return verify(text,proof)
    try:
        _,k,leaf,actions=resolve(text)
        need(actions and set(proof)=={"prefix","value","program"})
        need(proof["prefix"]==[0,k] and proof["value"]==leaf)
        x=number(leaf)
        need(type(proof["program"]) is list and len(proof["program"])==len(actions))
        for step,(op,p,i,j) in zip(proof["program"],actions,strict=True):
            need(type(step) is list and len(step)==6 and step[:4]==[op,str(p),i,j])
            y=number(step[4])
            need(type(step[5]) is list and len(step[5])<=6)
            check_node(op,x,p,y,tuple(map(number,step[5])))
            x=y
        need(abs(x)<=10**12 and x.denominator<=10**6)
        return str(x)
    except (ValueError,ArithmeticError,TypeError,KeyError,IndexError,RecursionError):return None

class Scoped(Chain):
    endpoints=LAST
    def prove(self,text):
        original=super().prove(text)
        if original[1]!="unconsumed_or_ambiguous":return original
        try:
            s,k,leaf,actions=resolve(text,self.endpoints)
            need(self.cell.answer(s[:k])==leaf,"leaf differs")
            if not actions:return None,"outside",None
            log={"prefix":[0,k],"value":leaf,"program":[]}
            x=F(leaf)
            for op,v,i,j in actions:
                x,w=self.ops.step(op,x,v)
                log["program"].append([op,str(v),i,j,str(x),list(map(str,w))])
            need(certify(text,log)==str(x))
            return str(x),"issued",log
        except (ValueError,ArithmeticError,TypeError,KeyError,IndexError,RecursionError):return original

class Complete(Scoped):
    endpoints=FULL
