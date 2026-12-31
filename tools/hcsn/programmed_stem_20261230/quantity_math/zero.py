"""Recognize a sum of nonnegative terms constrained to be zero. No sign guessing."""
from .syntax import atom,INFIX
from .field import ROWS
from quantity_symbolic.exact import need

def branches(code,page):
    # This rule is available only when the typed operation has its certified semantics.
    def valid(op):
        if page is None:return True
        r=page.ops[op]
        return (r.form,r.left,r.right,r.mode,r.guard,r.limit,*r.top,*r.bottom)==ROWS[op]
    stack=[]
    for token in code:
        if atom(token):stack.append(((token,),None,None))
        else:
            binary=token in INFIX
            need(len(stack)>=1+binary,"arity")
            b=stack.pop() if binary else None
            a=stack.pop()
            stack.append((a[0]+(b[0] if b else ())+ (token,),a,b))
    need(len(stack)==1,"program")
    def cases(tree):
        z,a,b=tree
        if z[-1]=="+" and valid("+"):return cases(a)+cases(b)
        if z[-1] in ("sqrt","abs") and valid(z[-1]):return [a[0]]
        if z[-1]=="^" and valid("^") and len(b[0])==1 and b[0][0].isdigit():
            k=int(b[0][0])
            if 2<=k<=96 and not k%2:return [a[0]]
        return [None]
    items=cases(stack[0])
    return items if all(items) else []
