"""Author a NEW restricted unit-weight odd53/shift124 HIA Core v9.
Source generation only: no HIA verification, compilation, native call or Gram evaluation.
The original six-limb image and the R2 trigram run are not changed.
"""
import hashlib,json,types
from pathlib import Path
AUTHOR=Path(__file__).with_name("core_author_reference.py")
AUTHOR_SHA="9240af0f1287cbb8fc4fa6732be3ff67c79a8e99f94123b100f24e0a8518ffc1"
author_raw=AUTHOR.read_bytes()
if hashlib.sha256(author_raw).hexdigest()!=AUTHOR_SHA:
    raise ValueError("frozen IR author reference identity differs")
MODULE=types.ModuleType("_pft_frozen_core_author_reference")
MODULE.__file__=str(AUTHOR)
exec(compile(author_raw,str(AUTHOR),"exec",dont_inherit=True),MODULE.__dict__)
BASE=1<<31
SLOTS=561
MAG=561
CANONICAL_WORDS=5610
MANTISSA=5610
ROW_QUOTIENT=5676
ROW_REMAINDER=5709
ROW_SIGN=5742
PRODUCT=5775
TERM=5779
WORDS=5832
WORKSPACE_BYTES=WORDS*8

class B(MODULE.Block):
    def cast(self,value,typ,mode="checked"):
        return self.op("int.cast",[value],typ,{"mode":mode})
    def call(self,function,arguments):
        return self.op("call",arguments,"u32",{"function":function})
    def retvalue(self,value):
        self.term={"op":"ret","values":[value]}
    def at(self,base,variable,stride=1):
        offset=variable if stride==1 else self.calc("mul",variable,self.const(stride))
        return self.calc("add",self.const(base),offset)
    def low_high(self,value):
        return (self.op("bit.and",[value,self.const(BASE-1,"u64")],"u64"),
                self.calc("shr",value,self.const(31,"u64"),"u64"))

class Flow:
    def __init__(self,name,base):
        self.name,self.base,self.blocks=name,list(base),[]
    def block(self,name,extra=(),base=True):
        b=B(name,(self.base if base else [])+list(extra));self.blocks.append(b);return b
    def statuses(self,rows):
        for name,code in rows:self.block(name,base=False).ret(code)
    def finish(self):
        return {"name":self.name,"params":self.blocks[0].params,
                "returns":["u32"],"effects":["read","write","trap"],
                "entry":"entry","blocks":[b.document() for b in self.blocks]}

def product_shift():
    """Private producer: admitted nonzero 31+22-bit magnitudes and coupled shift.

    Four partial products fit u64. Only nonzero effective product limbs are
    scattered; out-of-range nonzero bits are refused, never silently discarded.
    """
    keys=("buf","left","right","whole","bits")
    f=Flow("unit53_shift_term",[("buf","mutbuf"),("left","usize"),("right","usize"),("whole","usize"),("bits","u64")])
    b=f.block("entry");buf,left,right,whole,bits=(b.v[k] for k in keys)
    valid=b.op("bool.and",[b.cmp("le",whole,b.const(7)),b.cmp("le",bits,b.const(30,"u64"))],"bool")
    b.branch(valid,"make_product",(buf,left,right,whole,bits),"bad_shift")
    b=f.block("make_product");buf,left,right,whole,bits=(b.v[k] for k in keys)
    a0=b.load(buf,left);a1=b.load(buf,b.calc("add",left,b.const(1)))
    z0=b.load(buf,right);z1=b.load(buf,b.calc("add",right,b.const(1)))
    p00=b.calc("mul",a0,z0,"u64");d0,c0=b.low_high(p00)
    cross=b.calc("add",b.calc("add",b.calc("mul",a0,z1,"u64"),b.calc("mul",a1,z0,"u64"),"u64"),c0,"u64")
    d1,c1=b.low_high(cross)
    high=b.calc("add",b.calc("mul",a1,z1,"u64"),c1,"u64");d2,d3=b.low_high(high)
    for i,digit in enumerate((d0,d1,d2,d3)):b.store(buf,b.const(PRODUCT+i),digit)
    b.branch(b.cmp("lt",d3,b.const(1<<13,"u64")),"clear_term",(buf,left,right,whole,bits),"bad_product")
    b=f.block("clear_term");buf,left,right,whole,bits=(b.v[k] for k in keys)
    for i in range(9):b.store(buf,b.const(TERM+i),b.const(0,"u64"))
    b.jump("scatter_0",buf,left,right,whole,bits)
    for i in range(4):
        next_name="scatter_"+str(i+1) if i<3 else "finish"
        b=f.block("scatter_"+str(i));buf,left,right,whole,bits=(b.v[k] for k in keys)
        digit=b.load(buf,b.const(PRODUCT+i))
        b.branch(b.cmp("eq",digit,b.const(0,"u64")),next_name,(buf,left,right,whole,bits),
                 "target_"+str(i),(buf,left,right,whole,bits,digit))
        b=f.block("target_"+str(i),[("digit","u64")]);buf,left,right,whole,bits,digit=(b.v[k] for k in (*keys,"digit"))
        where=b.calc("add",whole,b.const(i))
        b.branch(b.cmp("lt",where,b.const(8)),"low_"+str(i),(buf,left,right,whole,bits,digit,where),"bad_target")
        b=f.block("low_"+str(i),[("digit","u64"),("where","usize")])
        buf,left,right,whole,bits,digit,where=(b.v[k] for k in (*keys,"digit","where"))
        shifted=b.calc("shl",digit,bits,"u64")
        low=b.op("bit.and",[shifted,b.const(BASE-1,"u64")],"u64")
        high=b.calc("shr",digit,b.calc("sub",b.const(31,"u64"),bits,"u64"),"u64")
        location=b.at(TERM,where);previous=b.load(buf,location)
        # Previous contains only the preceding upper bits, in low 'bits'
        # positions. This low part has zeros in those same positions.
        b.store(buf,location,b.op("bit.or",[previous,low],"u64"))
        b.branch(b.cmp("eq",high,b.const(0,"u64")),next_name,(buf,left,right,whole,bits),
                 "high_"+str(i),(buf,left,right,whole,bits,where,high))
        b=f.block("high_"+str(i),[("where","usize"),("high","u64")])
        buf,left,right,whole,bits,where,high=(b.v[k] for k in (*keys,"where","high"))
        target=b.calc("add",where,b.const(1))
        b.branch(b.cmp("lt",target,b.const(8)),"high_store_"+str(i),(buf,left,right,whole,bits,target,high),"bad_target")
        b=f.block("high_store_"+str(i),[("target","usize"),("high","u64")])
        buf,left,right,whole,bits,target,high=(b.v[k] for k in (*keys,"target","high"))
        b.store(buf,b.at(TERM,target),high)
        b.jump(next_name,buf,left,right,whole,bits)
    b=f.block("finish");buf=b.v["buf"]
    b.branch(b.cmp("eq",b.load(buf,b.const(TERM+8)),b.const(0,"u64")),"success",(),"bad_target")
    f.statuses([("success",0),("bad_shift",1),("bad_product",2),("bad_target",3)])
    return f.finish()

def accumulator9():
    """Private signed-magnitude accumulator for an admitted nonzero TERM.

    Main skips zero source products. Copy/add/subtract are unrolled across nine
    limbs; equal magnitudes clear the sign and all limbs. No term-zero scan is
    needed under this explicit producer precondition.
    """
    keys=("buf","t","sgn")
    f=Flow("unit9_accumulate",[("buf","mutbuf"),("t","usize"),("sgn","i64")])
    b=f.block("entry");buf,t,sgn=(b.v[k] for k in keys)
    acc_sign=b.cast(b.load(buf,t),"i64","wrap")
    b.branch(b.cmp("eq",acc_sign,b.const(0,"i64")),"copy",(buf,t,sgn),"sign_match",(buf,t,sgn,acc_sign))
    b=f.block("copy");buf,t,sgn=(b.v[k] for k in keys);base=b.at(MAG,t,9)
    for q in range(9):b.store(buf,b.calc("add",base,b.const(q)),b.load(buf,b.const(TERM+q)))
    b.jump("write_sign",buf,t,sgn)
    b=f.block("sign_match",[("acc_sign","i64")]);buf,t,sgn,acc_sign=(b.v[k] for k in (*keys,"acc_sign"))
    b.branch(b.cmp("eq",acc_sign,sgn),"add",(buf,t,sgn),"compare_8",(buf,t,sgn,acc_sign))
    b=f.block("add");buf,t,sgn=(b.v[k] for k in keys);base=b.at(MAG,t,9);carry=b.const(0,"u64")
    for q in range(9):
        where=b.calc("add",base,b.const(q));a=b.load(buf,where);z=b.load(buf,b.const(TERM+q))
        value=b.calc("add",b.calc("add",a,z,"u64"),carry,"u64")
        low,carry=b.low_high(value);b.store(buf,where,low)
    b.branch(b.cmp("eq",carry,b.const(0,"u64")),"write_sign",(buf,t,sgn),"bad_carry")
    for q in range(8,-1,-1):
        b=f.block("compare_"+str(q),[("acc_sign","i64")]);buf,t,sgn,acc_sign=(b.v[k] for k in (*keys,"acc_sign"))
        a=b.load(buf,b.calc("add",b.at(MAG,t,9),b.const(q)));z=b.load(buf,b.const(TERM+q))
        equal_target="compare_"+str(q-1) if q else "clear"
        equal_arguments=(buf,t,sgn,acc_sign) if q else (buf,t,b.const(0,"i64"))
        b.branch(b.cmp("eq",a,z),equal_target,equal_arguments,"choose_larger",(buf,t,sgn,acc_sign,a,z))
    b=f.block("choose_larger",[("acc_sign","i64"),("a","u64"),("z","u64")])
    buf,t,sgn,acc_sign,a,z=(b.v[k] for k in (*keys,"acc_sign","a","z"))
    larger=b.cmp("gt",a,z);selected=b.op("select",[larger,acc_sign,sgn],"i64")
    b.jump("subtract",buf,t,selected,larger)
    b=f.block("subtract",[("larger","bool")]);buf,t,sgn,larger=(b.v[k] for k in (*keys,"larger"))
    base=b.at(MAG,t,9);borrow=b.const(0,"i64")
    for q in range(9):
        where=b.calc("add",base,b.const(q));a=b.load(buf,where);z=b.load(buf,b.const(TERM+q))
        large=b.cast(b.op("select",[larger,a,z],"u64"),"i64")
        small=b.cast(b.op("select",[larger,z,a],"u64"),"i64")
        difference=b.calc("sub",b.calc("sub",large,small,"i64"),borrow,"i64")
        negative=b.cmp("lt",difference,b.const(0,"i64"))
        adjustment=b.op("select",[negative,b.const(BASE,"i64"),b.const(0,"i64")],"i64")
        digit=b.cast(b.calc("add",difference,adjustment,"i64"),"u64")
        b.store(buf,where,digit)
        borrow=b.op("select",[negative,b.const(1,"i64"),b.const(0,"i64")],"i64")
    b.branch(b.cmp("eq",borrow,b.const(0,"i64")),"write_sign",(buf,t,sgn),"bad_borrow")
    b=f.block("clear");buf,t,sgn=(b.v[k] for k in keys);base=b.at(MAG,t,9)
    for q in range(9):b.store(buf,b.calc("add",base,b.const(q)),b.const(0,"u64"))
    b.jump("write_sign",buf,t,sgn)
    b=f.block("write_sign");buf,t,sgn=(b.v[k] for k in keys)
    top=b.load(buf,b.calc("add",b.at(MAG,t,9),b.const(8)))
    b.branch(b.cmp("lt",top,b.const(32,"u64")),"commit_sign",(buf,t,sgn),"bad_top")
    b=f.block("commit_sign");buf,t,sgn=(b.v[k] for k in keys)
    b.store(buf,t,b.cast(sgn,"u64","wrap"));b.ret(0)
    f.statuses([("bad_carry",1),("bad_borrow",2),("bad_top",3)])
    return f.finish()

def gram9():
    f=Flow("pft_unit_f64_gram9",[("x","readbuf"),("buf","mutbuf")])
    mk=[("m","usize"),("k","usize")]
    row=mk+[("r","usize")]
    col=row+[("j","usize")]
    outer=col+[("t","usize")]
    pair=col+[("ell","usize"),("t","usize")]
    b=f.block("entry");x,buf=b.v["x"],b.v["buf"]
    lx=b.op("buffer.len",[x],"usize");lb=b.op("buffer.len",[buf],"usize")
    valid=b.op("bool.and",[b.cmp("ge",lx,b.const(16)),b.cmp("eq",lb,b.const(WORKSPACE_BYTES))],"bool")
    b.branch(valid,"dimensions",(x,buf),"bad_length")
    b=f.block("dimensions");x,buf=b.v["x"],b.v["buf"]
    m=b.cast(b.load(x,b.const(0)),"usize");k=b.cast(b.load(x,b.const(1)),"usize")
    vm=b.op("bool.and",[b.cmp("ge",m,b.const(1)),b.cmp("le",m,b.const(32))],"bool")
    vk=b.op("bool.and",[b.cmp("ge",k,b.const(1)),b.cmp("le",k,b.const(33))],"bool")
    b.branch(b.op("bool.and",[vm,vk],"bool"),"exact_length",(x,buf,m,k),"bad_dimensions")
    b=f.block("exact_length",mk);x,buf,m,k=(b.v[n] for n in ("x","buf","m","k"))
    count=b.calc("add",b.const(2),b.calc("mul",m,k));length=b.op("buffer.len",[x],"usize")
    b.branch(b.cmp("eq",length,b.offset(count)),"validate_test",(x,buf,m,k,b.const(0)),"bad_length")
    # All packed entries are admitted before the first workspace write.
    b=f.block("validate_test",mk+[("q","usize")]);x,buf,m,k,q=(b.v[n] for n in ("x","buf","m","k","q"))
    b.branch(b.cmp("lt",q,b.calc("mul",m,k)),"validate_word",(x,buf,m,k,q),"zero_test",(x,buf,m,k,b.const(0)))
    b=f.block("validate_word",mk+[("q","usize")]);x,buf,m,k,q=(b.v[n] for n in ("x","buf","m","k","q"))
    word=b.load(x,b.at(2,q));reserved=b.calc("shr",word,b.const(61,"u64"),"u64")
    b.branch(b.cmp("eq",reserved,b.const(0,"u64")),"validate_zero",(x,buf,m,k,q,word),"bad_reserved")
    b=f.block("validate_zero",mk+[("q","usize"),("word","u64")]);x,buf,m,k,q,word=(b.v[n] for n in ("x","buf","m","k","q","word"))
    odd=b.op("bit.and",[word,b.const((1<<53)-1,"u64")],"u64")
    b.branch(b.cmp("eq",odd,b.const(0,"u64")),"zero_encoding",(x,buf,m,k,q,word),"validate_odd",(x,buf,m,k,q,word,odd))
    b=f.block("zero_encoding",mk+[("q","usize"),("word","u64")]);x,buf,m,k,q,word=(b.v[n] for n in ("x","buf","m","k","q","word"))
    b.branch(b.cmp("eq",word,b.const(0,"u64")),"validate_test",(x,buf,m,k,b.calc("add",q,b.const(1))),"bad_zero")
    b=f.block("validate_odd",mk+[("q","usize"),("word","u64"),("odd","u64")])
    x,buf,m,k,q,word,odd=(b.v[n] for n in ("x","buf","m","k","q","word","odd"))
    low=b.op("bit.and",[odd,b.const(1,"u64")],"u64")
    b.branch(b.cmp("eq",low,b.const(1,"u64")),"validate_shift",(x,buf,m,k,q,word,odd),"bad_odd")
    b=f.block("validate_shift",mk+[("q","usize"),("word","u64"),("odd","u64")])
    x,buf,m,k,q,word,odd=(b.v[n] for n in ("x","buf","m","k","q","word","odd"))
    shift=b.op("bit.and",[b.calc("shr",word,b.const(53,"u64"),"u64"),b.const(127,"u64")],"u64")
    b.branch(b.cmp("le",shift,b.const(123,"u64")),"validate_coupled",(x,buf,m,k,q,odd,shift),"bad_shift")
    b=f.block("validate_coupled",mk+[("q","usize"),("odd","u64"),("shift","u64")])
    x,buf,m,k,q,odd,shift=(b.v[n] for n in ("x","buf","m","k","q","odd","shift"))
    b.branch(b.cmp("le",shift,b.const(71,"u64")),"validate_test",(x,buf,m,k,b.calc("add",q,b.const(1))),
             "validate_high_shift",(x,buf,m,k,q,odd,shift))
    b=f.block("validate_high_shift",mk+[("q","usize"),("odd","u64"),("shift","u64")])
    x,buf,m,k,q,odd,shift=(b.v[n] for n in ("x","buf","m","k","q","odd","shift"))
    # This block is reached only for 72..123; shift distance is 1..52.
    distance=b.calc("sub",b.const(124,"u64"),shift,"u64")
    bound=b.calc("shl",b.const(1,"u64"),distance,"u64")
    b.branch(b.cmp("lt",odd,bound),"validate_test",(x,buf,m,k,b.calc("add",q,b.const(1))),"bad_coupled")
    b=f.block("zero_test",mk+[("q","usize")]);x,buf,m,k,q=(b.v[n] for n in ("x","buf","m","k","q"))
    b.branch(b.cmp("lt",q,b.const(WORDS)),"zero_write",(x,buf,m,k,q),"row_test",(x,buf,m,k,b.const(0)))
    b=f.block("zero_write",mk+[("q","usize")]);x,buf,m,k,q=(b.v[n] for n in ("x","buf","m","k","q"))
    b.store(buf,q,b.const(0,"u64"));b.jump("zero_test",x,buf,m,k,b.calc("add",q,b.const(1)))
    b=f.block("row_test",row);x,buf,m,k,r=(b.v[n] for n in ("x","buf","m","k","r"))
    b.branch(b.cmp("lt",r,m),"col_test",(x,buf,m,k,r,b.const(0)),"success")
    b=f.block("col_test",col);x,buf,m,k,r,j=(b.v[n] for n in ("x","buf","m","k","r","j"))
    b.branch(b.cmp("lt",j,k),"col_prepare",(x,buf,m,k,r,j),"pair_outer",(x,buf,m,k,r,b.const(0),b.const(0)))
    b=f.block("col_prepare",col);x,buf,m,k,r,j=(b.v[n] for n in ("x","buf","m","k","r","j"))
    index=b.calc("add",b.const(2),b.calc("add",b.calc("mul",r,k),j))
    word=b.load(x,index);odd=b.op("bit.and",[word,b.const((1<<53)-1,"u64")],"u64")
    shift=b.op("bit.and",[b.calc("shr",word,b.const(53,"u64"),"u64"),b.const(127,"u64")],"u64")
    negative=b.cmp("ne",b.op("bit.and",[word,b.const(1<<60,"u64")],"u64"),b.const(0,"u64"))
    nonzero_sign=b.op("select",[negative,b.const(-1,"i64"),b.const(1,"i64")],"i64")
    sign=b.op("select",[b.cmp("eq",odd,b.const(0,"u64")),b.const(0,"i64"),nonzero_sign],"i64")
    lo,hi=b.low_high(odd);location=b.at(MANTISSA,j,2)
    b.store(buf,location,lo);b.store(buf,b.calc("add",location,b.const(1)),hi)
    quotient=b.calc("div",shift,b.const(31,"u64"),"u64")
    remainder=b.calc("sub",shift,b.calc("mul",quotient,b.const(31,"u64"),"u64"),"u64")
    b.store(buf,b.at(ROW_QUOTIENT,j),quotient);b.store(buf,b.at(ROW_REMAINDER,j),remainder)
    b.store(buf,b.at(ROW_SIGN,j),b.cast(sign,"u64","wrap"))
    b.jump("col_test",x,buf,m,k,r,b.calc("add",j,b.const(1)))
    b=f.block("pair_outer",outer);x,buf,m,k,r,j,t=(b.v[n] for n in ("x","buf","m","k","r","j","t"))
    b.branch(b.cmp("lt",j,k),"pair_inner",(x,buf,m,k,r,j,j,t),"row_count",(x,buf,m,k,r,t))
    b=f.block("pair_inner",pair);x,buf,m,k,r,j,ell,t=(b.v[n] for n in ("x","buf","m","k","r","j","ell","t"))
    b.branch(b.cmp("lt",ell,k),"pair_gate",(x,buf,m,k,r,j,ell,t),"pair_outer",(x,buf,m,k,r,b.calc("add",j,b.const(1)),t))
    b=f.block("pair_gate",pair);x,buf,m,k,r,j,ell,t=(b.v[n] for n in ("x","buf","m","k","r","j","ell","t"))
    sj=b.cast(b.load(buf,b.at(ROW_SIGN,j)),"i64","wrap");sl=b.cast(b.load(buf,b.at(ROW_SIGN,ell)),"i64","wrap")
    sign=b.calc("mul",sj,sl,"i64")
    b.branch(b.cmp("eq",sign,b.const(0,"i64")),"pair_next",(x,buf,m,k,r,j,ell,t),
             "pair_shift",(x,buf,m,k,r,j,ell,t,sign))
    b=f.block("pair_shift",pair+[("sgn","i64")]);x,buf,m,k,r,j,ell,t,sgn=(b.v[n] for n in ("x","buf","m","k","r","j","ell","t","sgn"))
    qj=b.load(buf,b.at(ROW_QUOTIENT,j));ql=b.load(buf,b.at(ROW_QUOTIENT,ell))
    rj=b.load(buf,b.at(ROW_REMAINDER,j));rl=b.load(buf,b.at(ROW_REMAINDER,ell))
    rem_sum=b.calc("add",rj,rl,"u64")
    carry=b.op("select",[b.cmp("ge",rem_sum,b.const(31,"u64")),b.const(1,"u64"),b.const(0,"u64")],"u64")
    whole=b.cast(b.calc("add",b.calc("add",qj,ql,"u64"),carry,"u64"),"usize")
    bits=b.calc("sub",rem_sum,b.calc("mul",carry,b.const(31,"u64"),"u64"),"u64")
    status=b.call("unit53_shift_term",[buf,b.at(MANTISSA,j,2),b.at(MANTISSA,ell,2),whole,bits])
    b.branch(b.cmp("eq",status,b.const(0,"u32")),"pair_accumulate",(x,buf,m,k,r,j,ell,t,sgn),"internal_product",(status,))
    b=f.block("pair_accumulate",pair+[("sgn","i64")]);x,buf,m,k,r,j,ell,t,sgn=(b.v[n] for n in ("x","buf","m","k","r","j","ell","t","sgn"))
    status=b.call("unit9_accumulate",[buf,t,sgn])
    b.branch(b.cmp("eq",status,b.const(0,"u32")),"pair_next",(x,buf,m,k,r,j,ell,t),"internal_accumulate",(status,))
    b=f.block("pair_next",pair);x,buf,m,k,r,j,ell,t=(b.v[n] for n in ("x","buf","m","k","r","j","ell","t"))
    b.jump("pair_inner",x,buf,m,k,r,j,b.calc("add",ell,b.const(1)),b.calc("add",t,b.const(1)))
    b=f.block("row_count",row+[("t","usize")]);x,buf,m,k,r,t=(b.v[n] for n in ("x","buf","m","k","r","t"))
    expected=b.calc("div",b.calc("mul",k,b.calc("add",k,b.const(1))),b.const(2))
    b.branch(b.cmp("eq",t,expected),"row_test",(x,buf,m,k,b.calc("add",r,b.const(1))),"bad_count")
    for name,offset in (("internal_product",100),("internal_accumulate",200)):
        b=f.block(name,[("status","u32")],base=False)
        b.retvalue(b.calc("add",b.v["status"],b.const(offset,"u32"),"u32"))
    f.statuses([("success",0),("bad_length",1),("bad_dimensions",2),("bad_reserved",3),
                ("bad_zero",4),("bad_odd",5),("bad_shift",6),("bad_coupled",7),("bad_count",8)])
    return f.finish()

def document():
    return {"schema":"hepta.hia.program.v9","module":"pft_unit_f64_gram9_v1",
            "functions":[product_shift(),accumulator9(),gram9()]}

if __name__=="__main__":
    output=Path(__file__).with_name("unit_f64_gram9.core.json")
    data=document()
    raw=(json.dumps(data,sort_keys=True,separators=(",",":"))+"\n").encode()
    if output.exists():
        if output.read_bytes()!=raw:raise ValueError("retained new Core source differs")
    else:
        with output.open("xb") as f:f.write(raw)
    print(json.dumps({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
        "workspace_bytes":WORKSPACE_BYTES,"canonical_words":CANONICAL_WORDS,
        "functions":[{"name":fn["name"],"blocks":len(fn["blocks"]),
                      "operations":sum(len(b["ops"]) for b in fn["blocks"])} for fn in data["functions"]],
        "HIA_verifier_calls":0,"HIA_compile_calls":0,"native_calls":0,"Gram_evaluations":0}))
