"""Bind public calculator traces to numeric slots. No code evaluation or language execution."""
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha1,sha256
from pathlib import Path
import json
import re

HERE = Path(__file__).resolve().parent
TEACHERS = ("6b_finetuning","6b_verification","175b_finetuning","175b_verification")
CLAUSES = re.compile(r"<<([^<>]+)>>")
DIGITS = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?"
WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
TOKEN = re.compile(DIGITS+r"|[a-z]+|%")
SPECIAL = {"twice":2,"double":2,"triple":3,"dozen":12,"half":2,"quarter":4,
           "thirty":30,"forty":40,"fifty":50,"sixty":60,"seventy":70,"eighty":80,"ninety":90}
SPECIAL.update({w:i for i,w in enumerate(WORDS)})
CONSTANTS = frozenset([0,1,2,3,4,5,7,10,12,24,30,52,60,100,365,1000])
MAXIMUM = 64
PRIORITY = {"+":1,"-":1,"*":2,"/":2}


def check(ok,why="invalid"):
    if not ok:
        raise ValueError(why)


def data(folder):
    manifest = json.loads((HERE/"calc_sources.json").read_bytes())
    out = {}
    for name,h,n in manifest["files"]:
        path = Path(name)
        check(path.name==name.split("/")[-1] and path.suffix==".jsonl")
        raw = (Path(folder)/path.name).read_bytes()
        check(len(raw)==n and sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==h,"source")
        out[path.stem] = raw.splitlines()
    check([len(out[k]) for k in ("train","test","example_model_solutions")]==[7473,1319,1319])
    return out


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True)


def digest(obj):
    return sha256(canonical(obj).encode()).hexdigest()


def scalar(s):
    txt = s.strip()
    check(len(txt)<=18 and re.fullmatch("-?"+DIGITS,txt),"number")
    return F(txt.replace(",",""))


def final(s):
    first,mark,value = s.rpartition("####")
    check(mark and first,"terminal")
    return scalar(value)


@dataclass(frozen=True)
class Features:
    values: tuple
    terms: frozenset


def features(question):
    seq = []
    values = []
    for w in TOKEN.findall(question.lower()):
        if w[0].isdigit():
            values.append(scalar(w))
            seq.append("#")
        elif w in SPECIAL:
            values.append(F(SPECIAL[w]))
            seq.append("#")
        else:
            seq.append(w)
    tokens = set(seq) | {x+" "+y for x,y in zip(seq,seq[1:])}
    tokens.discard("#")
    tokens.discard("# #")
    return Features(tuple(values),frozenset(tokens))


def postfix(expr):
    # Decimal literals, four binary operators, parentheses. Every character is consumed.
    check(not re.search(r"[\d,.]\s+[\d,.]",expr),"syntax")
    text = re.sub(r"\s+","",expr)
    check(0<len(text)<=160,"syntax")
    ops,stream,need = [],[],True
    pos = 0
    while pos<len(text):
        tok = text[pos]
        if need and tok=="(":
            ops.append(tok)
        elif need:
            m = re.match("-?"+DIGITS,text[pos:])
            check(m is not None,"syntax")
            stream.append(scalar(m.group()))
            pos += len(m.group())-1
            need = False
        elif tok==")":
            while ops and ops[-1]!="(":
                stream.append(ops.pop())
            check(ops and ops.pop()=="(","syntax")
        else:
            check(tok in PRIORITY,"syntax")
            while ops and ops[-1] in PRIORITY and PRIORITY[ops[-1]]>=PRIORITY[tok]:
                stream.append(ops.pop())
            ops.append(tok)
            need = True
        pos += 1
    check(not need and "(" not in ops,"syntax")
    return stream+ops[::-1]


def calc(op,x,y):
    check(type(x) is F and type(y) is F and op in PRIORITY,"operation")
    check(op!="/" or y!=0,"division")
    z = {"+":F.__add__,"-":F.__sub__,"*":F.__mul__,"/":F.__truediv__}[op](x,y)
    check(z.numerator.bit_length()<=128 and z.denominator.bit_length()<=128,"range")
    return z


def read(ref,values,results):
    tag,k = ref
    check(type(k) is int,"index")
    if tag=="c":
        check(k in CONSTANTS,"constant")
        return F(k)
    check(tag in ("x","r"),"operand")
    a = values if tag=="x" else results
    check(0<=k<len(a),"index")
    return a[k]


def execute(program,values,trace=None):
    check(0<len(program)<=MAXIMUM,"size")
    outputs = []
    for op,left,right in program:
        x,y = read(left,values,outputs),read(right,values,outputs)
        if trace is not None:
            trace.append((op,x,y))
        outputs.append(calc(op,x,y))
    return outputs[-1]


def compile_trace(feat,text,truth):
    expressions = CLAUSES.findall(text)
    check(expressions and len(expressions)<=MAXIMUM and len(expressions)==text.count("<<")==text.count(">>"),"trace")
    instructions = []
    prior = {}
    results = []
    inputs = {}
    for i,x in enumerate(feat.values):
        inputs.setdefault(x,("x",i))
    for expression in expressions:
        left,eq,right = expression.partition("=")
        check(eq,"syntax")
        stack = []
        for token in postfix(left):
            if type(token) is F:
                ref = prior.get(token,inputs.get(token))
                if ref is None:
                    check(token in CONSTANTS,"unbound")
                    ref = ("c",int(token))
                stack.append(ref)
                continue
            check(len(stack)>=2,"syntax")
            y,x = stack.pop(),stack.pop()
            check(len(results)<MAXIMUM,"size")
            result = calc(token,read(x,feat.values,results),read(y,feat.values,results))
            stack.append(("r",len(results)))
            results.append(result)
            instructions.append((token,x,y))
        check(len(stack)==1 and stack[0][0]=="r","empty")
        check(scalar(right)==results[-1],"inexact")
        prior[results[-1]] = stack[0]
    check(results[-1]==truth,"wrong")
    # Only instructions feeding the terminal result survive. Renumber before export.
    marked = {len(instructions)-1}
    slots = set()
    for i in reversed(range(len(instructions))):
        if i in marked:
            for tag,j in instructions[i][1:]:
                if tag=="r":
                    marked.add(j)
                if tag=="x":
                    slots.add(j)
    check(len(slots)>=2,"inputs")
    ids = {v:j for j,v in enumerate(sorted(marked))}
    def translate(ref):
        return ("r",ids[ref[1]]) if ref[0]=="r" else ref
    program = tuple((op,translate(a),translate(b)) for i,(op,a,b) in enumerate(instructions) if i in ids)
    check(execute(program,feat.values)==truth,"replay")
    return program


def lesson(feat,text,truth,model=False):
    try:
        if model:
            head,marker,value = text.rpartition("A:")
            check(marker and scalar(value)==truth,"unverified")
            text = head
        return compile_trace(feat,text,truth),"ok"
    except ValueError as e:
        return None,str(e)
