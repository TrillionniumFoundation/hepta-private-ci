# Copyright 2027 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Generate one new, finite-domain HIA v8 integer program; never execute it.

The original F32 byte bank is an input, not embedded converted coefficients.
This source has no model, reference-law, training, NumPy, or native invocation.
"""
import json

Q = 1 << 29
COUNT = 1446
WEIGHT_BYTES = COUNT * 2 * 6 * 4
OUTPUT_BYTES = 64 + COUNT * 48
MAG_LIMIT = 33 * (1 << 26)
SECOND_LIMIT = 17 * Q
MAGIC = 0x314B4E41424D4D48


class Builder:
    def __init__(self):
        self.functions = []
        self.serial = 0

    def fn(self, name, params, returns, effects):
        self.function = dict(name=name, params=[dict(name=n, type=t) for n,t in params],
                             returns=returns, effects=effects, entry="entry", blocks=[])
        self.functions.append(self.function)
        return self.block("entry", params, exact=True)

    def block(self, name, params, exact=False):
        values = [(n if exact else name + "_" + n, t) for n,t in params]
        self.current = dict(id=name, params=[dict(name=n, type=t) for n,t in values], ops=[])
        self.function["blocks"].append(self.current)
        return tuple(n for n,t in values)

    def op(self, typ, name, args=(), **attrs):
        self.serial += 1
        v = "v" + str(self.serial)
        self.current["ops"].append(dict(op=name, args=list(args),
            out=[] if typ is None else [dict(name=v,type=typ)], attrs=attrs))
        return v if typ is not None else None

    def c(self, value, typ="u64"):
        return self.op(typ,"const",value=value)

    def cast(self, value, typ):
        return self.op(typ,"int.cast",[value],mode="wrap")

    def call(self, typ, name, *args):
        return self.op(typ,"call",args,function=name)

    def ret(self, *args):
        self.current["term"] = dict(op="ret",values=list(args))

    def jump(self, name, *args):
        self.current["term"] = dict(op="jump",target=name,args=list(args))

    def branch(self, condition, yes, yargs, no, nargs=()):
        self.current["term"] = dict(op="branch",cond=condition,
             then=dict(target=yes,args=list(yargs)), **{"else":dict(target=no,args=list(nargs))})

    def trap(self, code):
        self.current["term"] = dict(op="trap",code=code)

    def binary(self, typ, opcode, a, b):
        return self.op(typ, opcode, [a,b])

    def load_le(self, buffer, offset, width):
        total = self.c(0)
        for j in range(width):
            where = self.binary("usize","int.add.checked",offset,self.c(j,"usize"))
            byte = self.op("u8","buffer.load",[buffer,where])
            wide = self.cast(byte,"u64")
            shifted = self.binary("u64","int.shl.checked",wide,self.c(8*j))
            total = self.binary("u64","bit.or",total,shifted)
        return total

    def store_le(self, buffer, offset, value):
        for j in range(8):
            where = self.binary("usize","int.add.checked",offset,self.c(j,"usize"))
            shifted = self.binary("u64","int.shr.checked",value,self.c(8*j))
            self.op(None,"buffer.store",[buffer,where,self.cast(shifted,"u8")])


def helpers(b):
    src,off=b.fn("word64",[("src","readbuf"),("off","usize")],["u64"],["read","trap"])
    b.ret(b.load_le(src,off,8))

    src,off=b.fn("f32_q27",[("src","readbuf"),("off","usize")],["i64"],["read","trap"])
    w=b.load_le(src,off,4)
    magbits=b.binary("u64","bit.and",w,b.c(0x7fffffff))
    iszero=b.binary("bool","compare.eq",magbits,b.c(0))
    b.branch(iszero,"zero",(),"normal",[w,magbits])
    b.block("zero",[]);b.ret(b.c(0,"i64"))
    w,magbits=b.block("normal",[("w","u64"),("magbits","u64")])
    e=b.binary("u64","int.shr.checked",magbits,b.c(23))
    low=b.binary("bool","compare.ge",e,b.c(123))
    high=b.binary("bool","compare.le",e,b.c(128))
    valid=b.binary("bool","bool.and",low,high)
    b.branch(valid,"decode",[w,e],"invalid")
    w,e=b.block("decode",[("w","u64"),("e","u64")])
    mant=b.binary("u64","bit.or",b.binary("u64","bit.and",w,b.c(0x7fffff)),b.c(1<<23))
    shift=b.binary("u64","int.sub.checked",e,b.c(123))
    magnitude=b.binary("u64","int.shl.checked",mant,shift)
    signed=b.cast(magnitude,"i64")
    neg=b.binary("bool","compare.ne",b.binary("u64","bit.and",w,b.c(1<<31)),b.c(0))
    negative=b.op("i64","int.neg.checked",[signed])
    b.ret(b.op("i64","select",[neg,negative,signed]))
    b.block("invalid",[]);b.trap("user")

    weights,features,row=b.fn("dot6_q29",[("weights","readbuf"),("features","readbuf"),("row","usize")],["i64"],["read","trap"])
    b.jump("loop",weights,features,row,b.c(0,"usize"),b.c(0,"i64"))
    w,x,r,j,total=b.block("loop",[("w","readbuf"),("x","readbuf"),("r","usize"),("j","usize"),("total","i64")])
    more=b.binary("bool","compare.lt",j,b.c(6,"usize"))
    b.branch(more,"term",[w,x,r,j,total],"done",[total])
    w,x,r,j,total=b.block("term",[("w","readbuf"),("x","readbuf"),("r","usize"),("j","usize"),("total","i64")])
    wi=b.binary("usize","int.add.checked",b.binary("usize","int.mul.checked",r,b.c(24,"usize")),b.binary("usize","int.mul.checked",j,b.c(4,"usize")))
    weight=b.call("i64","f32_q27",w,wi)
    xi=b.binary("usize","int.mul.checked",j,b.c(8,"usize"))
    feature=b.cast(b.call("u64","word64",x,xi),"i64")
    low=b.binary("bool","compare.ge",feature,b.c(-18,"i64"))
    high=b.binary("bool","compare.le",feature,b.c(18,"i64"))
    valid=b.binary("bool","bool.and",low,high)
    b.branch(valid,"accumulate",[w,x,r,j,total,weight,feature],"invalid")
    w,x,r,j,total,weight,feature=b.block("accumulate",[("w","readbuf"),("x","readbuf"),("r","usize"),("j","usize"),("total","i64"),("weight","i64"),("feature","i64")])
    product=b.binary("i64","int.mul.checked",weight,feature)
    updated=b.binary("i64","int.add.checked",total,product)
    b.jump("loop",w,x,r,b.binary("usize","int.add.checked",j,b.c(1,"usize")),updated)
    total,=b.block("done",[("total","i64")]);b.ret(total)
    b.block("invalid",[]);b.trap("user")

    value,=b.fn("pack_q29_f64",[("value","i64")],["u64"],["trap"])
    zero=b.binary("bool","compare.eq",value,b.c(0,"i64"))
    b.branch(zero,"zero",(),"nonzero",[value])
    b.block("zero",[]);b.ret(b.c(0))
    value,=b.block("nonzero",[("value","i64")])
    negative=b.binary("bool","compare.lt",value,b.c(0,"i64"))
    inv=b.op("i64","int.neg.checked",[value])
    magnitude=b.cast(b.op("i64","select",[negative,inv,value]),"u64")
    valid=b.binary("bool","compare.lt",magnitude,b.c(1<<36))
    b.branch(valid,"start",[magnitude,negative],"invalid")
    magnitude,negative=b.block("start",[("magnitude","u64"),("negative","bool")])
    b.jump("scan",magnitude,negative,magnitude,b.c(0))
    magnitude,negative,shifted,bit=b.block("scan",[("magnitude","u64"),("negative","bool"),("shifted","u64"),("bit","u64")])
    more=b.binary("bool","compare.gt",shifted,b.c(1))
    b.branch(more,"step",[magnitude,negative,shifted,bit],"pack",[magnitude,negative,bit])
    magnitude,negative,shifted,bit=b.block("step",[("magnitude","u64"),("negative","bool"),("shifted","u64"),("bit","u64")])
    b.jump("scan",magnitude,negative,b.binary("u64","int.shr.checked",shifted,b.c(1)),b.binary("u64","int.add.checked",bit,b.c(1)))
    magnitude,negative,bit=b.block("pack",[("magnitude","u64"),("negative","bool"),("bit","u64")])
    significand=b.binary("u64","int.shl.checked",magnitude,b.binary("u64","int.sub.checked",b.c(52),bit))
    frac=b.binary("u64","bit.and",significand,b.c((1<<52)-1))
    exp=b.binary("u64","int.add.checked",bit,b.c(994))
    bits=b.binary("u64","bit.or",frac,b.binary("u64","int.shl.checked",exp,b.c(52)))
    sign=b.op("u64","select",[negative,b.c(1<<63),b.c(0)])
    b.ret(b.binary("u64","bit.or",bits,sign))
    b.block("invalid",[]);b.trap("user")

    n,=b.fn("isqrt_u63",[("n","u64")],["u64"],["trap"])
    valid=b.binary("bool","compare.lt",n,b.c(1<<63))
    b.branch(valid,"start",[n],"invalid")
    n,=b.block("start",[("n","u64")])
    b.jump("loop",n,b.c(0),b.c(1<<32),b.c(0))
    n,lo,hi,it=b.block("loop",[("n","u64"),("lo","u64"),("hi","u64"),("it","u64")])
    more=b.binary("bool","compare.lt",it,b.c(32))
    b.branch(more,"bisect",[n,lo,hi,it],"done",[n,lo,hi])
    n,lo,hi,it=b.block("bisect",[("n","u64"),("lo","u64"),("hi","u64"),("it","u64")])
    mid=b.binary("u64","int.shr.checked",b.binary("u64","int.add.checked",lo,hi),b.c(1))
    square=b.binary("u64","int.mul.checked",mid,mid)
    below=b.binary("bool","compare.le",square,n)
    nlo=b.op("u64","select",[below,mid,lo]);nhi=b.op("u64","select",[below,hi,mid])
    b.jump("loop",n,nlo,nhi,b.binary("u64","int.add.checked",it,b.c(1)))
    n,lo,hi=b.block("done",[("n","u64"),("lo","u64"),("hi","u64")])
    width=b.binary("u64","int.sub.checked",hi,lo)
    widthok=b.binary("bool","compare.eq",width,b.c(1))
    lower=b.binary("bool","compare.le",b.binary("u64","int.mul.checked",lo,lo),n)
    # hi is <=3037000500 when n<2^63; its square is below 2^64.
    upper=b.binary("bool","compare.gt",b.binary("u64","int.mul.checked",hi,hi),n)
    valid=b.binary("bool","bool.and",widthok,b.binary("bool","bool.and",lower,upper))
    b.branch(valid,"return",[lo],"invalid")
    lo,=b.block("return",[("lo","u64")]);b.ret(lo)
    b.block("invalid",[]);b.trap("user")


def header(b, out, index, lower, upper, gap, status):
    values=[b.c(MAGIC),b.c(1),b.c(COUNT),b.cast(index,"u64"),lower,upper,gap,b.c(status)]
    for j,value in enumerate(values):
        b.store_le(out,b.c(8*j,"usize"),value)


def entry(b):
    weights,features,out=b.fn("moment_bank_q29",[("weights","readbuf"),("features","readbuf"),("out","mutbuf")],["u32"],["read","write","trap"])
    checks=[]
    for value,size in [(weights,WEIGHT_BYTES),(features,48),(out,OUTPUT_BYTES)]:
        checks.append(b.binary("bool","compare.eq",b.op("usize","buffer.len",[value]),b.c(size,"usize")))
    valid=b.binary("bool","bool.and",checks[0],b.binary("bool","bool.and",checks[1],checks[2]))
    b.branch(valid,"start",[weights,features,out],"bad_length")
    b.block("bad_length",[]);b.ret(b.c(3,"u32"))
    w,x,o=b.block("start",[("w","readbuf"),("x","readbuf"),("o","mutbuf")])
    b.jump("loop",w,x,o,b.c(0,"usize"),b.c(0,"usize"),b.c((1<<64)-1),b.c((1<<64)-1))
    params=[("w","readbuf"),("x","readbuf"),("o","mutbuf"),("i","usize"),("best","usize"),("bestlo","u64"),("besthi","u64")]
    w,x,o,i,best,bestlo,besthi=b.block("loop",params)
    more=b.binary("bool","compare.lt",i,b.c(COUNT,"usize"))
    b.branch(more,"moments",[w,x,o,i,best,bestlo,besthi],"verify_start",[o,best,bestlo,besthi])
    w,x,o,i,best,bestlo,besthi=b.block("moments",params)
    row=b.binary("usize","int.mul.checked",i,b.c(2,"usize"))
    m=b.call("i64","dot6_q29",w,x,row)
    second=b.call("i64","dot6_q29",w,x,b.binary("usize","int.add.checked",row,b.c(1,"usize")))
    nonpositive=b.binary("bool","compare.le",m,b.c(0,"i64"))
    mlow=b.binary("bool","compare.ge",m,b.c(-MAG_LIMIT,"i64"))
    qlow=b.binary("bool","compare.ge",second,b.c(0,"i64"))
    qhigh=b.binary("bool","compare.le",second,b.c(SECOND_LIMIT,"i64"))
    valid=b.binary("bool","bool.and",b.binary("bool","bool.and",nonpositive,mlow),b.binary("bool","bool.and",qlow,qhigh))
    b.branch(valid,"radicand",[w,x,o,i,best,bestlo,besthi,m,second],"bad_domain")
    ext=params+[("m","i64"),("second","i64")]
    w,x,o,i,best,bestlo,besthi,m,second=b.block("radicand",ext)
    # The carried SSA field named m is J = real_mean * Q, not real_mean.
    # M is its NONNEGATIVE negation: M = -J = -real_mean * Q.
    J=m
    M=b.cast(b.op("i64","int.neg.checked",[J]),"u64")
    S=b.cast(second,"u64")
    sq=b.binary("u64","int.mul.checked",M,M)
    sq2=b.binary("u64","int.mul.checked",S,b.c(Q))
    valid=b.binary("bool","compare.ge",sq2,sq)
    b.branch(valid,"record",[w,x,o,i,best,bestlo,besthi,m,second,M,S,sq,sq2],"bad_domain")
    rec=ext+[("M","u64"),("S","u64"),("sq","u64"),("sq2","u64")]
    w,x,o,i,best,bestlo,besthi,m,second,M,S,sq,sq2=b.block("record",rec)
    variance=b.binary("u64","int.sub.checked",sq2,sq)
    rad=b.binary("u64","int.add.checked",b.c(Q*Q),variance)
    root=b.call("u64","isqrt_u63",rad)
    exact=b.binary("bool","compare.eq",b.binary("u64","int.mul.checked",root,root),rad)
    lower=b.binary("u64","int.add.checked",b.binary("u64","int.mul.checked",b.c(10),M),root)
    width=b.op("u64","select",[exact,b.c(0),b.c(1)])
    upper=b.binary("u64","int.add.checked",lower,width)
    base=b.binary("usize","int.add.checked",b.c(64,"usize"),b.binary("usize","int.mul.checked",i,b.c(48,"usize")))
    fields=[b.call("u64","pack_q29_f64",m),b.call("u64","pack_q29_f64",second),M,S,lower,upper]
    for j,value in enumerate(fields):
        b.store_le(o,b.binary("usize","int.add.checked",base,b.c(8*j,"usize")),value)
    better=b.binary("bool","compare.lt",lower,bestlo)
    ni=b.binary("usize","int.add.checked",i,b.c(1,"usize"))
    b.jump("loop",w,x,o,ni,b.op("usize","select",[better,i,best]),b.op("u64","select",[better,lower,bestlo]),b.op("u64","select",[better,upper,besthi]))
    b.block("bad_domain",[]);b.ret(b.c(1,"u32"))

    o,best,bestlo,besthi=b.block("verify_start",[("o","mutbuf"),("best","usize"),("bestlo","u64"),("besthi","u64")])
    b.jump("verify",o,best,bestlo,besthi,b.c(0,"usize"),b.c((1<<64)-1))
    verify_params=[("o","mutbuf"),("best","usize"),("bestlo","u64"),("besthi","u64"),("j","usize"),("gap","u64")]
    o,best,bestlo,besthi,j,gap=b.block("verify",verify_params)
    more=b.binary("bool","compare.lt",j,b.c(COUNT,"usize"))
    b.branch(more,"verify_item",[o,best,bestlo,besthi,j,gap],"success",[o,best,bestlo,besthi,gap])
    o,best,bestlo,besthi,j,gap=b.block("verify_item",verify_params)
    same=b.binary("bool","compare.eq",j,best)
    b.branch(same,"verify_next",[o,best,bestlo,besthi,j,gap],"compare_other",[o,best,bestlo,besthi,j,gap])
    o,best,bestlo,besthi,j,gap=b.block("compare_other",verify_params)
    off=b.binary("usize","int.add.checked",b.c(96,"usize"),b.binary("usize","int.mul.checked",j,b.c(48,"usize")))
    other_lower=b.load_le(o,off,8)
    strict=b.binary("bool","compare.gt",other_lower,besthi)
    b.branch(strict,"new_gap",[o,best,bestlo,besthi,j,gap,other_lower],"ambiguous",[o,best,bestlo,besthi])
    o,best,bestlo,besthi,j,gap,other=b.block("new_gap",verify_params+[("other","u64")])
    here=b.binary("u64","int.sub.checked",other,besthi)
    smaller=b.binary("bool","compare.lt",here,gap)
    b.jump("verify_next",o,best,bestlo,besthi,j,b.op("u64","select",[smaller,here,gap]))
    o,best,bestlo,besthi,j,gap=b.block("verify_next",verify_params)
    b.jump("verify",o,best,bestlo,besthi,b.binary("usize","int.add.checked",j,b.c(1,"usize")),gap)
    o,best,bestlo,besthi,gap=b.block("success",[("o","mutbuf"),("best","usize"),("bestlo","u64"),("besthi","u64"),("gap","u64")])
    header(b,o,best,bestlo,besthi,gap,0)
    b.ret(b.c(0,"u32"))
    o,best,bestlo,besthi=b.block("ambiguous",[("o","mutbuf"),("best","usize"),("bestlo","u64"),("besthi","u64")])
    header(b,o,best,bestlo,besthi,b.c(0),2)
    b.ret(b.c(2,"u32"))


def generate():
    b=Builder()
    helpers(b)
    entry(b)
    for function in b.functions:
        for block in function["blocks"]:
            if "term" not in block:
                raise ValueError("Unterminated block: "+function["name"]+"/"+block["id"])
    # This pinned v8 borrowed-byte ABI rejects any scalar-export declaration.
    # The build inventory therefore also exposes the two scalar helpers;
    # the scientific protocol invokes only moment_bank_q29.
    return dict(schema="hepta.hia.program.v8",module="moment_bank_q29_fixed_four_laws_v1",functions=b.functions)


if __name__ == "__main__":
    import argparse
    import os
    from pathlib import Path
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    raw=(json.dumps(generate(),sort_keys=True,separators=(",",":"))+"\n").encode()
    with args.output.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    directory=os.open(str(args.output.parent),os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory)
    finally:os.close(directory)
    print(json.dumps(dict(status="SOURCE_GENERATED_ONLY",bytes=len(raw),native_calls=0,head_calls=0)))


