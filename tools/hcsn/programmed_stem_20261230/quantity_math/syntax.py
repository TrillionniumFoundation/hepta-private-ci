"""Finite TeX surface language and independent precedence readers. No execution or CAS."""
from fractions import Fraction as F
import re,unicodedata
from quantity_external.rules import convert
from quantity_symbolic.exact import need,Outside

POWERS="⁰¹²³⁴⁵⁶⁷⁸⁹"
def clean(q,cfg):
    need(type(q) is str and 0<len(q)<=cfg[0],"length")
    t=re.sub("["+POWERS+"]+",lambda m:"^"+"".join(str(POWERS.index(c)) for c in m[0]),q)
    t=convert(unicodedata.normalize("NFKC",t))
    need(not re.search(r"[\x00-\x09\x0b\x0c\x0e-\x1f\ufffd]",t),"control")
    need(t.count("$")%2==0 and t.count("?")<=1,"marker")
    t=re.sub(r"\\(?:u?line|underline|phantom)\{[~_\\., \t]*\}","□",t)
    t=t.replace("$","").strip()
    t=re.sub(r"(?<![A-Za-z])_{2,}","□",t)
    t=re.sub(r"\\(?:(?:left|right|quad|qquad)(?![A-Za-z])|,|!|;|:| )|~"," ",t)
    t=re.sub(r"\\(?:text|mathrm|mathbf|mbox)\{([一-龥]+|[A-Za-z])\}",r"\1",t)
    t=re.sub(r"\\(?:times|cdot)(?![A-Za-z])","*",t)
    t=re.sub(r"\\(?:textbar|vert|lvert|rvert)(?:\{\})?",r"|",t)
    t=re.sub(r"\\div(?![A-Za-z])","/",t)
    t=re.sub(r"\\(?:ldots|cdots|dots)|\.{3,}","…",t)
    t=re.sub(r"\\(?:dfrac|tfrac)",r"\\frac",t)
    t=t.replace(r"\%","%").replace(r"\{","(").replace(r"\}",")")
    t=re.sub(r"\\(?:alpha|beta|gamma|theta)",lambda m:{"alpha":"α","beta":"β","gamma":"γ","theta":"θ"}[m[0][1:]],t)
    t=t.translate(str.maketrans({"−":"-","–":"-","×":"*","÷":"/","·":"*","。":",",";":",","、":",","︰":":","∶":":","∕":"/"}))
    need(not re.search(r"\d\s+\d",t),"joined_digits")
    t=re.sub(r"\s","",t)
    t=re.sub(r"\(\)|\[\]","□",t)
    t=t.rstrip(",?.")
    if t.endswith("□"):t=t[:-1].rstrip(",.:")
    if t.endswith("="):t=t[:-1]
    need(t.count("□")<=1 and t and not re.search("□.*□",t),"blank")
    need(not re.search(r"\d\\frac",t),"mixed_number")
    need(not re.search(r"(?<![A-Za-z])\d+,\d{3}(?!\d)",t),"thousands_or_clause")
    return t


def unpack(expr):
    # Consume every argument. A naked TeX command not on this list fails.
    def parse(i,stop,depth):
        need(depth<=28,"group_depth")
        out=[]
        while i<len(expr):
            c=expr[i]
            if c==stop:return "".join(out),i+1
            if c in "({[":
                tmp,i=parse(i+1,{"(":")","[":"]","{":"}"}[c],depth+1)
                out.append("("+tmp+")")
            elif c in ")}]":raise Outside("unmatched")
            elif c=="\\":
                m=re.match(r"\\(frac|sqrt)(\[3\])?",expr[i:])
                need(m,"tex_command")
                i+=m.end()
                def group(j):
                    need(j<len(expr) and expr[j]=="{","tex_group")
                    return parse(j+1,"}",depth+1)
                a,i=group(i)
                if m[1]=="frac":
                    need(not m[2])
                    b,i=group(i)
                    out.append("(("+a+")/("+b+"))")
                else:out.append(("∛" if m[2] else "√")+"("+a+")")
            else:
                out.append(c)
                i+=1
        need(not stop,"unclosed")
        return "".join(out),i
    return parse(0,"",0)[0]


NUM=r"(?:\d+(?:\.\d+)?|\.\d+)"
VAR=r"[A-Za-zαβγθ](?:_\d{1,2})?"
WORD=re.compile(NUM+"|"+VAR+r"|[√∛+*/^!%()|\-]")
UNARY={"neg","pos","abs","sqrt","cube_root"}
AFTER={"!","%"}
INFIX={"+","-","*","/","^"}

def name(s):return bool(re.fullmatch(VAR,s))
def atom(s):return name(s) or bool(re.fullmatch(NUM,s))

def tokens(expr,cfg):
    need(0<len(expr)<=cfg[1],"expression_size")
    e=unpack(expr)
    raw=WORD.findall(e)
    need(raw and "".join(raw)==e and len(raw)<=cfg[2],"token")
    out=[]
    operand=True
    bars=0
    for s in raw:
        if s=="|":
            if operand:
                bars+=1
                out+=["abs","("]
            else:
                need(bars,"bars")
                bars-=1
                out.append(")")
            continue
        s={"√":"sqrt","∛":"cube_root"}.get(s,s)
        if s in ("+","-") and operand:s="neg" if s=="-" else "pos"
        if s=="(" or atom(s) or s in UNARY:
            if not operand:
                need(not re.fullmatch(NUM,s),"adjacent")
                need(len(out)<2 or out[-2]!="/","slash_precedence")
                out.append("*")
            if re.fullmatch(NUM,s):need(len(s)<=cfg[8],"literal")
            out.append(s)
            operand=not atom(s)
        elif s==")":
            need(not operand,"empty")
            out.append(s)
        elif s in INFIX|AFTER:
            need(not operand,"operand")
            out.append(s)
            operand=s in INFIX
        else:raise Outside("token")
    need(not operand and not bars,"incomplete")
    return tuple(out)

def pratt(t,page):
    i=0
    def expr(bound,depth):
        nonlocal i
        need(depth<page.cfg[3] and i<len(t),"depth")
        sym=t[i];i+=1
        if sym=="(":
            out=expr(0,depth+1)
            need(i<len(t) and t[i]==")","closing")
            i+=1
        elif atom(sym):out=[sym]
        else:
            need(sym in page.ops and page.ops[sym].form==2,"prefix")
            out=expr(page.ops[sym].right,depth+1)+[sym]
        while i<len(t) and t[i]!=")":
            op=t[i]
            need(op in page.ops,"operator")
            rule=page.ops[op]
            need(rule.form in (1,3),"infix")
            if rule.left<bound:break
            i+=1
            if rule.form==1:out+=expr(rule.right,depth+1)
            out.append(op)
        return out
    code=expr(0,0)
    need(i==len(t) and len(code)<=page.cfg[9],"node_count")
    return tuple(code)

def stack(t):
    # Fixed shunting-yard control. No access to a Page.
    priority={"+":1,"-":1,"*":2,"/":2,"neg":3,"pos":3,"^":4,
              "!":5,"%":5,"abs":6,"sqrt":6,"cube_root":6}
    code=[]
    ops=[]
    for s in t:
        if atom(s):code.append(s)
        elif s=="(" or s in UNARY:ops.append(s)
        elif s==")":
            while ops and ops[-1]!="(":code.append(ops.pop())
            need(ops,"closing");ops.pop()
        else:
            while ops and ops[-1]!="(" and (priority[ops[-1]]>priority[s] or
                    priority[ops[-1]]==priority[s] and s!="^"):
                code.append(ops.pop())
            ops.append(s)
    need("(" not in ops)
    return tuple(code+ops[::-1])
