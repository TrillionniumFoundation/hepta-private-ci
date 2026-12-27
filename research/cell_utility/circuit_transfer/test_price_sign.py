"""Concrete control for the saved price arithmetic. Only the S-expression reader is shared."""
from itertools import product
from pathlib import Path
import json
import operator
import random
import unittest

import price_sign_exact as proof


def query(code,n):
    return (proof.HOME/f"price_{code}_{n}.smt2").read_text(encoding="ascii")


def concrete(root,values,upper,rsp):
    inputs = {f"abi_word_{i}":(64,(hi<<32)|low)
              for i,(hi,low) in enumerate(zip(upper,values))}
    inputs.update(initial_rsp=(64,rsp),initial_caller_bytes="same")
    for r in (3,5,12,13,14,15):
        inputs[f"native_register_{r}"] = (64,2**64-1-r)
    inputs.update(true=True,false=False)
    observed = []

    def evaluate(e,env):
        if isinstance(e,str):
            if e.startswith("#x"):
                return 4*(len(e)-2),int(e[2:],16)
            return env[e]
        op,*xs = e
        if op=="let":
            changes = {name:evaluate(body,env) for name,body in xs[0]}
            return evaluate(xs[1],{**env,**changes})
        if op=="ite":
            return evaluate(xs[1] if evaluate(xs[0],env) else xs[2],env)
        args = [evaluate(x,env) for x in xs]
        if isinstance(op,list):
            _,name,start,end = op
            if name!="extract":
                raise ValueError(name)
            size = int(start)-int(end)+1
            return size,(args[0][1]>>int(end))%(1<<size)
        if op in ("not","or","and"):
            return (not args[0]) if op=="not" else (any if op=="or" else all)(args)
        if op in ("distinct","="):
            if op=="distinct" and isinstance(args[0],tuple) and args[0][0]==64:
                observed.append(tuple(t[1] for t in args))
            return (args[0]==args[1])==(op=="=")
        (n,a),(m,b) = args[:2]
        if op=="concat":
            return n+m,(a<<m)|b
        if any(k!=n for k,_ in args):
            raise ValueError("width")
        if op=="bvule":
            return a<=b
        if op=="bvadd":
            total = sum(x for _,x in args)
        else:
            total = {"bvmul":operator.mul,"bvand":operator.and_}[op](a,b)
        return n,total%(1<<n)

    answer = evaluate(root,inputs)
    return answer,observed


class PriceSign(unittest.TestCase):
    def test_archived(self):
        expected = json.loads((proof.HOME/"price_sign_result.json").read_bytes())
        data = proof.suite()
        self.assertEqual(data,expected)
        for items in data.values():
            self.assertEqual([x["result"] for x in items],["sat"]+4*["unsat"])
            self.assertEqual(items[0]["rsp"]%16,8)
            for item in items[1:]:
                self.assertEqual(item["negative"],2*item["splits"]+1)

    def test_concrete(self):
        rng = random.Random(3337)
        n = 1<<32
        vectors = list(product((0,n-1),repeat=6))
        vectors += list(product((n//2-1,n//2),repeat=6))
        vectors += [tuple(rng.randrange(n) for _ in range(6)) for _ in range(64)]
        for mode in ("base","fast"):
            roots = [proof.parse(query(mode,j))[-2][1] for j in range(1,5)]
            for values in vectors:
                a,b,c,d,e,f = values
                target = max(2*(a+b+c),2*(c+d),2*(a+f),2*(b+e),d+e+f)
                for upper,rsp in (([0]*6,0x4008),([rng.randrange(n) for _ in range(6)],2**64-24)):
                    for j,root in enumerate(roots,1):
                        result,seen = concrete(root,values,upper,rsp)
                        self.assertIs(result,False)
                        if j==4:
                            self.assertEqual(seen,[(target,target)])

    def test_reject_changes(self):
        for mode,ref in (("base","a!13"),("fast","a!8")):
            for n,old,new in (
                (1,"(or false)","(or true)"),
                (2,"#xffffffffffffffb8","#xffffffffffffffb9"),
                (3,"(not (or true))","(not (or false))"),
                (4,"(ite true "+ref,"(ite false "+ref),
                (4,"#xfffffffffffffff0","#xfffffffffffffff1"),
            ):
                text = query(mode,n)
                changed = text.replace(old,new,1)
                self.assertNotEqual(changed,text)
                with self.assertRaises(ValueError):
                    proof.prove(changed)

    def test_carry_and_signedness(self):
        head = query("base",0)
        prefix = "(declare-fun abi_word_0 () (_ BitVec 64))\n"
        x = "((_ extract 31 0) abi_word_0)"
        y = "(concat #x00000000 "+x+")"
        carry = "((_ extract 63 32) (bvadd "+y+" "+y+"))"
        spec = "(ite (bvule "+x+" #x7fffffff) #x00000000 #x00000001)"
        def prove(e):
            return proof.prove(prefix+head.replace("(assert true)","(assert "+e+")"))
        # These thresholds are different affine guards. Unknown is conservative.
        with self.assertRaises(ValueError):
            prove("(distinct "+carry+" "+spec+")")
        good = spec.replace("(bvule "+x+" #x7fffffff)","(not (bvule #x80000000 "+x+"))")
        self.assertEqual(prove("(distinct "+carry+" "+good+")")["result"],"unsat")
        with self.assertRaises(ValueError):
            prove("(distinct "+carry+" "+good.replace("#x80000000","#x80000001")+")")
        with self.assertRaises(ValueError):
            prove("(bvule "+x+" (bvadd "+x+" #x00000001))")


if __name__=="__main__":
    unittest.main()
