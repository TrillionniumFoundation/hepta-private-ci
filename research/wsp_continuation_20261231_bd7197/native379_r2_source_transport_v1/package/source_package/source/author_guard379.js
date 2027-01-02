// SOURCE ONLY. No author/SDK/VM/native execution is authorized by this file.
// Upstream raw Core pin: 84a2081b01a2148afb46fb0fbed3aa7e59961653.
// Checks one field against 354 protections + 12 nonnegative + 12 finite bounds + parent budget.
// Does not create fields, search, score, adopt, or write stable checkpoints.
function makeGuard379Program(originalCore) {
"use strict";
const oldNames=["zero_words","set_u64","copy512","get32","put32","add512","sub512","cmp512","mul_u64"];
if(!originalCore || originalCore.schema!=="hepta.hia.program.v9" ||
 originalCore.module!=="ndu_conditional_bound_u512_v1" ||
 !Array.isArray(originalCore.functions) || originalCore.functions.length!==10 ||
 originalCore.functions.some((f,i)=>f.name!==(oldNames[i]||"ndu_conditional_bound_v1")))
 throw Error("EXACT_PINNED_ORIGINAL_CORE_REQUIRED");
const renamed={set_u64:"set2432",copy512:"copy2432",add512:"add2432",
 sub512:"sub2432",cmp512:"cmp2432",mul_u64:"mul2432_u64"};
const patches={
 set_u64:[["entry","v4",8,38]],copy512:[["loop","v9",8,38]],
 add512:[["loop","v11",8,38]],sub512:[["loop","v11",8,38]],
 cmp512:[["entry","v4",8,38]],mul_u64:[["loop","v16",16,76]]
};
const functions=originalCore.functions.slice(0,9).map(original=>{
 const f=JSON.parse(JSON.stringify(original));
 for(const [block,output,oldValue,newValue] of patches[f.name]||[]){
  const b=f.blocks.find(x=>x.id===block),op=b&&b.ops.find(x=>x.out.length===1&&x.out[0].name===output);
  if(!op || op.op!=="const" || op.out[0].type!=="usize" ||
   Object.keys(op.attrs).join(",")!=="value" || op.attrs.value!==oldValue)
   throw Error("ORIGINAL_HELPER_SHAPE_CHANGED");
  op.attrs.value=newValue;
 }
 f.name=renamed[f.name]||f.name;
 for(const b of f.blocks)for(const op of b.ops)
  if(op.op==="call"&&renamed[op.attrs.function])op.attrs.function=renamed[op.attrs.function];
 return f;
});
class Fn{
 constructor(name,types,returns=["u32"],effects=["read","write","trap"]){
  this.n=1;this.d={name,params:types.map(t=>this.v(t)),returns,effects,entry:"entry",blocks:[]};
  this.b={id:"entry",params:this.d.params,ops:[],term:null};this.d.blocks.push(this.b);
 }
 v(type){return{name:"v"+this.n++,type};}
 p(){return this.b.params.map(x=>x.name);}
 block(id,types){this.b={id,params:types.map(t=>this.v(t)),ops:[],term:null};this.d.blocks.push(this.b);return this.p();}
 op(type,op,args=[],attrs={}){const out=type?[this.v(type)]:[];this.b.ops.push({op,args,out,attrs});return out.length?out[0].name:null;}
 c(type,value){return this.op(type,"const",[],{value});}
 call(type,name,args){return this.op(type,"call",args,{function:name});}
 ret(...values){this.b.term={op:"ret",values};}
 jump(target,args=[]){this.b.term={op:"jump",target,args};}
 branch(cond,t,ta,e,ea){this.b.term={op:"branch",cond,then:{target:t,args:ta},else:{target:e,args:ea}};}
 status(code){this.ret(this.c("u32",code));}
}
const U=(f,n)=>f.c("usize",n),V=(f,n)=>f.c("u64",n),C=(f,n)=>f.c("u32",n);
const eq=(f,a,b)=>f.op("bool","compare.eq",[a,b]),lt=(f,a,b)=>f.op("bool","compare.lt",[a,b]);
const le=(f,a,b)=>f.op("bool","compare.le",[a,b]),ne=(f,a,b)=>f.op("bool","compare.ne",[a,b]);
const and=(f,a,b)=>f.op("bool","bool.and",[a,b]),or=(f,a,b)=>f.op("bool","bool.or",[a,b]);
const select=(f,t,c,a,b)=>f.op(t,"select",[c,a,b]);
const a64=(f,a,b)=>f.op("u64","int.add.checked",[a,b]),s64=(f,a,b)=>f.op("u64","int.sub.checked",[a,b]);
const au=(f,a,b)=>f.op("usize","int.add.checked",[a,b]),su=(f,a,b)=>f.op("usize","int.sub.checked",[a,b]);
const off=(f,p,n)=>au(f,p,U(f,n));
const ld=(f,b,o)=>f.op("u64","buffer.load.u64.le",[b,typeof o==="number"?U(f,o):o]);
const st=(f,b,o,x)=>f.op(null,"buffer.store.u64.le",[b,typeof o==="number"?U(f,o):o,x]);
const H=(f,name,args)=>f.call("u32",name,args),good=(f,s)=>eq(f,s,C(f,0));
const combine=(f,a,b)=>f.op("u32","bit.or",[a,b]);
const xor01=(f,a,b)=>select(f,"u64",eq(f,a,b),V(f,0),V(f,1));
const reg=n=>128+304*n;
const copy=(f,b,d,s)=>H(f,"copy2432",[b,U(f,reg(d)),U(f,reg(s))]);
const add=(f,b,d,s)=>H(f,"add2432",[b,U(f,reg(d)),U(f,reg(s))]);
const sub=(f,b,d,s)=>H(f,"sub2432",[b,U(f,reg(d)),U(f,reg(s))]);
const set=(f,b,d,x)=>H(f,"set2432",[b,U(f,reg(d)),x]);
const mul=(f,b,d,x)=>H(f,"mul2432_u64",[b,U(f,reg(d)),x]);
const cmp=(f,b,d,s)=>H(f,"cmp2432",[b,U(f,reg(d)),U(f,reg(s))]);
const rec=(f,b,p,j)=>ld(f,b,off(f,p,8*j));
const shl=(f,b,d,k)=>H(f,"shl2432",[b,U(f,reg(d)),k]);
const zeroRegs=(f,b)=>H(f,"zero_words",[b,U(f,128),U(f,456)]);
const abs32=(f,a)=>f.op("u64","bit.and",[a,V(f,2147483647)]);
const numericEqual32=(f,a,b)=>or(f,eq(f,a,b),and(f,eq(f,abs32(f,a),V(f,0)),eq(f,abs32(f,b),V(f,0))));
const negate32=(f,a)=>select(f,"u64",lt(f,a,V(f,2147483648)),a64(f,abs32(f,a),V(f,2147483648)),abs32(f,a));
const finite32=(f,a)=>lt(f,f.op("u64","bit.and",[f.op("u64","int.shr.checked",[a,V(f,23)]),V(f,255)]),V(f,255));
{
 const f=new Fn("load_word32",["readbuf","usize","usize"],["u64"],["read","trap"]);
 const [input,base,j]=f.p();
 const pair=f.op("usize","int.shr.checked",[j,U(f,1)]);
 const offset=au(f,base,f.op("usize","int.mul.checked",[pair,U(f,8)]));
 const half=f.op("usize","bit.and",[j,U(f,1)]);
 const shift=f.op("u64","int.cast",[f.op("usize","int.mul.checked",[half,U(f,32)])],{mode:"wrap"});
 f.ret(f.op("u64","bit.and",[f.op("u64","int.shr.checked",[ld(f,input,offset),shift]),V(f,4294967295)]));
 functions.push(f.d);
}
const word=(f,input,base,j)=>f.call("u64","load_word32",[input,typeof base==="number"?U(f,base):base,typeof j==="number"?U(f,j):j]);
// Finite IEEE values: F32=(-1)^s*n*2^(q-149), F64=(-1)^s*n*2^(q-1074).
// q>=0. Internal zero is canonical; all raw input words remain unchanged.
{
 const f=new Fn("decode32",["u64","mutbuf","usize"]);let[raw,out,p]=f.p();
 f.branch(and(f,le(f,raw,V(f,4294967295)),finite32(f,raw)),"decode",[raw,out,p],"bad",[]);
 [raw,out,p]=f.block("decode",["u64","mutbuf","usize"]);
 const e=f.op("u64","bit.and",[f.op("u64","int.shr.checked",[raw,V(f,23)]),V(f,255)]);
 const frac=f.op("u64","bit.and",[raw,V(f,8388607)]),isSub=eq(f,e,V(f,0));
 const n=select(f,"u64",isSub,frac,a64(f,frac,V(f,8388608)));
 const q=s64(f,select(f,"u64",isSub,V(f,1),e),V(f,1));
 const sign=select(f,"u64",eq(f,n,V(f,0)),V(f,0),f.op("u64","int.shr.checked",[raw,V(f,31)]));
 st(f,out,p,sign);st(f,out,off(f,p,8),n);st(f,out,off(f,p,16),q);f.status(0);
 f.block("bad",[]);f.status(2);functions.push(f.d);
}
{
 const f=new Fn("decode64",["u64","mutbuf","usize","u64"]);let[raw,out,p,policy]=f.p();
 const e=f.op("u64","bit.and",[f.op("u64","int.shr.checked",[raw,V(f,52)]),V(f,2047)]);
 const frac=f.op("u64","bit.and",[raw,V(f,4503599627370495)]);
 const sign=f.op("u64","int.shr.checked",[raw,V(f,63)]);
 const isZero=and(f,eq(f,e,V(f,0)),eq(f,frac,V(f,0)));
 const nonneg=or(f,eq(f,sign,V(f,0)),isZero);
 const positive=and(f,eq(f,sign,V(f,0)),ne(f,f.op("u64","bit.or",[e,frac]),V(f,0)));
 const validSign=or(f,eq(f,policy,V(f,0)),or(f,and(f,eq(f,policy,V(f,1)),nonneg),and(f,eq(f,policy,V(f,2)),positive)));
 f.branch(and(f,lt(f,e,V(f,2047)),and(f,le(f,policy,V(f,2)),validSign)),"decode",[out,p,sign,e,frac],"bad",[]);
 let s,ee,ff;[out,p,s,ee,ff]=f.block("decode",["mutbuf","usize","u64","u64","u64"]);
 const isSub=eq(f,ee,V(f,0));
 const n=select(f,"u64",isSub,ff,a64(f,ff,V(f,4503599627370496)));
 const q=s64(f,select(f,"u64",isSub,V(f,1),ee),V(f,1));
 st(f,out,p,select(f,"u64",eq(f,n,V(f,0)),V(f,0),s));st(f,out,off(f,p,8),n);st(f,out,off(f,p,16),q);f.status(0);
 f.block("bad",[]);f.status(2);functions.push(f.d);
}
// Left shift via 76 base-2^32 digits into disjoint register10, then exact copy.
// Every actual shift is 0..31 or 1..32. No whole-word overflow is silently dropped.
// Call sites use registers3..7; register10 is reserved scratch and never a source.
{
 const f=new Fn("shl2432",["mutbuf","usize","u64"]);let[out,base,k]=f.p();
 const valid=and(f,le(f,k,V(f,2298)),ne(f,base,U(f,reg(10))));
 f.branch(valid,"init",[out,base,k],"bad",[]);
 [out,base,k]=f.block("init",["mutbuf","usize","u64"]);
 H(f,"zero_words",[out,U(f,reg(10)),U(f,38)]);
 const whole=f.op("usize","int.cast",[f.op("u64","int.shr.checked",[k,V(f,5)])],{mode:"wrap"});
 const bits=f.op("u64","bit.and",[k,V(f,31)]);
 f.jump("loop",[out,base,whole,bits,U(f,0)]);
 let w,r,j;[out,base,w,r,j]=f.block("loop",["mutbuf","usize","usize","u64","usize"]);
 f.branch(lt(f,j,U(f,76)),"digit",[out,base,w,r,j],"finish",[out,base]);
 [out,base,w,r,j]=f.block("digit",["mutbuf","usize","usize","u64","usize"]);
 const x=f.call("u64","get32",[out,base,j]);
 const lo=f.op("u64","bit.and",[f.op("u64","int.shl.checked",[x,r]),V(f,4294967295)]);
 const hi=f.op("u64","int.shr.checked",[x,s64(f,V(f,32),r)]);
 const dest=au(f,j,w);
 f.branch(eq(f,lo,V(f,0)),"hi_check",[out,base,w,r,j,dest,hi],"lo_bound",[out,base,w,r,j,dest,lo,hi]);
 let d,l,h;[out,base,w,r,j,d,l,h]=f.block("lo_bound",["mutbuf","usize","usize","u64","usize","usize","u64","u64"]);
 f.branch(lt(f,d,U(f,76)),"lo_write",[out,base,w,r,j,d,l,h],"overflow",[]);
 [out,base,w,r,j,d,l,h]=f.block("lo_write",["mutbuf","usize","usize","u64","usize","usize","u64","u64"]);
 const old=f.call("u64","get32",[out,U(f,reg(10)),d]);
 H(f,"put32",[out,U(f,reg(10)),d,f.op("u64","bit.or",[old,l])]);
 f.jump("hi_check",[out,base,w,r,j,d,h]);
 [out,base,w,r,j,d,h]=f.block("hi_check",["mutbuf","usize","usize","u64","usize","usize","u64"]);
 f.branch(eq(f,h,V(f,0)),"next",[out,base,w,r,j],"hi_bound",[out,base,w,r,j,d,h]);
 [out,base,w,r,j,d,h]=f.block("hi_bound",["mutbuf","usize","usize","u64","usize","usize","u64"]);
 const nextdest=off(f,d,1);
 f.branch(lt(f,nextdest,U(f,76)),"hi_write",[out,base,w,r,j,nextdest,h],"overflow",[]);
 [out,base,w,r,j,d,h]=f.block("hi_write",["mutbuf","usize","usize","u64","usize","usize","u64"]);
 const prev=f.call("u64","get32",[out,U(f,reg(10)),d]);
 H(f,"put32",[out,U(f,reg(10)),d,f.op("u64","bit.or",[prev,h])]);
 f.jump("next",[out,base,w,r,j]);
 [out,base,w,r,j]=f.block("next",["mutbuf","usize","usize","u64","usize"]);
 f.jump("loop",[out,base,w,r,off(f,j,1)]);
 [out,base]=f.block("finish",["mutbuf","usize"]);
 f.ret(H(f,"copy2432",[out,base,U(f,reg(10))]));
 f.block("bad",[]);f.status(2);f.block("overflow",[]);f.status(3);functions.push(f.d);
}
// Same numeric field-shape domain as original field_shape; raw old48 identity is stronger.
// Candidate/current/parent are byte offsets64/448/832. Parent posterior values must be zero.
{
 const f=new Fn("field_structure379",["readbuf"],["u32"],["read","trap"]);let[input]=f.p();
 f.jump("columns",[input,U(f,0)]);
 let j;[input,j]=f.block("columns",["readbuf","usize"]);
 f.branch(lt(f,j,U(f,48)),"column",[input,j],"coordinates",[input,U(f,0)]);
 [input,j]=f.block("column",["readbuf","usize"]);
 const j1=off(f,j,48);
 let valid=null;
 for(const base of [64,448,832]){
  const x=word(f,input,base,j),y=word(f,input,base,j1);
  const c=and(f,and(f,finite32(f,x),finite32(f,y)),numericEqual32(f,x,negate32(f,y)));
  valid=valid===null?c:and(f,valid,c);
 }
 f.branch(valid,"old_or_posterior",[input,j],"bad",[]);
 [input,j]=f.block("old_or_posterior",["readbuf","usize"]);
 f.branch(lt(f,j,U(f,24)),"old",[input,j],"parent_zero",[input,j]);
 [input,j]=f.block("old",["readbuf","usize"]);
 const a0=word(f,input,64,j),a1=word(f,input,64,off(f,j,48));
 const c0=word(f,input,448,j),c1=word(f,input,448,off(f,j,48));
 f.branch(and(f,eq(f,a0,c0),eq(f,a1,c1)),"column_next",[input,j],"bad",[]);
 [input,j]=f.block("parent_zero",["readbuf","usize"]);
 const z0=word(f,input,832,j),z1=word(f,input,832,off(f,j,48));
 f.branch(and(f,eq(f,abs32(f,z0),V(f,0)),eq(f,abs32(f,z1),V(f,0))),"column_next",[input,j],"bad",[]);
 [input,j]=f.block("column_next",["readbuf","usize"]);f.jump("columns",[input,off(f,j,1)]);
 [input,j]=f.block("coordinates",["readbuf","usize"]);
 f.branch(lt(f,j,U(f,12)),"coordinate",[input,j],"done",[]);
 [input,j]=f.block("coordinate",["readbuf","usize"]);
 const even=off(f,f.op("usize","int.mul.checked",[j,U(f,2)]),24);
 valid=null;
 for(const base of [64,448]){
  const a=word(f,input,base,even),b=word(f,input,base,off(f,even,1));
  const x=word(f,input,base,off(f,even,48)),d=word(f,input,base,off(f,even,49));
  const positive=or(f,lt(f,x,V(f,2147483648)),eq(f,abs32(f,x),V(f,0)));
  const c=and(f,positive,and(f,numericEqual32(f,a,negate32(f,x)),and(f,numericEqual32(f,b,x),numericEqual32(f,d,negate32(f,x)))));
  valid=valid===null?c:and(f,valid,c);
 }
 f.branch(valid,"coordinate_next",[input,j],"bad",[]);
 [input,j]=f.block("coordinate_next",["readbuf","usize"]);f.jump("coordinates",[input,off(f,j,1)]);
 f.block("done",[]);f.status(0);f.block("bad",[]);f.status(2);functions.push(f.d);
}
// Signed terms split into P(reg0), Q(reg1). This is an exact signed accumulator.
// Both operands are decoded records: one F64, one F32. Scaling is exactly2^1223.
{
 const f=new Fn("accumulate_product2432",["mutbuf","usize","usize","u64"]);
 let[out,a,b,extra]=f.p();
 f.branch(or(f,eq(f,rec(f,out,a,1),V(f,0)),eq(f,rec(f,out,b,1),V(f,0))),"zero",[],"product",[out,a,b,extra]);
 [out,a,b,extra]=f.block("product",["mutbuf","usize","usize","u64"]);
 let status=set(f,out,4,rec(f,out,a,1));
 status=combine(f,status,mul(f,out,4,rec(f,out,b,1)));
 status=combine(f,status,shl(f,out,4,a64(f,rec(f,out,a,2),rec(f,out,b,2))));
 const sign=xor01(f,xor01(f,rec(f,out,a,0),rec(f,out,b,0)),extra);
 f.branch(good(f,status),"sum",[out,sign],"failure",[status]);
 let s;[out,s]=f.block("sum",["mutbuf","u64"]);
 const dest=select(f,"usize",eq(f,s,V(f,0)),U(f,reg(0)),U(f,reg(1)));
 f.ret(H(f,"add2432",[out,dest,U(f,reg(4))]));
 let fail;[fail]=f.block("failure",["u32"]);f.ret(fail);
 f.block("zero",[]);f.status(0);functions.push(f.d);
}
// Record base:48 original F64 h words, F64 mu, sign0/1, ordinal, reserved0.
{
 const f=new Fn("protected_row2432",["readbuf","mutbuf","usize"]);
 let[input,out,row]=f.p();
 zeroRegs(f,out);
 let status=H(f,"decode64",[ld(f,input,off(f,row,384)),out,U(f,3848),V(f,1)]);
 f.branch(and(f,good(f,status),le(f,ld(f,input,off(f,row,392)),V(f,1))),"margin",[input,out,row],"unsupported",[]);
 [input,out,row]=f.block("margin",["readbuf","mutbuf","usize"]);
 status=set(f,out,3,rec(f,out,U(f,3848),1));
 status=combine(f,status,shl(f,out,3,a64(f,rec(f,out,U(f,3848),2),V(f,149))));
 f.branch(good(f,status),"columns",[input,out,row,U(f,0)],"failure",[status]);
 let j;[input,out,row,j]=f.block("columns",["readbuf","mutbuf","usize","usize"]);
 f.branch(lt(f,j,U(f,48)),"column",[input,out,row,j],"finish",[out]);
 [input,out,row,j]=f.block("column",["readbuf","mutbuf","usize","usize"]);
 const hraw=ld(f,input,au(f,row,f.op("usize","int.mul.checked",[j,U(f,8)])));
 const he=f.op("u64","bit.and",[f.op("u64","int.shr.checked",[hraw,V(f,52)]),V(f,2047)]);
 const hf=f.op("u64","bit.and",[hraw,V(f,4503599627370495)]);
 const range=or(f,lt(f,he,V(f,1023)),and(f,eq(f,he,V(f,1023)),le(f,hf,V(f,9007))));
 status=H(f,"decode64",[hraw,out,U(f,3776),V(f,0)]);
 status=combine(f,status,H(f,"decode32",[word(f,input,64,j),out,U(f,3800)]));
 status=combine(f,status,H(f,"decode32",[word(f,input,64,off(f,j,48)),out,U(f,3824)]));
 const nonnegative=or(f,lt(f,j,U(f,24)),eq(f,rec(f,out,U(f,3776),0),V(f,0)));
 f.branch(and(f,range,and(f,good(f,status),nonnegative)),"accumulate",[input,out,row,j],"unsupported",[]);
 [input,out,row,j]=f.block("accumulate",["readbuf","mutbuf","usize","usize"]);
 const rowsign=ld(f,input,off(f,row,392));
 status=H(f,"accumulate_product2432",[out,U(f,3776),U(f,3800),xor01(f,rowsign,V(f,1))]);
 status=combine(f,status,H(f,"accumulate_product2432",[out,U(f,3776),U(f,3824),rowsign]));
 f.branch(good(f,status),"next",[input,out,row,j],"failure",[status]);
 [input,out,row,j]=f.block("next",["readbuf","mutbuf","usize","usize"]);
 f.jump("columns",[input,out,row,off(f,j,1)]);
 [out]=f.block("finish",["mutbuf"]);
 status=copy(f,out,2,0);status=combine(f,status,add(f,out,2,1));
 status=combine(f,status,add(f,out,1,3));
 status=combine(f,status,copy(f,out,5,0));status=combine(f,status,mul(f,out,5,V(f,9007199254740893)));
 status=combine(f,status,copy(f,out,6,1));status=combine(f,status,mul(f,out,6,V(f,9007199254740893)));
 status=combine(f,status,copy(f,out,4,2));status=combine(f,status,mul(f,out,4,V(f,99)));
 status=combine(f,status,add(f,out,6,4));
 // TINY is exact here:196*D*2^149, never replaced by zero or by the old u512 threshold1.
 status=combine(f,status,set(f,out,7,V(f,9007199254740893)));
 status=combine(f,status,mul(f,out,7,V(f,196)));status=combine(f,status,shl(f,out,7,V(f,149)));
 status=combine(f,status,add(f,out,6,7));
 f.branch(good(f,status),"complete",[out],"failure",[status]);
 [out]=f.block("complete",["mutbuf"]);
 st(f,out,104,select(f,"u64",ne(f,cmp(f,out,5,6),C(f,1)),V(f,1),V(f,0)));f.status(0);
 f.block("unsupported",[]);f.status(2);let failure;[failure]=f.block("failure",["u32"]);f.ret(failure);
 functions.push(f.d);
}
// One centered column's original effective-weight budget is 2*r*|w1-parent1|.
// F32 magnitudes are lifted to2^-149 before the subtraction; no rounded subtraction occurs.
{
 const f=new Fn("accumulate_cost2432",["mutbuf","usize","usize","usize"]);
 let[out,a,b,r]=f.p();
 let status=set(f,out,4,rec(f,out,a,1));status=combine(f,status,shl(f,out,4,rec(f,out,a,2)));
 status=combine(f,status,set(f,out,5,rec(f,out,b,1)));status=combine(f,status,shl(f,out,5,rec(f,out,b,2)));
 f.branch(good(f,status),"signs",[out,a,b,r],"failure",[status]);
 [out,a,b,r]=f.block("signs",["mutbuf","usize","usize","usize"]);
 f.branch(eq(f,rec(f,out,a,0),rec(f,out,b,0)),"same",[out,r],"opposite",[out,r]);
 [out,r]=f.block("same",["mutbuf","usize"]);
 f.branch(eq(f,cmp(f,out,4,5),C(f,1)),"parent_larger",[out,r],"candidate_larger",[out,r]);
 [out,r]=f.block("parent_larger",["mutbuf","usize"]);
 status=sub(f,out,5,4);status=combine(f,status,copy(f,out,4,5));
 f.branch(good(f,status),"scale",[out,r],"failure",[status]);
 [out,r]=f.block("candidate_larger",["mutbuf","usize"]);status=sub(f,out,4,5);
 f.branch(good(f,status),"scale",[out,r],"failure",[status]);
 [out,r]=f.block("opposite",["mutbuf","usize"]);status=add(f,out,4,5);
 f.branch(good(f,status),"scale",[out,r],"failure",[status]);
 [out,r]=f.block("scale",["mutbuf","usize"]);
 status=mul(f,out,4,rec(f,out,r,1));status=combine(f,status,mul(f,out,4,V(f,2)));
 status=combine(f,status,shl(f,out,4,rec(f,out,r,2)));
 status=combine(f,status,add(f,out,0,4));f.ret(status);
 let failure;[failure]=f.block("failure",["u32"]);f.ret(failure);functions.push(f.d);
}
{
 const f=new Fn("parent_budget2432",["readbuf","mutbuf"]);let[input,out]=f.p();
 zeroRegs(f,out);f.jump("columns",[input,out,U(f,0)]);
 let j;[input,out,j]=f.block("columns",["readbuf","mutbuf","usize"]);
 f.branch(lt(f,j,U(f,48)),"column",[input,out,j],"finish",[out]);
 [input,out,j]=f.block("column",["readbuf","mutbuf","usize"]);
 const j1=off(f,j,48);
 let status=H(f,"decode32",[word(f,input,64,j1),out,U(f,3776)]);
 status=combine(f,status,H(f,"decode32",[word(f,input,832,j1),out,U(f,3800)]));
 const rr=ld(f,input,off(f,f.op("usize","int.mul.checked",[j,U(f,8)]),1216));
 status=combine(f,status,H(f,"decode64",[rr,out,U(f,3824),V(f,2)]));
 f.branch(good(f,status),"accumulate",[input,out,j],"unsupported",[]);
 [input,out,j]=f.block("accumulate",["readbuf","mutbuf","usize"]);
 status=H(f,"accumulate_cost2432",[out,U(f,3776),U(f,3800),U(f,3824)]);
 f.branch(good(f,status),"next",[input,out,j],"failure",[status]);
 [input,out,j]=f.block("next",["readbuf","mutbuf","usize"]);f.jump("columns",[input,out,off(f,j,1)]);
 [out]=f.block("finish",["mutbuf"]);
 status=set(f,out,6,V(f,4));status=combine(f,status,shl(f,out,6,V(f,1223)));status=combine(f,status,copy(f,out,5,0));
 f.branch(good(f,status),"complete",[out],"failure",[status]);
 [out]=f.block("complete",["mutbuf"]);
 st(f,out,104,select(f,"u64",ne(f,cmp(f,out,5,6),C(f,2)),V(f,1),V(f,0)));f.status(0);
 f.block("unsupported",[]);f.status(2);let failure;[failure]=f.block("failure",["u32"]);f.ret(failure);functions.push(f.d);
}
{
 const f=new Fn("save_comparison2432",["mutbuf","usize","u64","u64"]);const[out,p,index,kind]=f.p();
 st(f,out,p,index);st(f,out,off(f,p,8),V(f,0));st(f,out,off(f,p,16),ld(f,out,104));st(f,out,off(f,p,24),kind);
 let status=H(f,"copy2432",[out,off(f,p,32),U(f,reg(5))]);
 status=combine(f,status,H(f,"copy2432",[out,off(f,p,336),U(f,reg(6))]));f.ret(status);functions.push(f.d);
}
{
 const f=new Fn("guard379_field_u2432_v1",["readbuf","mutbuf"]);let[input,out]=f.p();
 const shape=and(f,eq(f,f.op("usize","buffer.len",[input]),U(f,148864)),eq(f,f.op("usize","buffer.len",[out]),U(f,231296)));
 f.branch(shape,"header",[input,out],"format",[]);
 [input,out]=f.block("header",["readbuf","mutbuf"]);
 let valid=eq(f,ld(f,input,0),V(f,0x31573347));
 for(const [offset,value] of [[8,1],[16,48],[24,354],[32,379],[40,1223],[48,148864],[56,0]])
  valid=and(f,valid,eq(f,ld(f,input,offset),V(f,value)));
 f.branch(valid,"initialize",[input,out],"format",[]);
 [input,out]=f.block("initialize",["readbuf","mutbuf"]);
 H(f,"zero_words",[out,U(f,0),U(f,28912)]);
 st(f,out,0,V(f,0x314F3347));st(f,out,8,V(f,1));st(f,out,16,V(f,379));
 st(f,out,32,V(f,1));st(f,out,72,V(f,1223));st(f,out,88,V(f,354));
 let status=H(f,"field_structure379",[input]);
 f.branch(good(f,status),"structured",[input,out],"failure",[status]);
 [input,out]=f.block("structured",["readbuf","mutbuf"]);
 st(f,out,64,V(f,24));st(f,out,96,V(f,1));f.jump("rows",[input,out,U(f,0)]);
 let i;[input,out,i]=f.block("rows",["readbuf","mutbuf","usize"]);
 f.branch(lt(f,i,U(f,354)),"row_header",[input,out,i],"budget",[input,out]);
 [input,out,i]=f.block("row_header",["readbuf","mutbuf","usize"]);
 const row=off(f,f.op("usize","int.mul.checked",[i,U(f,416)]),1600);
 const index=f.op("u64","int.cast",[i],{mode:"wrap"});
 f.branch(and(f,eq(f,ld(f,input,off(f,row,400)),index),eq(f,ld(f,input,off(f,row,408)),V(f,0))),
  "row",[input,out,i,row],"unsupported",[]);
 let p;[input,out,i,p]=f.block("row",["readbuf","mutbuf","usize","usize"]);
 status=H(f,"protected_row2432",[input,out,p]);
 f.branch(good(f,status),"record",[input,out,i],"failure",[status]);
 [input,out,i]=f.block("record",["readbuf","mutbuf","usize"]);
 const dst=off(f,f.op("usize","int.mul.checked",[i,U(f,640)]),4096);
 status=H(f,"save_comparison2432",[out,dst,f.op("u64","int.cast",[i],{mode:"wrap"}),V(f,0)]);
 f.branch(good(f,status),"next",[input,out,i],"failure",[status]);
 [input,out,i]=f.block("next",["readbuf","mutbuf","usize"]);
 const ni=off(f,i,1),pass=ld(f,out,104);
 st(f,out,40,f.op("u64","int.cast",[ni],{mode:"wrap"}));
 st(f,out,48,a64(f,ld(f,out,48),pass));
 st(f,out,32,f.op("u64","bit.and",[ld(f,out,32),pass]));
 f.jump("rows",[input,out,ni]);
 [input,out]=f.block("budget",["readbuf","mutbuf"]);
 status=H(f,"parent_budget2432",[input,out]);
 f.branch(good(f,status),"budget_record",[out],"failure",[status]);
 [out]=f.block("budget_record",["mutbuf"]);
 status=H(f,"save_comparison2432",[out,U(f,230656),V(f,354),V(f,1)]);
 f.branch(good(f,status),"complete",[out],"failure",[status]);
 [out]=f.block("complete",["mutbuf"]);
 const bp=ld(f,out,104);st(f,out,56,bp);
 st(f,out,32,f.op("u64","bit.and",[ld(f,out,32),bp]));st(f,out,80,V(f,379));
 H(f,"zero_words",[out,U(f,128),U(f,496)]);st(f,out,104,V(f,0));st(f,out,24,V(f,1));f.status(0);
 f.block("format",[]);f.status(1);f.block("unsupported",[]);f.status(2);
 let failure;[failure]=f.block("failure",["u32"]);f.ret(failure);functions.push(f.d);
}
return {schema:"hepta.hia.program.v9",module:"protected_original379_u2432_v1",functions};
}
