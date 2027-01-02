// SOURCE ONLY: new internal arithmetic path, never invoked by this preparation.
// Input must be the exact saved original379 Core whose SHA is bound by the owner.
// Original exported overflow helpers, field structure, ABI header/records remain.
function optimizeGuard379FuelProgram(originalProgram) {
"use strict";
const expectedNames=["zero_words","set2432","copy2432","get32","put32","add2432","sub2432","cmp2432","mul2432_u64","load_word32","decode32","decode64","shl2432","field_structure379","accumulate_product2432","protected_row2432","accumulate_cost2432","parent_budget2432","save_comparison2432","guard379_field_u2432_v1"];
if(!originalProgram || originalProgram.schema!=="hepta.hia.program.v9" ||
 originalProgram.module!=="protected_original379_u2432_v1" ||
 !Array.isArray(originalProgram.functions) || originalProgram.functions.length!==20 ||
 originalProgram.functions.some((f,i)=>f.name!==expectedNames[i]))
 throw Error("EXACT_ORIGINAL379_REQUIRED");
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
const au=(f,a,b)=>f.op("usize","int.add.checked",[a,b]),off=(f,p,n)=>au(f,p,U(f,n));
const ld=(f,b,o)=>f.op("u64","buffer.load.u64.le",[b,typeof o==="number"?U(f,o):o]);
const st=(f,b,o,x)=>f.op(null,"buffer.store.u64.le",[b,typeof o==="number"?U(f,o):o,x]);
const H=(f,name,args)=>f.call("u32",name,args),good=(f,s)=>eq(f,s,C(f,0));
const combine=(f,a,b)=>f.op("u32","bit.or",[a,b]);
const rec=(f,b,p,j)=>ld(f,b,off(f,p,8*j));
const xor01=(f,a,b)=>f.op("u64","bit.xor",[a,b]);
const word=(f,input,base,j)=>f.call("u64","load_word32",[input,typeof base==="number"?U(f,base):base,typeof j==="number"?U(f,j):j]);
const mask32=(f,x)=>f.op("u64","bit.and",[x,V(f,4294967295)]);
const shr32=(f,x)=>f.op("u64","int.shr.checked",[x,V(f,32)]);
const wideLeft=1648,wideRight=1952,binsLeft=128,binsRight=736,cache=3328;
const replacements=new Map(), additions=[];
function keep(f,replace=false){if(replace)replacements.set(f.d.name,f.d);else additions.push(f.d);}
// Three exact base-2^32 digits for a<2^53, b<2^24.
// All multiplications/additions are u64 checked and below2^56.
function product53x24(f,a,b){
 const low=f.op("u64","int.mul.checked",[mask32(f,a),b]);
 const high=a64(f,f.op("u64","int.mul.checked",[shr32(f,a),b]),shr32(f,low));
 return [mask32(f,low),mask32(f,high),shr32(f,high)];
}
// Multiply three normalized u32 digits by D=2^53-99. Five normalized digits.
// At every recurrence carry<D; (digit*(2^32-99)+(carry&mask))<2^64.
function timesD(f,digits){
 const mask=V(f,4294967295),bits=V(f,32),lo=V(f,4294967197),hi=V(f,2097151);
 let carry=V(f,0);const result=[];
 for(const digit of digits){
  const z=a64(f,f.op("u64","int.mul.checked",[digit,lo]),f.op("u64","bit.and",[carry,mask]));
  const c0=a64(f,f.op("u64","int.mul.checked",[digit,hi]),f.op("u64","int.shr.checked",[carry,bits]));
  const next=a64(f,c0,f.op("u64","int.shr.checked",[z,bits]));
  result.push(f.op("u64","bit.and",[z,mask]));carry=next;
 }
 result.push(f.op("u64","bit.and",[carry,mask]),f.op("u64","int.shr.checked",[carry,bits]));
 return result;
}
function times99(f,digits){
 const mask=V(f,4294967295),bits=V(f,32),multiplier=V(f,99);
 let carry=V(f,0);const result=[];
 for(const digit of digits){
  const z=a64(f,f.op("u64","int.mul.checked",[digit,multiplier]),carry);
  result.push(f.op("u64","bit.and",[z,mask]));carry=f.op("u64","int.shr.checked",[z,bits]);
 }
 result.push(carry,V(f,0));return result;
}
// Redundant radix2^32: each digit is accumulated in a u64 cell.
// A shifted n-digit value uses exactly n+1 cells, no carry propagation here.
for(const [n,name,maxShift] of [[3,"add3_bins2432",2299],[5,"add5_bins2432",2194]]){
 const f=new Fn(name,["mutbuf","usize","u64",...Array(n).fill("u64")]);
 let [out,base,k,...digits]=f.p();
 let valid=and(f,or(f,eq(f,base,U(f,binsLeft)),eq(f,base,U(f,binsRight))),le(f,k,V(f,maxShift)));
 for(const digit of digits)valid=and(f,valid,lt(f,digit,V(f,4294967296)));
 f.branch(valid,"write",[out,base,k,...digits],"bad",[]);
 [out,base,k,...digits]=f.block("write",["mutbuf","usize","u64",...Array(n).fill("u64")]);
 const whole=f.op("usize","int.cast",[f.op("u64","int.shr.checked",[k,V(f,5)])],{mode:"wrap"});
 const r=f.op("u64","bit.and",[k,V(f,31)]),reverse=s64(f,V(f,32),r);
 const mask=V(f,4294967295),start=au(f,base,f.op("usize","int.mul.checked",[whole,U(f,8)]));
 for(let i=0;i<=n;i++){
  const lo=i<n?f.op("u64","bit.and",[f.op("u64","int.shl.checked",[digits[i],r]),mask]):null;
  const hi=i>0?f.op("u64","int.shr.checked",[digits[i-1],reverse]):null;
  const value=lo===null?hi:hi===null?lo:f.op("u64","bit.or",[lo,hi]);
  const p=off(f,start,8*i);st(f,out,p,a64(f,ld(f,out,p),value));
 }
 f.status(0);f.block("bad",[]);f.status(2);keep(f);
}
{
 const f=new Fn("normalize_bins2432",["mutbuf","usize","usize"]);
 let[out,base,dst]=f.p();
 const valid=or(f,and(f,eq(f,base,U(f,binsLeft)),eq(f,dst,U(f,wideLeft))),and(f,eq(f,base,U(f,binsRight)),eq(f,dst,U(f,wideRight))));
 f.branch(valid,"begin",[out,base,dst],"bad",[]);
 [out,base,dst]=f.block("begin",["mutbuf","usize","usize"]);
 f.jump("loop",[out,base,dst,U(f,0),V(f,0)]);
 let j,carry;[out,base,dst,j,carry]=f.block("loop",["mutbuf","usize","usize","usize","u64"]);
 f.branch(lt(f,j,U(f,38)),"pair",[out,base,dst,j,carry],"done",[carry]);
 [out,base,dst,j,carry]=f.block("pair",["mutbuf","usize","usize","usize","u64"]);
 const p=au(f,base,f.op("usize","int.mul.checked",[j,U(f,16)]));
 const a=a64(f,ld(f,out,p),carry),lo=mask32(f,a);
 const b=a64(f,ld(f,out,off(f,p,8)),shr32(f,a));
 const value=f.op("u64","bit.or",[lo,f.op("u64","int.shl.checked",[mask32(f,b),V(f,32)])]);
 st(f,out,au(f,dst,f.op("usize","int.mul.checked",[j,U(f,8)])),value);
 f.jump("loop",[out,base,dst,off(f,j,1),shr32(f,b)]);
 [carry]=f.block("done",["u64"]);f.ret(select(f,"u32",eq(f,carry,V(f,0)),C(f,0),C(f,3)));
 f.block("bad",[]);f.status(2);keep(f);
}
{
 const f=new Fn("prepare_coefficients379",["readbuf","mutbuf"]);let[input,out]=f.p();
 f.jump("loop",[input,out,U(f,0)]);
 let j;[input,out,j]=f.block("loop",["readbuf","mutbuf","usize"]);
 f.branch(lt(f,j,U(f,48)),"column",[input,out,j],"done",[]);
 [input,out,j]=f.block("column",["readbuf","mutbuf","usize"]);
 const status=H(f,"decode32",[word(f,input,64,off(f,j,48)),out,U(f,3200)]);
 f.branch(good(f,status),"save",[input,out,j],"failure",[status]);
 [input,out,j]=f.block("save",["readbuf","mutbuf","usize"]);
 const p=off(f,f.op("usize","int.mul.checked",[j,U(f,16)]),cache);
 const sign=ld(f,out,3200),n=ld(f,out,3208),q=ld(f,out,3216);
 st(f,out,p,n);st(f,out,off(f,p,8),f.op("u64","bit.or",[f.op("u64","int.shl.checked",[q,V(f,1)]),sign]));
 f.jump("loop",[input,out,off(f,j,1)]);
 f.block("done",[]);f.status(0);let failure;[failure]=f.block("failure",["u32"]);f.ret(failure);keep(f);
}
// Centering, finite words, raw frozen-old equality and parent-zero were checked
// by unchanged field_structure379 before coefficient preparation.
// For t=2*h*w1 with the stored sign: positive => (D*t,99*t);
// negative => (0,2^53*|t|). These are the same left/right integers as before.
{
 const f=new Fn("protected_row2432",["readbuf","mutbuf","usize"]);
 let[input,out,row]=f.p();
 H(f,"zero_words",[out,U(f,binsLeft),U(f,152)]);
 let status=H(f,"decode64",[ld(f,input,off(f,row,384)),out,U(f,3224),V(f,1)]);
 f.branch(and(f,good(f,status),le(f,ld(f,input,off(f,row,392)),V(f,1))),"margin",[input,out,row],"unsupported",[]);
 [input,out,row]=f.block("margin",["readbuf","mutbuf","usize"]);
 const marginN=ld(f,out,3232),marginQ=ld(f,out,3240);
 const marginDigits=timesD(f,[mask32(f,marginN),shr32(f,marginN),V(f,0)]);
 status=H(f,"add5_bins2432",[out,U(f,binsRight),a64(f,marginQ,V(f,149)),...marginDigits]);
 const tiny=f.op("u64","int.mul.checked",[V(f,9007199254740893),V(f,196)]);
 status=combine(f,status,H(f,"add5_bins2432",[out,U(f,binsRight),V(f,149),mask32(f,tiny),shr32(f,tiny),V(f,0),V(f,0),V(f,0)]));
 f.branch(good(f,status),"columns",[input,out,row,U(f,0)],"failure",[status]);
 let j;[input,out,row,j]=f.block("columns",["readbuf","mutbuf","usize","usize"]);
 f.branch(lt(f,j,U(f,48)),"column",[input,out,row,j],"finish",[out]);
 [input,out,row,j]=f.block("column",["readbuf","mutbuf","usize","usize"]);
 const hraw=ld(f,input,au(f,row,f.op("usize","int.mul.checked",[j,U(f,8)])));
 // Official int.shl.checked checks the count and wraps the u64 result.
 // Therefore (raw<<1)==0 recognizes exactly the two IEEE zero words.
 const zero=eq(f,f.op("u64","int.shl.checked",[hraw,V(f,1)]),V(f,0));
 f.branch(zero,"next",[input,out,row,j],"validate",[input,out,row,j,hraw]);
 let rawH;[input,out,row,j,rawH]=f.block("validate",["readbuf","mutbuf","usize","usize","u64"]);
 const he=f.op("u64","bit.and",[f.op("u64","int.shr.checked",[rawH,V(f,52)]),V(f,2047)]);
 const hf=f.op("u64","bit.and",[rawH,V(f,4503599627370495)]);
 const range=or(f,lt(f,he,V(f,1023)),and(f,eq(f,he,V(f,1023)),le(f,hf,V(f,9007))));
 const hs=f.op("u64","int.shr.checked",[rawH,V(f,63)]);
 const nonnegative=or(f,lt(f,j,U(f,24)),eq(f,hs,V(f,0)));
 f.branch(and(f,range,nonnegative),"term",[input,out,row,j,hs,he,hf],"unsupported",[]);
 let hSign,hExp,hFrac;[input,out,row,j,hSign,hExp,hFrac]=f.block("term",["readbuf","mutbuf","usize","usize","u64","u64","u64"]);
 const cacheP=off(f,f.op("usize","int.mul.checked",[j,U(f,16)]),cache);
 const wn=ld(f,out,cacheP),packed=ld(f,out,off(f,cacheP,8));
 f.branch(eq(f,wn,V(f,0)),"next",[input,out,row,j],"product",[input,out,row,j,wn,packed,hSign,hExp,hFrac]);
 let wN,packedW;[input,out,row,j,wN,packedW,hSign,hExp,hFrac]=f.block("product",["readbuf","mutbuf","usize","usize","u64","u64","u64","u64","u64"]);
 const isSub=eq(f,hExp,V(f,0));
 const hN=select(f,"u64",isSub,hFrac,a64(f,hFrac,V(f,4503599627370496)));
 const hQ=s64(f,select(f,"u64",isSub,V(f,1),hExp),V(f,1));
 const d=product53x24(f,hN,wN);
 const wq=f.op("u64","int.shr.checked",[packedW,V(f,1)]);
 const k=a64(f,a64(f,hQ,wq),V(f,1));
 const ws=f.op("u64","bit.and",[packedW,V(f,1)]);
 const sign=xor01(f,xor01(f,hSign,ws),ld(f,input,off(f,row,392)));
 f.branch(eq(f,sign,V(f,0)),"positive",[input,out,row,j,k,...d],"negative",[input,out,row,j,k,...d]);
 let shift,d0,d1,d2;[input,out,row,j,shift,d0,d1,d2]=f.block("positive",["readbuf","mutbuf","usize","usize","u64","u64","u64","u64"]);
 const left=timesD(f,[d0,d1,d2]),right=times99(f,[d0,d1,d2]);
 status=H(f,"add5_bins2432",[out,U(f,binsLeft),shift,...left]);
 status=combine(f,status,H(f,"add5_bins2432",[out,U(f,binsRight),shift,...right]));
 f.branch(good(f,status),"next",[input,out,row,j],"failure",[status]);
 [input,out,row,j,shift,d0,d1,d2]=f.block("negative",["readbuf","mutbuf","usize","usize","u64","u64","u64","u64"]);
 status=H(f,"add3_bins2432",[out,U(f,binsRight),a64(f,shift,V(f,53)),d0,d1,d2]);
 f.branch(good(f,status),"next",[input,out,row,j],"failure",[status]);
 [input,out,row,j]=f.block("next",["readbuf","mutbuf","usize","usize"]);
 f.jump("columns",[input,out,row,off(f,j,1)]);
 [out]=f.block("finish",["mutbuf"]);
 status=H(f,"normalize_bins2432",[out,U(f,binsLeft),U(f,wideLeft)]);
 status=combine(f,status,H(f,"normalize_bins2432",[out,U(f,binsRight),U(f,wideRight)]));
 f.branch(good(f,status),"complete",[out],"failure",[status]);
 [out]=f.block("complete",["mutbuf"]);
 st(f,out,104,select(f,"u64",ne(f,H(f,"cmp2432",[out,U(f,wideLeft),U(f,wideRight)]),C(f,1)),V(f,1),V(f,0)));f.status(0);
 f.block("unsupported",[]);f.status(2);let failure;[failure]=f.block("failure",["u32"]);f.ret(failure);keep(f,true);
}
// Same original-parent effective budget; do not reanchor to current.
// Partition magnitudes by the exact monotone finite-F32 absolute raw word.
// Positive-bin sum minus negative-bin sum is the sum of nonnegative absolute
// differences. Both sums separately satisfy the original2432-bit bound.
{
 const f=new Fn("parent_budget2432",["readbuf","mutbuf"]);let[input,out]=f.p();
 H(f,"zero_words",[out,U(f,binsLeft),U(f,152)]);f.jump("columns",[input,out,U(f,0)]);
 let j;[input,out,j]=f.block("columns",["readbuf","mutbuf","usize"]);
 f.branch(lt(f,j,U(f,48)),"column",[input,out,j],"finish",[out]);
 [input,out,j]=f.block("column",["readbuf","mutbuf","usize"]);
 const j1=off(f,j,48),wr=word(f,input,64,j1),pr=word(f,input,832,j1);
 let status=H(f,"decode32",[wr,out,U(f,3200)]);
 status=combine(f,status,H(f,"decode32",[pr,out,U(f,3224)]));
 const rr=ld(f,input,off(f,f.op("usize","int.mul.checked",[j,U(f,8)]),1216));
 status=combine(f,status,H(f,"decode64",[rr,out,U(f,3248),V(f,2)]));
 f.branch(good(f,status),"accumulate",[input,out,j,wr,pr],"unsupported",[]);
 let rawW,rawP;[input,out,j,rawW,rawP]=f.block("accumulate",["readbuf","mutbuf","usize","u64","u64"]);
 const ws=ld(f,out,3200),ps=ld(f,out,3224),wn=ld(f,out,3208),pn=ld(f,out,3232);
 const wq=ld(f,out,3216),pq=ld(f,out,3240),rn=ld(f,out,3256),rq=ld(f,out,3264);
 const opposite=ne(f,ws,ps),larger=le(f,f.op("u64","bit.and",[rawP,V(f,2147483647)]),f.op("u64","bit.and",[rawW,V(f,2147483647)]));
 const wbase=select(f,"usize",or(f,opposite,larger),U(f,binsLeft),U(f,binsRight));
 const pbase=select(f,"usize",and(f,f.op("bool","bool.not",[opposite]),larger),U(f,binsRight),U(f,binsLeft));
 const wd=product53x24(f,rn,wn),pd=product53x24(f,rn,pn);
 status=H(f,"add3_bins2432",[out,wbase,a64(f,a64(f,rq,wq),V(f,1)),...wd]);
 status=combine(f,status,H(f,"add3_bins2432",[out,pbase,a64(f,a64(f,rq,pq),V(f,1)),...pd]));
 f.branch(good(f,status),"next",[input,out,j],"failure",[status]);
 [input,out,j]=f.block("next",["readbuf","mutbuf","usize"]);f.jump("columns",[input,out,off(f,j,1)]);
 [out]=f.block("finish",["mutbuf"]);
 status=H(f,"normalize_bins2432",[out,U(f,binsLeft),U(f,wideLeft)]);
 status=combine(f,status,H(f,"normalize_bins2432",[out,U(f,binsRight),U(f,wideRight)]));
 status=combine(f,status,H(f,"sub2432",[out,U(f,wideLeft),U(f,wideRight)]));
 H(f,"zero_words",[out,U(f,wideRight),U(f,38)]);
 st(f,out,wideRight+152,V(f,512)); // 512*2^(64*19) = 4*2^1223.
 f.branch(good(f,status),"complete",[out],"failure",[status]);
 [out]=f.block("complete",["mutbuf"]);
 st(f,out,104,select(f,"u64",ne(f,H(f,"cmp2432",[out,U(f,wideLeft),U(f,wideRight)]),C(f,2)),V(f,1),V(f,0)));f.status(0);
 f.block("unsupported",[]);f.status(2);let failure;[failure]=f.block("failure",["u32"]);f.ret(failure);keep(f,true);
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
 st(f,out,64,V(f,24));st(f,out,96,V(f,1));
 status=H(f,"prepare_coefficients379",[input,out]);
 f.branch(good(f,status),"prepared",[input,out],"failure",[status]);
 [input,out]=f.block("prepared",["readbuf","mutbuf"]);f.jump("rows",[input,out,U(f,0)]);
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
 let failure;[failure]=f.block("failure",["u32"]);f.ret(failure);keep(f,true);
}
if(replacements.size!==3 || additions.length!==4)throw Error("EXACT_OPTIMIZATION_SHAPE");
return {schema:originalProgram.schema,module:"protected_original379_u2432_fuel_v2",
 functions:originalProgram.functions.map(f=>replacements.get(f.name)||f).concat(additions)};
}
