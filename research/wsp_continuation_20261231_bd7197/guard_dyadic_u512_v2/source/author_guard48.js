// SOURCE-ONLY DRAFT. Do not run the author, SDK, VM or native entry without a new review/admission.
// The caller must bind the entire original Core JSON to blob
// 84a2081b01a2148afb46fb0fbed3aa7e59961653 before calling this metadata author.
// This author does not decode task arrays or invoke any target.
function makeGuard48Program(originalCore) {
"use strict";
if (!originalCore || originalCore.schema !== "hepta.hia.program.v9" ||
    originalCore.module !== "ndu_conditional_bound_u512_v1") throw Error("PINNED_CORE_REQUIRED");
const helperNames=["zero_words","set_u64","copy512","get32","put32","add512","sub512","cmp512","mul_u64"];
if (!Array.isArray(originalCore.functions) || originalCore.functions.length!==10 ||
    originalCore.functions.some((f,i)=>f.name!==(helperNames[i]||"ndu_conditional_bound_v1")))
  throw Error("PINNED_HELPER_ORDER_REQUIRED");
const functions=JSON.parse(JSON.stringify(originalCore.functions.slice(0,9)));
class Fn {
 constructor(name,types,returns=["u32"],effects=["read","write","trap"]){this.n=1;this.d={name,params:types.map(type=>this.v(type)),returns,effects,entry:"entry",blocks:[]};this.b={id:"entry",params:this.d.params,ops:[],term:null};this.d.blocks.push(this.b);}
 v(type){return{name:"v"+this.n++,type};}
 p(){return this.b.params.map(x=>x.name);}
 block(id,types){this.b={id,params:types.map(t=>this.v(t)),ops:[],term:null};this.d.blocks.push(this.b);return this.p();}
 op(type,op,args=[],attrs={}){const out=type?[this.v(type)]:[];this.b.ops.push({op,args,out,attrs});return out.length?out[0].name:null;}
 c(t,value){return this.op(t,"const",[],{value});}
 call(t,functionName,args){return this.op(t,"call",args,{function:functionName});}
 ret(...values){this.b.term={op:"ret",values};}
 jump(target,args=[]){this.b.term={op:"jump",target,args};}
 branch(cond,t,ta,e,ea){this.b.term={op:"branch",cond,then:{target:t,args:ta},else:{target:e,args:ea}};}
 status(n){this.ret(this.c("u32",n));}
}

const C=(f,t,n)=>f.c(t,n), U=(f,n)=>C(f,"usize",n), V=(f,n)=>C(f,"u64",n);
const ld=(f,b,o)=>f.op("u64","buffer.load.u64.le",[b,typeof o==="number"?U(f,o):o]);
const st=(f,b,o,x)=>f.op(null,"buffer.store.u64.le",[b,typeof o==="number"?U(f,o):o,x]);
const eq=(f,x,y)=>f.op("bool","compare.eq",[x,y]);
const lt=(f,x,y)=>f.op("bool","compare.lt",[x,y]);
const le=(f,x,y)=>f.op("bool","compare.le",[x,y]);
const band=(f,x,y)=>f.op("bool","bool.and",[x,y]);
const bor=(f,x,y)=>f.op("bool","bool.or",[x,y]);
const sel=(f,c,x,y)=>f.op("u64","select",[c,x,y]);
const add64=(f,x,y)=>f.op("u64","int.add.checked",[x,y]);
const sub64=(f,x,y)=>f.op("u64","int.sub.checked",[x,y]);
const xor01=(f,x,y)=>sel(f,eq(f,x,y),V(f,0),V(f,1));
const off=(f,p,n)=>f.op("usize","int.add.checked",[p,U(f,n)]);
const record=(f,out,p,i)=>ld(f,out,off(f,p,i*8));
const reg=n=>64+64*n;
const H=(f,name,args)=>f.call("u32",name,args);
const copy=(f,out,d,s)=>H(f,"copy512",[out,U(f,reg(d)),U(f,reg(s))]);
const add=(f,out,d,s)=>H(f,"add512",[out,U(f,reg(d)),U(f,reg(s))]);
const sub=(f,out,d,s)=>H(f,"sub512",[out,U(f,reg(d)),U(f,reg(s))]);
const set=(f,out,d,n)=>H(f,"set_u64",[out,U(f,reg(d)),n]);
const mul=(f,out,d,n)=>H(f,"mul_u64",[out,U(f,reg(d)),n]);
const cmp=(f,out,d,s)=>f.call("u32","cmp512",[out,U(f,reg(d)),U(f,reg(s))]);
const combine=(f,a,b)=>f.op("u32","bit.or",[a,b]);
const good=(f,s)=>eq(f,s,C(f,"u32",0));

// Every nonzero bounded IEEE value has |x|=n/2^k, with n fitting u64.
// k=0 may leave an even integer n. Zero is internally canonical sign=0,n=0,k=0.
// The original raw word is never rewritten.
{
 const f=new Fn("normalise_dyadic",["mutbuf","usize","u64","u64","u64"]);
 let [out,p,sign,n,k]=f.p();
 f.branch(eq(f,n,V(f,0)),"zero",[out,p],"loop",[out,p,sign,n,k]);
 [out,p]=f.block("zero",["mutbuf","usize"]);
 st(f,out,p,V(f,0));st(f,out,off(f,p,8),V(f,0));st(f,out,off(f,p,16),V(f,0));f.status(0);
 [out,p,sign,n,k]=f.block("loop",["mutbuf","usize","u64","u64","u64"]);
 const even=eq(f,f.op("u64","bit.and",[n,V(f,1)]),V(f,0));
 f.branch(band(f,lt(f,V(f,0),k),even),"halve",[out,p,sign,n,k],"write",[out,p,sign,n,k]);
 [out,p,sign,n,k]=f.block("halve",["mutbuf","usize","u64","u64","u64"]);
 f.jump("loop",[out,p,sign,f.op("u64","int.shr.checked",[n,V(f,1)]),sub64(f,k,V(f,1))]);
 [out,p,sign,n,k]=f.block("write",["mutbuf","usize","u64","u64","u64"]);
 st(f,out,p,sign);st(f,out,off(f,p,8),n);st(f,out,off(f,p,16),k);f.status(0);
 functions.push(f.d);
}
// maxexp is an INTERNAL constant:1024 for |h|<=2,1039 for mu/RMS<=2^16.
// policy INTERNAL:0 signed;1 nonnegative including either raw zero;2 strictly positive.
{
 const f=new Fn("decode_f64_bounded",["u64","mutbuf","usize","u64","u64"]);
 let [raw,out,p,maxexp,policy]=f.p();
 const sign=f.op("u64","int.shr.checked",[raw,V(f,63)]);
 const e=f.op("u64","bit.and",[f.op("u64","int.shr.checked",[raw,V(f,52)]),V(f,2047)]);
 const frac=f.op("u64","bit.and",[raw,V(f,4503599627370495)]);
 const zero=band(f,eq(f,e,V(f,0)),eq(f,frac,V(f,0)));
 const magnitude=bor(f,lt(f,e,maxexp),band(f,eq(f,e,maxexp),eq(f,frac,V(f,0))));
 const nonnegative=bor(f,eq(f,sign,V(f,0)),zero);
 const nonzero=f.op("bool","compare.ne",[f.op("u64","bit.or",[e,frac]),V(f,0)]);
 const strictPositive=band(f,eq(f,sign,V(f,0)),nonzero);
 const signOK=bor(f,eq(f,policy,V(f,0)),bor(f,band(f,eq(f,policy,V(f,1)),nonnegative),
   band(f,eq(f,policy,V(f,2)),strictPositive)));
 const config=band(f,bor(f,eq(f,maxexp,V(f,1024)),eq(f,maxexp,V(f,1039))),le(f,policy,V(f,2)));
 f.branch(band(f,config,band(f,magnitude,signOK)),"decode",[raw,out,p,sign,e,frac],"bad",[]);
 let s,ee,ff;[raw,out,p,s,ee,ff]=f.block("decode",["u64","mutbuf","usize","u64","u64","u64"]);
 const subnormal=eq(f,ee,V(f,0));
 const n=sel(f,subnormal,ff,add64(f,ff,V(f,4503599627370496)));
 const k=sel(f,subnormal,V(f,1074),sub64(f,V(f,1075),ee));
 f.ret(H(f,"normalise_dyadic",[out,p,s,n,k]));
 f.block("bad",[]);f.status(2);functions.push(f.d);
}
{
 const f=new Fn("decode_f32_bounded",["u64","mutbuf","usize"]);
 let [raw,out,p]=f.p();
 const abs=f.op("u64","bit.and",[raw,V(f,2147483647)]);
 const valid=band(f,le(f,raw,V(f,4294967295)),le(f,abs,V(f,1199570944)));
 f.branch(valid,"decode",[raw,out,p],"bad",[]);
 [raw,out,p]=f.block("decode",["u64","mutbuf","usize"]);
 const sign=f.op("u64","int.shr.checked",[raw,V(f,31)]);
 const e=f.op("u64","bit.and",[f.op("u64","int.shr.checked",[raw,V(f,23)]),V(f,255)]);
 const frac=f.op("u64","bit.and",[raw,V(f,8388607)]);
 const isSub=eq(f,e,V(f,0));
 const n=sel(f,isSub,frac,add64(f,frac,V(f,8388608)));
 const k=sel(f,isSub,V(f,149),sub64(f,V(f,150),e));
 f.ret(H(f,"normalise_dyadic",[out,p,sign,n,k]));
 f.block("bad",[]);f.status(2);functions.push(f.d);
}
{
 const f=new Fn("load_f32_word",["readbuf","usize","usize"],["u64"],["read","trap"]);
 const [input,base,j]=f.p();
 const pair=f.op("usize","int.shr.checked",[j,U(f,1)]);
 const a=f.op("usize","int.add.checked",[base,f.op("usize","int.mul.checked",[pair,U(f,8)])]);
 const half=f.op("usize","bit.and",[j,U(f,1)]);
 const shift=f.op("u64","int.cast",[f.op("usize","int.mul.checked",[half,U(f,32)])],{mode:"wrap"});
 f.ret(f.op("u64","bit.and",[f.op("u64","int.shr.checked",[ld(f,input,a),shift]),V(f,4294967295)]));
 functions.push(f.d);
}
// A bounded logical u512 left shift is repeated original mul_u64 by 2^step.
// step is 1..63; at most seven iterations for 0<=shift<=432; no new ISA operation.
{
 const f=new Fn("shl512_bounded",["mutbuf","usize","u64"]);
 let [out,base,shift]=f.p();
 f.branch(le(f,shift,V(f,432)),"loop",[out,base,shift],"bad",[]);
 [out,base,shift]=f.block("loop",["mutbuf","usize","u64"]);
 f.branch(eq(f,shift,V(f,0)),"done",[],"step",[out,base,shift]);
 [out,base,shift]=f.block("step",["mutbuf","usize","u64"]);
 const step=sel(f,le(f,shift,V(f,63)),shift,V(f,63));
 const factor=f.op("u64","int.shl.checked",[V(f,1),step]);
 const status=H(f,"mul_u64",[out,base,factor]);
 f.branch(good(f,status),"next",[out,base,shift,step],"overflow",[]);
 let used;[out,base,shift,used]=f.block("next",["mutbuf","usize","u64","u64"]);
 f.jump("loop",[out,base,sub64(f,shift,used)]);
 f.block("done",[]);f.status(0);f.block("bad",[]);f.status(2);
 f.block("overflow",[]);f.status(3);functions.push(f.d);
}

// Internal pair check compares canonical decoded values, treating +/-0 equally.
{
 const f=new Fn("centered_pair",["mutbuf","usize","usize"]);
 const [out,a,b]=f.p();
 const sameMagnitude=band(f,eq(f,record(f,out,a,1),record(f,out,b,1)),eq(f,record(f,out,a,2),record(f,out,b,2)));
 const signs=bor(f,eq(f,record(f,out,a,1),V(f,0)),f.op("bool","compare.ne",[record(f,out,a,0),record(f,out,b,0)]));
 f.ret(f.op("u32","select",[band(f,sameMagnitude,signs),C(f,"u32",0),C(f,"u32",2)]));
 functions.push(f.d);
}
// P,Q are registers 0,1. Temporary product is register4. Records are disjoint.
// Zero products contribute no grid requirement. Nonzero products require kh+kw<=432.
{
 const f=new Fn("accumulate_signed_product",["mutbuf","usize","usize","u64"]);
 let[out,a,b,extra]=f.p();
 const n1=record(f,out,a,1),n2=record(f,out,b,1);
 f.branch(bor(f,eq(f,n1,V(f,0)),eq(f,n2,V(f,0))),"zero",[],"grid",[out,a,b,extra]);
 [out,a,b,extra]=f.block("grid",["mutbuf","usize","usize","u64"]);
 const k=add64(f,record(f,out,a,2),record(f,out,b,2));
 f.branch(band(f,le(f,k,V(f,432)),le(f,extra,V(f,1))),"form",[out,a,b,extra,k],"bad",[]);
 let grid;[out,a,b,extra,grid]=f.block("form",["mutbuf","usize","usize","u64","u64"]);
 let status=set(f,out,4,record(f,out,a,1));
 status=combine(f,status,mul(f,out,4,record(f,out,b,1)));
 status=combine(f,status,H(f,"shl512_bounded",[out,U(f,reg(4)),sub64(f,V(f,432),grid)]));
 const productSign=xor01(f,xor01(f,record(f,out,a,0),record(f,out,b,0)),extra);
 f.branch(good(f,status),"sum",[out,productSign,grid],"overflow",[]);
 let sign;[out,sign,grid]=f.block("sum",["mutbuf","u64","u64"]);
 const destination=f.op("usize","select",[eq(f,sign,V(f,0)),U(f,reg(0)),U(f,reg(1))]);
 status=H(f,"add512",[out,destination,U(f,reg(4))]);
 const old=ld(f,out,40);st(f,out,40,sel(f,lt(f,old,grid),grid,old));
 f.ret(status);
 f.block("zero",[]);f.status(0);f.block("bad",[]);f.status(2);
 f.block("overflow",[]);f.status(3);functions.push(f.d);
}
{
 const f=new Fn("guard48_row_dyadic_u512_v1",["readbuf","mutbuf"]);
 let[input,out]=f.p();
 const shape=band(f,eq(f,f.op("usize","buffer.len",[input]),U(f,816)),
   eq(f,f.op("usize","buffer.len",[out]),U(f,1024)));
 f.branch(shape,"header",[input,out],"format",[]);
 [input,out]=f.block("header",["readbuf","mutbuf"]);
 let valid=eq(f,ld(f,input,0),V(f,0x31475250));
 for(const [offset,value] of [[8,1],[16,48],[24,0]])
   valid=band(f,valid,eq(f,ld(f,input,offset),V(f,value)));
 valid=band(f,valid,le(f,ld(f,input,808),V(f,1)));
 f.branch(valid,"initialize",[input,out],"format",[]);
 [input,out]=f.block("initialize",["readbuf","mutbuf"]);
 H(f,"zero_words",[out,U(f,0),U(f,128)]);
 st(f,out,0,V(f,0x31524750));st(f,out,8,V(f,1));st(f,out,16,V(f,0));st(f,out,48,V(f,432));
 let status=H(f,"decode_f64_bounded",[ld(f,input,800),out,U(f,904),V(f,1039),V(f,1)]);
 f.branch(good(f,status),"mu_grid",[input,out],"unsupported",[]);
 [input,out]=f.block("mu_grid",["readbuf","mutbuf"]);
 const muGrid=record(f,out,U(f,904),2);
 f.branch(le(f,muGrid,V(f,432)),"mu_scale",[input,out,muGrid],"unsupported",[]);
 let mk;[input,out,mk]=f.block("mu_scale",["readbuf","mutbuf","u64"]);
 status=set(f,out,3,record(f,out,U(f,904),1));
 status=combine(f,status,H(f,"shl512_bounded",[out,U(f,reg(3)),sub64(f,V(f,432),mk)]));
 st(f,out,40,mk);
 f.branch(good(f,status),"loop",[input,out,U(f,0)],"overflow",[]);
 let j;[input,out,j]=f.block("loop",["readbuf","mutbuf","usize"]);
 f.branch(lt(f,j,U(f,48)),"decode_column",[input,out,j],"finish",[out]);
 [input,out,j]=f.block("decode_column",["readbuf","mutbuf","usize"]);
 const rawh=ld(f,input,off(f,f.op("usize","int.mul.checked",[j,U(f,8)]),416));
 const hwExp=f.op("u64","bit.and",[f.op("u64","int.shr.checked",[rawh,V(f,52)]),V(f,2047)]);
 const hwFrac=f.op("u64","bit.and",[rawh,V(f,4503599627370495)]);
 // Original finite F64 range 1+2e-12 has fraction boundary9007 at exponent1023.
 const originalFeatureRange=bor(f,lt(f,hwExp,V(f,1023)),band(f,eq(f,hwExp,V(f,1023)),le(f,hwFrac,V(f,9007))));
 status=H(f,"decode_f64_bounded",[rawh,out,U(f,832),V(f,1024),V(f,0)]);
 const word0=f.call("u64","load_f32_word",[input,U(f,32),j]);
 const word1=f.call("u64","load_f32_word",[input,U(f,32),f.op("usize","int.add.checked",[j,U(f,48)])]);
 status=combine(f,status,H(f,"decode_f32_bounded",[word0,out,U(f,856)]));
 status=combine(f,status,H(f,"decode_f32_bounded",[word1,out,U(f,880)]));
 status=combine(f,status,H(f,"centered_pair",[out,U(f,856),U(f,880)]));
 const posteriorNonnegative=bor(f,lt(f,j,U(f,24)),eq(f,record(f,out,U(f,832),0),V(f,0)));
 f.branch(band(f,good(f,status),band(f,originalFeatureRange,posteriorNonnegative)),"accumulate",[input,out,j],"unsupported",[]);
 [input,out,j]=f.block("accumulate",["readbuf","mutbuf","usize"]);
 const rowSign=ld(f,input,808);
 status=H(f,"accumulate_signed_product",[out,U(f,832),U(f,856),xor01(f,rowSign,V(f,1))]);
 status=combine(f,status,H(f,"accumulate_signed_product",[out,U(f,832),U(f,880),rowSign]));
 f.branch(good(f,status),"next",[input,out,j],"product_error",[status]);
 [input,out,j]=f.block("next",["readbuf","mutbuf","usize"]);
 f.jump("loop",[input,out,f.op("usize","int.add.checked",[j,U(f,1)])]);
 let failure;[failure]=f.block("product_error",["u32"]);f.ret(failure);
 [out]=f.block("finish",["mutbuf"]);
 // V=P+Q before Q receives mu. Every following nonnegative intermediate <2^511.
 status=copy(f,out,2,0);status=combine(f,status,add(f,out,2,1));
 status=combine(f,status,add(f,out,1,3));
 status=combine(f,status,copy(f,out,5,0));status=combine(f,status,mul(f,out,5,V(f,9007199254740893)));
 status=combine(f,status,copy(f,out,6,1));status=combine(f,status,mul(f,out,6,V(f,9007199254740893)));
 status=combine(f,status,copy(f,out,4,2));status=combine(f,status,mul(f,out,4,V(f,99)));
 status=combine(f,status,add(f,out,6,4));status=combine(f,status,set(f,out,7,V(f,1)));
 status=combine(f,status,add(f,out,6,7));
 f.branch(good(f,status),"complete",[out],"overflow",[]);
 [out]=f.block("complete",["mutbuf"]);
 st(f,out,24,V(f,1));st(f,out,32,sel(f,f.op("bool","compare.ne",[cmp(f,out,5,6),C(f,"u32",1)]),V(f,1),V(f,0)));
 f.status(0);
 f.block("format",[]);f.status(1);f.block("unsupported",[]);f.status(2);
 f.block("overflow",[]);f.status(3);functions.push(f.d);
}

// One centered column contributes 2*r*|w1-p1| to the original budget.
// Registers4,5 are temporary magnitudes; register0 is the cumulative cost;
// register8 is the permanently zero comparison register.
{
 const f=new Fn("accumulate_parent_cost",["mutbuf","usize","usize","usize"]);
 let[out,a,b,r]=f.p();
 const ka=record(f,out,a,2),kb=record(f,out,b,2);
 const kd0=sel(f,lt(f,ka,kb),kb,ka);
 let status=set(f,out,4,record(f,out,a,1));
 status=combine(f,status,H(f,"shl512_bounded",[out,U(f,reg(4)),sub64(f,kd0,ka)]));
 status=combine(f,status,set(f,out,5,record(f,out,b,1)));
 status=combine(f,status,H(f,"shl512_bounded",[out,U(f,reg(5)),sub64(f,kd0,kb)]));
 f.branch(good(f,status),"signs",[out,a,b,r,kd0],"overflow",[]);
 let kd;[out,a,b,r,kd]=f.block("signs",["mutbuf","usize","usize","usize","u64"]);
 f.branch(eq(f,record(f,out,a,0),record(f,out,b,0)),"same",[out,r,kd],"opposite",[out,r,kd]);
 [out,r,kd]=f.block("same",["mutbuf","usize","u64"]);
 f.branch(eq(f,cmp(f,out,4,5),C(f,"u32",1)),"b_larger",[out,r,kd],"a_larger",[out,r,kd]);
 [out,r,kd]=f.block("a_larger",["mutbuf","usize","u64"]);
 status=sub(f,out,4,5);
 f.branch(good(f,status),"absolute",[out,r,kd],"overflow",[]);
 [out,r,kd]=f.block("b_larger",["mutbuf","usize","u64"]);
 status=sub(f,out,5,4);status=combine(f,status,copy(f,out,4,5));
 f.branch(good(f,status),"absolute",[out,r,kd],"overflow",[]);
 [out,r,kd]=f.block("opposite",["mutbuf","usize","u64"]);
 status=add(f,out,4,5);
 f.branch(good(f,status),"absolute",[out,r,kd],"overflow",[]);
 [out,r,kd]=f.block("absolute",["mutbuf","usize","u64"]);
 f.branch(eq(f,cmp(f,out,4,8),C(f,"u32",0)),"zero",[],"grid",[out,r,kd]);
 [out,r,kd]=f.block("grid",["mutbuf","usize","u64"]);
 const grid=add64(f,kd,record(f,out,r,2));
 f.branch(le(f,grid,V(f,432)),"scale",[out,r,grid],"unsupported",[]);
 let k;[out,r,k]=f.block("scale",["mutbuf","usize","u64"]);
 status=mul(f,out,4,record(f,out,r,1));status=combine(f,status,mul(f,out,4,V(f,2)));
 status=combine(f,status,H(f,"shl512_bounded",[out,U(f,reg(4)),sub64(f,V(f,432),k)]));
 status=combine(f,status,add(f,out,0,4));
 const old=ld(f,out,40);st(f,out,40,sel(f,lt(f,old,k),k,old));
 f.ret(status);
 f.block("zero",[]);f.status(0);f.block("unsupported",[]);f.status(2);
 f.block("overflow",[]);f.status(3);functions.push(f.d);
}
{
 const f=new Fn("guard48_parent_budget_u512_v1",["readbuf","mutbuf"]);
 let[input,out]=f.p();
 const shape=band(f,eq(f,f.op("usize","buffer.len",[input]),U(f,1184)),
   eq(f,f.op("usize","buffer.len",[out]),U(f,1024)));
 f.branch(shape,"header",[input,out],"format",[]);
 [input,out]=f.block("header",["readbuf","mutbuf"]);
 let valid=eq(f,ld(f,input,0),V(f,0x31474250));
 for(const [offset,value] of [[8,1],[16,48],[24,0]])
   valid=band(f,valid,eq(f,ld(f,input,offset),V(f,value)));
 f.branch(valid,"initialize",[input,out],"format",[]);
 [input,out]=f.block("initialize",["readbuf","mutbuf"]);
 H(f,"zero_words",[out,U(f,0),U(f,128)]);
 st(f,out,0,V(f,0x31524750));st(f,out,8,V(f,1));st(f,out,16,V(f,1));st(f,out,48,V(f,432));
 f.jump("loop",[input,out,U(f,0)]);
 let j;[input,out,j]=f.block("loop",["readbuf","mutbuf","usize"]);
 f.branch(lt(f,j,U(f,48)),"decode_column",[input,out,j],"finish",[out]);
 [input,out,j]=f.block("decode_column",["readbuf","mutbuf","usize"]);
 const j1=f.op("usize","int.add.checked",[j,U(f,48)]);
 const w0=f.call("u64","load_f32_word",[input,U(f,32),j]);
 const w1=f.call("u64","load_f32_word",[input,U(f,32),j1]);
 const p0=f.call("u64","load_f32_word",[input,U(f,416),j]);
 const p1=f.call("u64","load_f32_word",[input,U(f,416),j1]);
 let status=H(f,"decode_f32_bounded",[w0,out,U(f,832)]);
 status=combine(f,status,H(f,"decode_f32_bounded",[w1,out,U(f,856)]));
 status=combine(f,status,H(f,"decode_f32_bounded",[p0,out,U(f,880)]));
 status=combine(f,status,H(f,"decode_f32_bounded",[p1,out,U(f,904)]));
 const rms=ld(f,input,off(f,f.op("usize","int.mul.checked",[j,U(f,8)]),800));
 status=combine(f,status,H(f,"decode_f64_bounded",[rms,out,U(f,928),V(f,1039),V(f,2)]));
 status=combine(f,status,H(f,"centered_pair",[out,U(f,832),U(f,856)]));
 status=combine(f,status,H(f,"centered_pair",[out,U(f,880),U(f,904)]));
 f.branch(good(f,status),"accumulate",[input,out,j],"unsupported",[]);
 [input,out,j]=f.block("accumulate",["readbuf","mutbuf","usize"]);
 status=H(f,"accumulate_parent_cost",[out,U(f,856),U(f,904),U(f,928)]);
 f.branch(good(f,status),"next",[input,out,j],"cost_error",[status]);
 [input,out,j]=f.block("next",["readbuf","mutbuf","usize"]);
 f.jump("loop",[input,out,f.op("usize","int.add.checked",[j,U(f,1)])]);
 let fail;[fail]=f.block("cost_error",["u32"]);f.ret(fail);
 [out]=f.block("finish",["mutbuf"]);
 status=set(f,out,6,V(f,4));
 status=combine(f,status,H(f,"shl512_bounded",[out,U(f,reg(6)),V(f,432)]));
 f.branch(good(f,status),"complete",[out],"overflow",[]);
 [out]=f.block("complete",["mutbuf"]);
 st(f,out,24,V(f,1));st(f,out,32,sel(f,f.op("bool","compare.ne",[cmp(f,out,0,6),C(f,"u32",2)]),V(f,1),V(f,0)));
 f.status(0);
 f.block("format",[]);f.status(1);f.block("unsupported",[]);f.status(2);
 f.block("overflow",[]);f.status(3);functions.push(f.d);
}
return {schema:"hepta.hia.program.v9",module:"protected_guard48_dyadic_u512_v1",functions};
}
