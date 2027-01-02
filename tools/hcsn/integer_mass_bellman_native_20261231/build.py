"""Generate isolated integer Bellman HIA source; no compilation or execution."""
import json
from pathlib import Path
from . import layout as L

class Function:
    def __init__(self,name,fields,result,effects):
        self.lines=[];self.count=0
        self.args,sig=self.parameters(fields)
        self.lines.extend((f"fn {name}({sig}) -> ({result}) effects({effects}) entry(entry)",f"block entry({sig})"))
    def parameters(self,fields):
        values={};parts=[]
        for item in fields.split():
            name,kind=item.split(":");value="v"+str(self.count);self.count+=1
            values[name]=value;parts.append(value+":"+kind)
        return values,",".join(parts)
    def block(self,name,fields=""):
        values,sig=self.parameters(fields);self.lines.append("block "+name+"("+sig+")");return values
    def op(self,kind,operation,*args,attrs=None):
        value="v"+str(self.count);self.count+=1
        line="  "+value+":"+kind+" = "+operation+"("+",".join(args)+")"
        if attrs is not None:line+=" "+json.dumps(attrs,separators=(",",":"))
        self.lines.append(line);return value
    def const(self,k,v):return self.op(k,"const",attrs={"value":v})
    def cast(self,k,v):return self.op(k,"int.cast",v,attrs={"mode":"wrap"})
    def calc(self,op,a,b,k="u64"):return self.op(k,"int."+op+".checked",a,b)
    def cmp(self,op,a,b):return self.op("bool","compare."+op,a,b)
    def all(self,*conditions):
        result=conditions[0]
        for c in conditions[1:]:result=self.op("bool","bool.and",result,c)
        return result
    def call(self,name,k,*args):return self.op(k,"call",*args,attrs={"function":name})
    def branch(self,c,yes,ya,no,na=()):self.lines.append("  branch "+c+" "+yes+"("+",".join(ya)+") "+no+"("+",".join(na)+")")
    def jump(self,target,args):self.lines.append("  jump "+target+"("+",".join(args)+")")
    def ret(self,v):self.lines.append("  ret("+v+")")
    def text(self):return "\n".join(self.lines+["end"])+"\n"

def vals(v,names):return [v[x] for x in names.split()]
def pointer(f,x):return f.const("usize",x) if type(x) is int else x
def plus(f,p,x):return f.calc("add",pointer(f,p),pointer(f,x),"usize")
def word(f,p,i):return plus(f,p,f.calc("mul",i,f.const("usize",4),"usize"))
def load(f,s,p,ro=False):return f.call("load32ro" if ro else "load32rw","u32",s,pointer(f,p))
def store(f,s,p,x):f.call("store32","u32",s,pointer(f,p),x)
def zero(f,s,p,n):f.call("im_zero","u32",s,pointer(f,p),pointer(f,n))
def copy(f,s,d,a,n):f.call("im_copy","u32",s,pointer(f,d),pointer(f,a),pointer(f,n))
def copy_ro(f,c,s,d,a,n):f.call("im_copy_ro","u32",c,s,pointer(f,d),pointer(f,a),pointer(f,n))
def flag(f,s,x):store(f,s,L.OUT_OVERFLOW,f.op("u32","bit.or",load(f,s,L.OUT_OVERFLOW),x))
def increment(f,s,p,n=1):store(f,s,p,f.calc("add",load(f,s,p),f.const("u32",n),"u32"))
def umul(f,s,d,a,na,b,nb):f.call("im_multiply","u32",s,pointer(f,d),pointer(f,a),pointer(f,na),pointer(f,b),pointer(f,nb))
def smul(f,s,d,a,b,nb):f.call("im_signed_multiply","u32",s,pointer(f,d),pointer(f,a),pointer(f,b),pointer(f,nb))
def sadd(f,s,d,a,b):f.call("im_signed_add","u32",s,pointer(f,d),pointer(f,a),pointer(f,b))
def negative_product(f,s,d,a,na,b,nb):
    umul(f,s,plus(f,d,4),a,na,b,nb)
    f.call("im_normal_sign","u32",s,pointer(f,d),f.const("u32",1))

def byte_helpers():
    result=[]
    for ro in (True,False):
        f=Function("load32ro" if ro else "load32rw","s:"+("readbuf" if ro else "mutbuf")+" p:usize","u32","read,trap")
        v=f.args;value=f.const("u32",0)
        for i in range(4):
            b=f.cast("u32",f.op("u8","buffer.load",v["s"],plus(f,v["p"],i)))
            value=f.op("u32","bit.or",value,f.calc("shl",b,f.const("u32",8*i),"u32"))
        f.ret(value);result.append(f.text())
    f=Function("store32","s:mutbuf p:usize value:u32","u32","write,trap");v=f.args
    for i in range(4):
        b=f.cast("u8",f.calc("shr",v["value"],f.const("u32",8*i),"u32"));p=plus(f,v["p"],i)
        f.lines.append("  _ = buffer.store("+v["s"]+","+p+","+b+")")
    f.ret(f.const("u32",0));result.append(f.text());return "".join(result)

def vector_helpers():
    result=[]
    f=Function("im_zero","s:mutbuf p:usize n:usize","u32","write,trap");v=f.args
    f.jump("loop",vals(v,"s p n")+[f.const("usize",0)])
    fields="s:mutbuf p:usize n:usize i:usize";v=f.block("loop",fields)
    f.branch(f.cmp("lt",v["i"],v["n"]),"item",vals(v,"s p n i"),"done")
    v=f.block("item",fields);store(f,v["s"],word(f,v["p"],v["i"]),f.const("u32",0))
    f.jump("loop",vals(v,"s p n")+[f.calc("add",v["i"],f.const("usize",1),"usize")])
    f.block("done");f.ret(f.const("u32",0));result.append(f.text())
    for ro in (False,True):
        fields=("c:readbuf " if ro else "")+"s:mutbuf d:usize a:usize n:usize"
        names=("c " if ro else "")+"s d a n"
        f=Function("im_copy_ro" if ro else "im_copy",fields,"u32","read,write,trap");v=f.args
        f.jump("loop",vals(v,names)+[f.const("usize",0)])
        v=f.block("loop",fields+" i:usize");f.branch(f.cmp("lt",v["i"],v["n"]),"item",vals(v,names+" i"),"done")
        v=f.block("item",fields+" i:usize")
        store(f,v["s"],word(f,v["d"],v["i"]),load(f,v["c"] if ro else v["s"],word(f,v["a"],v["i"]),ro))
        f.jump("loop",vals(v,names)+[f.calc("add",v["i"],f.const("usize",1),"usize")])
        f.block("done");f.ret(f.const("u32",0));result.append(f.text())
    for ro in (False,True):
        suffix,kind=("_ro","readbuf") if ro else ("","mutbuf")
        fields="s:"+kind+" a:usize n:usize"
        f=Function("im_length"+suffix,fields,"usize","read,trap");v=f.args
        f.jump("loop",vals(v,"s a n"));v=f.block("loop",fields)
        f.branch(f.cmp("gt",v["n"],f.const("usize",0)),"item",vals(v,"s a n"),"empty")
        v=f.block("item",fields);i=f.calc("sub",v["n"],f.const("usize",1),"usize")
        value=load(f,v["s"],word(f,v["a"],i),ro)
        f.branch(f.cmp("gt",value,f.const("u32",0)),"found",[v["n"]],"loop",vals(v,"s a")+[i])
        v=f.block("found","n:usize");f.ret(v["n"]);f.block("empty");f.ret(f.const("usize",0));result.append(f.text())
        fields="s:"+kind+" a:usize b:usize n:usize"
        f=Function("im_compare"+suffix,fields,"u32","read,trap");v=f.args
        f.jump("loop",vals(v,"s a b n"));v=f.block("loop",fields)
        f.branch(f.cmp("gt",v["n"],f.const("usize",0)),"item",vals(v,"s a b n"),"equal")
        v=f.block("item",fields);i=f.calc("sub",v["n"],f.const("usize",1),"usize")
        a=load(f,v["s"],word(f,v["a"],i),ro);b=load(f,v["s"],word(f,v["b"],i),ro)
        f.branch(f.cmp("eq",a,b),"loop",vals(v,"s a b")+[i],"different",[a,b])
        v=f.block("different","a:u32 b:u32");f.branch(f.cmp("gt",v["a"],v["b"]),"greater",[],"less")
        for label,value in (("equal",0),("greater",1),("less",2)):
            f.block(label);f.ret(f.const("u32",value))
        result.append(f.text())
    for sub in (False,True):
        fields,names="s:mutbuf d:usize a:usize b:usize n:usize","s d a b n"
        f=Function("im_subtract" if sub else "im_add",fields,"u32","read,write,trap");v=f.args
        f.jump("loop",vals(v,names)+[f.const("usize",0),f.const("u64",0)])
        flds=fields+" i:usize carry:u64";v=f.block("loop",flds)
        f.branch(f.cmp("lt",v["i"],v["n"]),"item",vals(v,names+" i carry"),"done",vals(v,"s carry"))
        v=f.block("item",flds)
        a=f.cast("u64",load(f,v["s"],word(f,v["a"],v["i"])));b=f.cast("u64",load(f,v["s"],word(f,v["b"],v["i"])))
        if sub:
            value=f.calc("sub",f.calc("sub",f.calc("add",a,f.const("u64",1<<32)),b),v["carry"])
            carry=f.calc("sub",f.const("u64",1),f.calc("shr",value,f.const("u64",32)))
        else:
            value=f.calc("add",f.calc("add",a,b),v["carry"]);carry=f.calc("shr",value,f.const("u64",32))
        store(f,v["s"],word(f,v["d"],v["i"]),f.cast("u32",value))
        f.jump("loop",vals(v,names)+[f.calc("add",v["i"],f.const("usize",1),"usize"),carry])
        v=f.block("done","s:mutbuf carry:u64");flag(f,v["s"],f.cast("u32",v["carry"]));f.ret(f.const("u32",0));result.append(f.text())
    return "".join(result)

def multiply_helper():
    fields,names="s:mutbuf d:usize a:usize na:usize b:usize nb:usize","s d a na b nb"
    f=Function("im_multiply",fields,"u32","read,write,trap");v=f.args
    na=f.call("im_length","usize",v["s"],v["a"],v["na"]);nb=f.call("im_length","usize",v["s"],v["b"],v["nb"])
    zero(f,v["s"],L.WORK_PRODUCT,2*L.SCORE_LIMBS)
    f.jump("outer",vals(v,"s d a")+[na,v["b"],nb,f.const("usize",0)])
    v=f.block("outer",fields+" i:usize")
    f.branch(f.cmp("lt",v["i"],v["na"]),"row",vals(v,names+" i"),"copy",vals(v,"s d")+[f.const("usize",0)])
    v=f.block("row",fields+" i:usize");a=f.cast("u64",load(f,v["s"],word(f,v["a"],v["i"])))
    f.jump("inner",vals(v,names+" i")+[a,f.const("usize",0),f.const("u64",0)])
    inner=fields+" i:usize av:u64 j:usize carry:u64";v=f.block("inner",inner)
    f.branch(f.cmp("lt",v["j"],v["nb"]),"item",vals(v,names+" i av j carry"),"row_end",vals(v,names+" i carry"))
    v=f.block("item",inner);b=f.cast("u64",load(f,v["s"],word(f,v["b"],v["j"])))
    p=word(f,L.WORK_PRODUCT,f.calc("add",v["i"],v["j"],"usize"));old=f.cast("u64",load(f,v["s"],p))
    value=f.calc("add",f.calc("add",f.calc("mul",v["av"],b),old),v["carry"])
    store(f,v["s"],p,f.cast("u32",value))
    f.jump("inner",vals(v,names+" i av")+[f.calc("add",v["j"],f.const("usize",1),"usize"),f.calc("shr",value,f.const("u64",32))])
    v=f.block("row_end",fields+" i:usize carry:u64")
    store(f,v["s"],word(f,L.WORK_PRODUCT,f.calc("add",v["i"],v["nb"],"usize")),f.cast("u32",v["carry"]))
    f.jump("outer",vals(v,names)+[f.calc("add",v["i"],f.const("usize",1),"usize")])
    v=f.block("copy","s:mutbuf d:usize i:usize")
    f.branch(f.cmp("lt",v["i"],f.const("usize",L.SCORE_LIMBS)),"copy_item",vals(v,"s d i"),"done")
    v=f.block("copy_item","s:mutbuf d:usize i:usize")
    low=load(f,v["s"],word(f,L.WORK_PRODUCT,v["i"]))
    high=load(f,v["s"],word(f,L.WORK_PRODUCT,f.calc("add",v["i"],f.const("usize",L.SCORE_LIMBS),"usize")))
    store(f,v["s"],word(f,v["d"],v["i"]),low);flag(f,v["s"],high)
    f.jump("copy",vals(v,"s d")+[f.calc("add",v["i"],f.const("usize",1),"usize")])
    f.block("done");f.ret(f.const("u32",0));return f.text()

def signed_helpers():
    result=[]
    f=Function("im_normal_sign","s:mutbuf d:usize sign:u32","u32","read,write,trap");v=f.args
    n=f.call("im_length","usize",v["s"],plus(f,v["d"],4),f.const("usize",L.SCORE_LIMBS))
    f.branch(f.cmp("eq",n,f.const("usize",0)),"zero",vals(v,"s d"),"nonzero",vals(v,"s d sign"))
    v=f.block("zero","s:mutbuf d:usize");store(f,v["s"],v["d"],f.const("u32",0));f.ret(f.const("u32",0))
    v=f.block("nonzero","s:mutbuf d:usize sign:u32");store(f,v["s"],v["d"],v["sign"]);f.ret(f.const("u32",0));result.append(f.text())
    f=Function("im_signed_compare","s:mutbuf a:usize b:usize","u32","read,trap");v=f.args
    sa,sb=load(f,v["s"],v["a"]),load(f,v["s"],v["b"])
    f.branch(f.cmp("eq",sa,sb),"same",vals(v,"s a b")+[sa],"signs",[sa])
    v=f.block("signs","sign:u32");f.branch(f.cmp("eq",v["sign"],f.const("u32",0)),"greater",[],"less")
    v=f.block("same","s:mutbuf a:usize b:usize sign:u32")
    c=f.call("im_compare","u32",v["s"],plus(f,v["a"],4),plus(f,v["b"],4),f.const("usize",L.SCORE_LIMBS))
    f.branch(f.cmp("eq",c,f.const("u32",0)),"equal",[],"nonzero",[c,v["sign"]])
    v=f.block("nonzero","cmp:u32 sign:u32");f.branch(f.cmp("eq",v["sign"],f.const("u32",0)),"direct",[v["cmp"]],"reverse",[v["cmp"]])
    v=f.block("direct","cmp:u32");f.ret(v["cmp"])
    v=f.block("reverse","cmp:u32");f.ret(f.calc("sub",f.const("u32",3),v["cmp"],"u32"))
    for label,value in (("equal",0),("greater",1),("less",2)):
        f.block(label);f.ret(f.const("u32",value))
    result.append(f.text())
    fields,names="s:mutbuf d:usize a:usize b:usize","s d a b"
    f=Function("im_signed_add",fields,"u32","read,write,trap");v=f.args
    sa,sb=load(f,v["s"],v["a"]),load(f,v["s"],v["b"])
    f.branch(f.cmp("eq",sa,sb),"same",vals(v,names)+[sa],"opposite",vals(v,names)+[sa,sb])
    v=f.block("same",fields+" sa:u32")
    f.call("im_add","u32",v["s"],plus(f,v["d"],4),plus(f,v["a"],4),plus(f,v["b"],4),f.const("usize",L.SCORE_LIMBS))
    f.jump("finish",vals(v,"s d sa"));v=f.block("opposite",fields+" sa:u32 sb:u32")
    c=f.call("im_compare","u32",v["s"],plus(f,v["a"],4),plus(f,v["b"],4),f.const("usize",L.SCORE_LIMBS))
    f.branch(f.cmp("eq",c,f.const("u32",2)),"subtract_b",vals(v,names+" sb"),"subtract_a",vals(v,names+" sa"))
    for label,left,right,sign in (("subtract_a","a","b","sa"),("subtract_b","b","a","sb")):
        v=f.block(label,fields+" "+sign+":u32")
        f.call("im_subtract","u32",v["s"],plus(f,v["d"],4),plus(f,v[left],4),plus(f,v[right],4),f.const("usize",L.SCORE_LIMBS))
        f.jump("finish",vals(v,"s d "+sign))
    v=f.block("finish","s:mutbuf d:usize sign:u32")
    f.call("im_normal_sign","u32",v["s"],v["d"],v["sign"]);f.ret(f.const("u32",0));result.append(f.text())
    f=Function("im_signed_multiply","s:mutbuf d:usize a:usize b:usize nb:usize","u32","read,write,trap");v=f.args
    sign=load(f,v["s"],v["a"])
    f.call("im_multiply","u32",v["s"],plus(f,v["d"],4),plus(f,v["a"],4),f.const("usize",L.SCORE_LIMBS),v["b"],v["nb"])
    f.call("im_normal_sign","u32",v["s"],v["d"],sign);f.ret(f.const("u32",0));result.append(f.text())
    f=Function("im_signed_max",fields,"u32","read,write,trap");v=f.args
    c=f.call("im_signed_compare","u32",v["s"],v["b"],v["a"])
    f.branch(f.cmp("eq",c,f.const("u32",1)),"b",vals(v,"s d b"),"a",vals(v,"s d a"))
    for label in ("a","b"):
        v=f.block(label,"s:mutbuf d:usize "+label+":usize")
        copy(f,v["s"],v["d"],v[label],L.SCORE_LIMBS+1);f.ret(f.const("u32",0))
    result.append(f.text());return "".join(result)

def prepare_constants():
    f=Function("im_prepare","c:readbuf s:mutbuf","u32","read,write,trap");v=f.args;s,c=v["s"],v["c"]
    for dst,src,n in ((L.WORK_QW,L.CONFIG_QW,32),(L.WORK_G,L.CONFIG_G,4),(L.WORK_QG,L.CONFIG_QG,4),(L.WORK_C,L.CONFIG_C,32)):
        copy_ro(f,c,s,dst,src,n)
    for i,dest in enumerate(L.WORK_W):
        copy_ro(f,c,s,dest,L.CONFIG_U[i],33)
        temporary=L.WORK_SIGNED[1];zero(f,s,temporary,L.SCORE_LIMBS+1)
        copy_ro(f,c,s,temporary+4,L.CONFIG_CA[i//2],32)
        f.call("im_normal_sign","u32",s,pointer(f,temporary),f.const("u32",1))
        sadd(f,s,dest,dest,temporary)
    copy(f,s,L.WORK_MAX_W,L.WORK_W[0],L.SCORE_LIMBS+1)
    for candidate in L.WORK_W[1:]:
        f.call("im_signed_max","u32",s,pointer(f,L.WORK_MAX_W),pointer(f,L.WORK_MAX_W),pointer(f,candidate))
    copy(f,s,L.WORK_BOUND[0],L.WORK_MAX_W,L.SCORE_LIMBS+1)
    store(f,s,L.WORK_SCALE_ORDINARY[0],f.const("u32",1));store(f,s,L.WORK_SCALE_GENESIS[0],f.const("u32",1))
    d=L.WORK_UNSIGNED[1];store(f,s,d,f.const("u32",L.D));t0,t1,t2=L.WORK_SIGNED[:3]
    for depth in range(1,4):
        ordinary,genesis=L.WORK_SCALE_ORDINARY[depth],L.WORK_SCALE_GENESIS[depth]
        previous=L.WORK_SCALE_ORDINARY[depth-1]
        umul(f,s,ordinary,previous,15,L.WORK_QG,4)
        umul(f,s,ordinary,ordinary,15,d,1);umul(f,s,ordinary,ordinary,15,d,1)
        umul(f,s,genesis,previous,15,L.WORK_QG,4);umul(f,s,genesis,genesis,15,d,1)
        for scale,target,dc in ((ordinary,L.WORK_OBS_ORDINARY[depth],2),(genesis,L.WORK_OBS_GENESIS[depth],1)):
            smul(f,s,t0,L.WORK_BOUND[depth-1],L.WORK_G,4)
            for _ in range(dc):smul(f,s,t0,t0,d,1)
            negative_product(f,s,t1,L.WORK_C,32,scale,15);sadd(f,s,target,t0,t1)
        smul(f,s,t2,L.WORK_MAX_W,ordinary,15)
        f.call("im_signed_max","u32",s,pointer(f,L.WORK_BOUND[depth]),pointer(f,t2),pointer(f,L.WORK_OBS_ORDINARY[depth]))
    f.ret(f.const("u32",0));return f.text()

def mass_helper():
    fields="s:mutbuf parent:usize child:usize o:u32 first:u32"
    f=Function("im_child_mass",fields,"u32","read,write,trap");v=f.args
    p=f.cast("u64",load(f,v["s"],L.OUT_P));h=f.cast("u64",load(f,v["s"],L.OUT_H))
    o=f.cast("u64",v["o"]);other=f.calc("sub",f.const("u64",1),o)
    ep=f.calc("add",f.calc("mul",o,p),f.calc("mul",other,f.calc("sub",f.const("u64",L.D),p)))
    en=f.calc("sub",f.const("u64",L.D),ep)
    f.branch(f.cmp("eq",v["first"],f.const("u32",1)),"first",vals(v,"s parent child")+[ep,en],
        "ordinary",vals(v,"s parent child")+[ep,en,h])
    common="s:mutbuf parent:usize child:usize"
    v=f.block("first",common+" ep:u64 en:u64")
    f.jump("loop",vals(v,"s parent child")+[v["ep"],f.const("u64",0),f.const("u64",0),v["en"],f.const("usize",0),f.const("u64",0),f.const("u64",0)])
    v=f.block("ordinary",common+" ep:u64 en:u64 h:u64");same=f.calc("sub",f.const("u64",L.D),v["h"])
    coefficients=[f.calc("mul",v["ep"],same),f.calc("mul",v["ep"],v["h"]),f.calc("mul",v["en"],v["h"]),f.calc("mul",v["en"],same)]
    f.jump("loop",vals(v,"s parent child")+coefficients+[f.const("usize",0),f.const("u64",0),f.const("u64",0)])
    fields=common+" aa:u64 ab:u64 ba:u64 bb:u64 i:usize carrya:u64 carryb:u64"
    names="s parent child aa ab ba bb i carrya carryb";v=f.block("loop",fields)
    f.branch(f.cmp("lt",v["i"],f.const("usize",L.MASS_LIMBS)),"item",vals(v,names),"done",vals(v,"s carrya carryb"))
    v=f.block("item",fields)
    a=f.cast("u64",load(f,v["s"],word(f,plus(f,v["parent"],L.FRAME_MASS[0]),v["i"])))
    b=f.cast("u64",load(f,v["s"],word(f,plus(f,v["parent"],L.FRAME_MASS[1]),v["i"])))
    av=f.calc("add",f.calc("add",f.calc("mul",a,v["aa"]),f.calc("mul",b,v["ab"])),v["carrya"])
    bv=f.calc("add",f.calc("add",f.calc("mul",a,v["ba"]),f.calc("mul",b,v["bb"])),v["carryb"])
    store(f,v["s"],word(f,plus(f,v["child"],L.FRAME_MASS[0]),v["i"]),f.cast("u32",av))
    store(f,v["s"],word(f,plus(f,v["child"],L.FRAME_MASS[1]),v["i"]),f.cast("u32",bv))
    f.jump("loop",vals(v,"s parent child aa ab ba bb")+[f.calc("add",v["i"],f.const("usize",1),"usize"),f.calc("shr",av,f.const("u64",32)),f.calc("shr",bv,f.const("u64",32))])
    v=f.block("done","s:mutbuf carrya:u64 carryb:u64")
    flag(f,v["s"],f.op("u32","bit.or",f.cast("u32",v["carrya"]),f.cast("u32",v["carryb"])))
    f.ret(f.const("u32",0));return f.text()

def finish_terminal(f,v,reason):
    s,b=v["s"],v["b"];action=load(f,s,plus(f,b,L.FRAME_BEST_ACTION))
    copy(f,s,plus(f,b,L.FRAME_SCORE),plus(f,b,L.FRAME_BEST),L.SCORE_LIMBS+1)
    for offset,value in ((L.FRAME_REASON,f.const("u32",reason)),(L.FRAME_ACTION,action),(L.FRAME_RANK,action),
                         (L.FRAME_CHILDREN[0],f.const("u32",0xffffffff)),(L.FRAME_CHILDREN[1],f.const("u32",0xffffffff))):
        store(f,s,plus(f,b,offset),value)
    f.ret(f.const("u32",0))

def finish_observation(f,v,reason,rank,left,right):
    s,b=v["s"],v["b"]
    copy(f,s,plus(f,b,L.FRAME_SCORE),plus(f,b,L.FRAME_OBSERVED),L.SCORE_LIMBS+1)
    for offset,value in ((L.FRAME_REASON,f.const("u32",reason)),(L.FRAME_ACTION,f.const("u32",2)),
        (L.FRAME_RANK,rank),(L.FRAME_CHILDREN[0],left),(L.FRAME_CHILDREN[1],right)):
        store(f,s,plus(f,b,offset),value)
    f.ret(f.const("u32",0))

def node(depth):
    signature="s:mutbuf x:usize first:u32 prune:u32"
    common=signature+" b:usize";names="s x first prune b"
    f=Function("im_node_"+str(depth),signature,"u32","read,write,trap");v=f.args
    b=plus(f,L.NODE_BASE,f.calc("mul",v["x"],f.const("usize",L.FRAME_BYTES),"usize"))
    s=v["s"];increment(f,s,L.OUT_NODES)
    store(f,s,plus(f,b,L.FRAME_VISITED),f.const("u32",1))
    store(f,s,plus(f,b,L.FRAME_FIRST),v["first"]);store(f,s,plus(f,b,L.FRAME_DEPTH),f.const("u32",depth))
    f.call("im_add","u32",s,plus(f,b,L.FRAME_TOTAL),plus(f,b,L.FRAME_MASS[0]),plus(f,b,L.FRAME_MASS[1]),f.const("usize",L.MASS_LIMBS))
    f.branch(f.cmp("eq",v["first"],f.const("u32",1)),"genesis",vals(v,"s x first prune")+[b],"ordinary",vals(v,"s x first prune")+[b])
    for label,source in (("genesis",L.WORK_SCALE_GENESIS[depth]),("ordinary",L.WORK_SCALE_ORDINARY[depth])):
        v=f.block(label,common);copy(f,v["s"],plus(f,v["b"],L.FRAME_SCALE),source,L.SCORE_LIMBS);f.jump("mass",vals(v,names))
    v=f.block("mass",common)
    n=f.call("im_length","usize",v["s"],plus(f,v["b"],L.FRAME_TOTAL),f.const("usize",L.MASS_LIMBS))
    f.branch(f.cmp("eq",n,f.const("usize",0)),"empty",vals(v,names),"terminals",vals(v,names))
    v=f.block("empty",common);increment(f,v["s"],L.OUT_ZERO_MASS);finish_terminal(f,v,1)
    v=f.block("terminals",common);s,b=v["s"],v["b"];t0,t1,t2,t3,t4=L.WORK_SIGNED
    for action in (0,1):
        smul(f,s,t0,L.WORK_W[2*action],plus(f,b,L.FRAME_MASS[0]),L.MASS_LIMBS)
        smul(f,s,t1,L.WORK_W[2*action+1],plus(f,b,L.FRAME_MASS[1]),L.MASS_LIMBS)
        sadd(f,s,t2,t0,t1)
        smul(f,s,plus(f,b,L.FRAME_BEST) if action==0 else t2,t2,plus(f,b,L.FRAME_SCALE),15)
    cmp=f.call("im_signed_compare","u32",s,pointer(f,t2),plus(f,b,L.FRAME_BEST))
    f.branch(f.cmp("eq",cmp,f.const("u32",1)),"take_one",vals(v,names),"after_terminal",vals(v,names))
    v=f.block("take_one",common)
    copy(f,v["s"],plus(f,v["b"],L.FRAME_BEST),t2,L.SCORE_LIMBS+1)
    store(f,v["s"],plus(f,v["b"],L.FRAME_BEST_ACTION),f.const("u32",1));f.jump("after_terminal",vals(v,names))
    v=f.block("after_terminal",common)
    if depth==0:
        finish_terminal(f,v,2);return f.text()
    f.branch(f.cmp("eq",v["first"],f.const("u32",1)),"upper_genesis",vals(v,names),"upper_ordinary",vals(v,names))
    for label,source in (("upper_genesis",L.WORK_OBS_GENESIS[depth]),("upper_ordinary",L.WORK_OBS_ORDINARY[depth])):
        v=f.block(label,common)
        smul(f,v["s"],plus(f,v["b"],L.FRAME_UPPER),source,plus(f,v["b"],L.FRAME_TOTAL),L.MASS_LIMBS)
        f.jump("upper_check",vals(v,names))
    v=f.block("upper_check",common)
    cmp=f.call("im_signed_compare","u32",v["s"],plus(f,v["b"],L.FRAME_BEST),plus(f,v["b"],L.FRAME_UPPER))
    stop=f.all(f.cmp("eq",v["prune"],f.const("u32",1)),f.cmp("le",cmp,f.const("u32",1)))
    f.branch(stop,"upper_stop",vals(v,names),"discount",vals(v,names))
    v=f.block("upper_stop",common);increment(f,v["s"],L.OUT_UPPER_STOPS);finish_terminal(f,v,3)
    v=f.block("discount",common)
    n=f.call("im_length","usize",v["s"],pointer(f,L.WORK_G),f.const("usize",4))
    f.branch(f.cmp("eq",n,f.const("usize",0)),"zero_discount",vals(v,names),"expand",vals(v,names))
    v=f.block("zero_discount",common);s,b=v["s"],v["b"];increment(f,s,L.OUT_ZERO_GAMMA)
    negative_product(f,s,t4,L.WORK_C,32,plus(f,b,L.FRAME_TOTAL),L.MASS_LIMBS)
    smul(f,s,plus(f,b,L.FRAME_OBSERVED),t4,plus(f,b,L.FRAME_SCALE),15)
    cmp=f.call("im_signed_compare","u32",s,plus(f,b,L.FRAME_OBSERVED),plus(f,b,L.FRAME_BEST))
    f.branch(f.cmp("eq",cmp,f.const("u32",1)),"zero_observe",vals(v,names),"zero_terminal",vals(v,names))
    v=f.block("zero_observe",common);finish_observation(f,v,4,f.const("u32",2),f.const("u32",0),f.const("u32",0))
    v=f.block("zero_terminal",common);finish_terminal(f,v,5)
    v=f.block("expand",common);s,b=v["s"],v["b"]
    left=f.calc("add",f.calc("mul",v["x"],f.const("usize",2),"usize"),f.const("usize",1),"usize")
    right=f.calc("add",left,f.const("usize",1),"usize")
    bl=plus(f,L.NODE_BASE,f.calc("mul",left,f.const("usize",L.FRAME_BYTES),"usize"))
    br=plus(f,L.NODE_BASE,f.calc("mul",right,f.const("usize",L.FRAME_BYTES),"usize"))
    f.call("im_child_mass","u32",s,b,bl,f.const("u32",0),v["first"])
    f.call("im_child_mass","u32",s,b,br,f.const("u32",1),v["first"]);increment(f,s,L.OUT_KERNELS,2)
    f.call("im_node_"+str(depth-1),"u32",s,left,f.const("u32",0),v["prune"])
    f.call("im_node_"+str(depth-1),"u32",s,right,f.const("u32",0),v["prune"])
    sadd(f,s,t0,plus(f,bl,L.FRAME_SCORE),plus(f,br,L.FRAME_SCORE))
    smul(f,s,plus(f,b,L.FRAME_OBSERVED),t0,L.WORK_G,4)
    negative_product(f,s,t4,L.WORK_C,32,plus(f,b,L.FRAME_TOTAL),L.MASS_LIMBS)
    smul(f,s,t4,t4,plus(f,b,L.FRAME_SCALE),15)
    sadd(f,s,plus(f,b,L.FRAME_OBSERVED),plus(f,b,L.FRAME_OBSERVED),t4)
    cmp=f.call("im_signed_compare","u32",s,plus(f,b,L.FRAME_OBSERVED),plus(f,b,L.FRAME_BEST))
    f.branch(f.cmp("eq",cmp,f.const("u32",1)),"observe",vals(v,names)+[bl,br],"terminal",vals(v,names))
    v=f.block("terminal",common);finish_terminal(f,v,7)
    v=f.block("observe",common+" bl:usize br:usize")
    left=load(f,v["s"],plus(f,v["bl"],L.FRAME_RANK));right=load(f,v["s"],plus(f,v["br"],L.FRAME_RANK))
    rank=f.calc("add",f.calc("add",f.const("u32",2),f.calc("mul",left,f.const("u32",L.ROWS[depth-1]),"u32"),"u32"),right,"u32")
    finish_observation(f,v,6,rank,left,right);return f.text()

def kernel():
    common,names="c:readbuf q:readbuf s:mutbuf","c q s"
    f=Function("integer_mass_bellman",common,"u32","read,write,trap");v=f.args
    good=f.all(*(f.cmp("eq",f.op("usize","buffer.len",v[n]),f.const("usize",size))
        for n,size in (("c",L.CONFIG_BYTES),("q",L.QUERY_BYTES),("s",L.OUTPUT_BYTES))))
    f.branch(good,"headers",vals(v,names),"error10")
    v=f.block("headers",common);checks=[]
    fixed=((0,int.from_bytes(L.CONFIG_MAGIC,"little")),(4,2),(8,2),(12,3),(16,L.D),(20,4096),
        (24,L.SCORE_LIMBS),(28,L.MASS_LIMBS),(40,L.CONFIG_BYTES),(44,1),(48,0),(52,0),(56,0),(60,0))
    for p,x in fixed:checks.append(f.cmp("eq",load(f,v["c"],p,True),f.const("u32",x)))
    for p,x in ((0,int.from_bytes(L.OUTPUT_MAGIC,"little")),(4,1),(8,L.SCORE_LIMBS),(12,L.MASS_LIMBS)):
        checks.append(f.cmp("eq",load(f,v["s"],p),f.const("u32",x)))
    checks.extend((f.cmp("eq",load(f,v["q"],0,True),f.const("u32",int.from_bytes(L.QUERY_MAGIC,"little"))),
        f.cmp("le",load(f,v["q"],4,True),f.const("u32",1)),f.cmp("le",load(f,v["q"],8,True),f.const("u32",3)),
        f.cmp("le",load(f,v["q"],12,True),f.const("u32",1))))
    f.branch(f.all(*checks),"domain",vals(v,names),"error10")
    v=f.block("domain",common)
    qw=f.call("im_length_ro","usize",v["c"],pointer(f,L.CONFIG_QW),f.const("usize",32))
    qg=f.call("im_length_ro","usize",v["c"],pointer(f,L.CONFIG_QG),f.const("usize",4))
    good=f.all(f.cmp("gt",qw,f.const("usize",0)),f.cmp("gt",qg,f.const("usize",0)),
        f.cmp("le",load(f,v["c"],32,True),f.const("u32",L.D)),f.cmp("le",load(f,v["c"],36,True),f.const("u32",L.D//2)))
    f.branch(good,"discount_range",vals(v,names),"error11")
    v=f.block("discount_range",common)
    cmp=f.call("im_compare_ro","u32",v["c"],pointer(f,L.CONFIG_G),pointer(f,L.CONFIG_QG),f.const("usize",4))
    f.branch(f.cmp("eq",cmp,f.const("u32",1)),"error11",[],"cost_0",vals(v,names))
    for i,p in enumerate((L.CONFIG_C,)+L.CONFIG_CA):
        v=f.block("cost_"+str(i),common)
        cmp=f.call("im_compare_ro","u32",v["c"],pointer(f,p),pointer(f,L.CONFIG_QW),f.const("usize",32))
        nxt="cost_"+str(i+1) if i<2 else "utility_0"
        f.branch(f.cmp("eq",cmp,f.const("u32",1)),"error11",[],nxt,vals(v,names))
    for i,p in enumerate(L.CONFIG_U):
        prefix="utility_"+str(i);nxt="utility_"+str(i+1) if i<3 else "initialize"
        v=f.block(prefix,common)
        cmp=f.call("im_compare_ro","u32",v["c"],pointer(f,p+4),pointer(f,L.CONFIG_QW),f.const("usize",32))
        f.branch(f.cmp("eq",cmp,f.const("u32",1)),"error11",[],prefix+"_sign",vals(v,names))
        v=f.block(prefix+"_sign",common);sign=load(f,v["c"],p,True)
        f.branch(f.cmp("le",sign,f.const("u32",1)),prefix+"_zero",vals(v,names)+[sign],"error11")
        v=f.block(prefix+"_zero",common+" sign:u32")
        f.branch(f.cmp("eq",v["sign"],f.const("u32",0)),nxt,vals(v,names),prefix+"_negative",vals(v,names))
        v=f.block(prefix+"_negative",common)
        n=f.call("im_length_ro","usize",v["c"],pointer(f,p+4),f.const("usize",32))
        f.branch(f.cmp("gt",n,f.const("usize",0)),nxt,vals(v,names),"error11")

    v=f.block("initialize",common);s=v["s"]
    zero(f,s,16,(L.OUTPUT_BYTES-16)//4)
    for p,src in ((L.OUT_P,32),(L.OUT_H,36)):store(f,s,p,load(f,v["c"],src,True))
    for p,src in ((L.OUT_FIRST,4),(L.OUT_HORIZON,8),(L.OUT_PRUNE,12)):store(f,s,p,load(f,v["q"],src,True))
    f.call("im_prepare","u32",v["c"],s)
    for i,p in enumerate(L.FRAME_MASS):
        copy_ro(f,v["q"],s,L.NODE_BASE+p,16+i*4*L.INPUT_MASS_LIMBS,L.INPUT_MASS_LIMBS)
    f.jump("choose_0",[s,load(f,v["q"],4,True),load(f,v["q"],8,True),load(f,v["q"],12,True)])
    dispatch="s:mutbuf first:u32 depth:u32 prune:u32"
    for depth in range(4):
        v=f.block("choose_"+str(depth),dispatch)
        if depth<3:
            f.branch(f.cmp("eq",v["depth"],f.const("u32",depth)),"run_"+str(depth),vals(v,"s first prune"),
                "choose_"+str(depth+1),vals(v,"s first depth prune"))
        else:f.jump("run_3",vals(v,"s first prune"))
        v=f.block("run_"+str(depth),"s:mutbuf first:u32 prune:u32")
        f.call("im_node_"+str(depth),"u32",v["s"],f.const("usize",0),v["first"],v["prune"])
        f.jump("complete",[v["s"]])
    v=f.block("complete","s:mutbuf");s=v["s"]
    umul(f,s,L.OUT_DENOMINATOR,L.WORK_QW,32,L.NODE_BASE+L.FRAME_SCALE,15)
    f.branch(f.cmp("eq",load(f,s,L.OUT_OVERFLOW),f.const("u32",0)),"commit",[s],"error15")
    v=f.block("commit","s:mutbuf");s=v["s"]
    copy(f,s,L.OUT_SCORE,L.NODE_BASE+L.FRAME_SCORE,L.SCORE_LIMBS+1)
    for dst,src in ((L.OUT_ACTION,L.FRAME_ACTION),(L.OUT_RANK,L.FRAME_RANK),
                    (L.OUT_CHILDREN[0],L.FRAME_CHILDREN[0]),(L.OUT_CHILDREN[1],L.FRAME_CHILDREN[1])):
        store(f,s,dst,load(f,s,L.NODE_BASE+src))
    store(f,s,L.OUT_COMMIT,f.const("u32",1));f.ret(f.const("u32",0))
    for error in (10,11,15):
        f.block("error"+str(error));f.ret(f.const("u32",error))
    return f.text()

def source():
    return ("hia-asm.v1 hepta.hia.program.v8 integer_mass_bellman_v1\n"+byte_helpers()+vector_helpers()
        +multiply_helper()+signed_helpers()+prepare_constants()+mass_helper()
        +"".join(node(depth) for depth in range(4))+kernel())

if __name__=="__main__":
    target=Path(__file__).with_name("integer_mass_bellman.hepta")
    value=source()
    if target.exists() and target.read_text()!=value:raise ValueError("refuse replacement of different generated source")
    target.write_text(value)
