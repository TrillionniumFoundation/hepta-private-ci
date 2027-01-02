// Source-only new HIA comparator constructor; no target call at import.
function makeProgram(baseCore) {
 "use strict";
 const crypto=require("node:crypto");
 const names=["zero_words","set2432","copy2432","get32","put32",
              "add2432","sub2432","cmp2432","mul2432_u64"];
 if(!baseCore || baseCore.schema!=="hepta.hia.program.v9" ||
    !Array.isArray(baseCore.functions) || baseCore.functions.length!==20)
   throw new Error("FIXED_ORIGINAL379_CORE_SHAPE");
 const helpers=baseCore.functions.slice(0,9);
 if(JSON.stringify(helpers.map(x=>x.name))!==JSON.stringify(names) ||
    crypto.createHash("sha256").update(JSON.stringify(helpers),"utf8").digest("hex")
      !=="5810f916c2887744c3ba6a6c091eed6902d653da85e487fb124a5c80900c627d")
   throw new Error("FIXED_U2432_HELPER_IDENTITY");
 class Fn {
  constructor(name,types){this.n=1;this.d={name,params:types.map(type=>this.v(type)),
   returns:["u32"],effects:["read","write","trap"],entry:"entry",blocks:[]};
   this.b={id:"entry",params:this.d.params,ops:[],term:null};this.d.blocks.push(this.b);}
  v(type){return{name:"v"+this.n++,type};}
  p(){return this.b.params.map(x=>x.name);}
  block(id,types){this.b={id,params:types.map(t=>this.v(t)),ops:[],term:null};
   this.d.blocks.push(this.b);return this.p();}
  op(type,op,args=[],attrs={}){const out=type?[this.v(type)]:[];
   this.b.ops.push({op,args,out,attrs});return out.length?out[0].name:null;}
  c(type,value){return this.op(type,"const",[],{value});}
  call(type,name,args){return this.op(type,"call",args,{function:name});}
  ret(...values){this.b.term={op:"ret",values};}
  jump(target,args=[]){this.b.term={op:"jump",target,args};}
  branch(cond,t,ta,e,ea){this.b.term={op:"branch",cond,then:{target:t,args:ta},else:{target:e,args:ea}};}
 }
 const fields={sgn:0,a:1,b:2,c:3,d:4,e:5,f:6,v0:7,w0:8,v1:9,w1:10};
 const f=new Fn("ndu_terminal_gap_q64_v1",["readbuf","mutbuf"]);
 const at=n=>f.c("usize",n), reg=r=>128+304*r;
 const load=(b,n)=>f.op("u64","buffer.load.u64.le",[b,at(n)]);
 const field=(b,name)=>load(b,32+8*fields[name]);
 const merge=(a,b)=>f.op("u32","bit.or",[a,b]);
 const hc=(name,args,s)=>merge(s,f.call("u32",name,args));
 const set=(out,r,value,s)=>hc("set2432",[out,at(reg(r)),f.c("u64",value)],s);
 const copy=(out,d,s,st)=>hc("copy2432",[out,at(reg(d)),at(reg(s))],st);
 const add=(out,d,s,st)=>hc("add2432",[out,at(reg(d)),at(reg(s))],st);
 const sub=(out,d,s,st)=>hc("sub2432",[out,at(reg(d)),at(reg(s))],st);
 const cmp=(out,a,b)=>f.call("u32","cmp2432",[out,at(reg(a)),at(reg(b))]);
 function product(input,out,r,list,status){
  status=set(out,r,1,status);
  for(const name of list)status=hc("mul2432_u64",[out,at(reg(r)),
    typeof name==="number"?f.c("u64",name):field(input,name)],status);
  return status;
 }
 const ok=s=>f.op("bool","compare.eq",[s,f.c("u32",0)]);
 const finish=(out,relation,branch)=>f.jump("finish",
    [out,typeof relation==="number"?f.c("u64",relation):relation,f.c("u64",branch)]);

 let[input,out]=f.p();
 const shape=f.op("bool","bool.and",[
  f.op("bool","compare.eq",[f.op("usize","buffer.len",[input]),at(120)]),
  f.op("bool","compare.eq",[f.op("usize","buffer.len",[out]),at(4096)])]);
 f.branch(shape,"domain",[input,out],"format",[]);
 [input,out]=f.block("domain",["readbuf","mutbuf"]);
 let valid=f.op("bool","compare.eq",[load(input,0),f.c("u64",0x3144474e)]);
 const tests=[
  f.op("bool","compare.eq",[load(input,8),f.c("u64",1)]),
  f.op("bool","compare.eq",[load(input,16),f.c("u64",2432)]),
  f.op("bool","compare.eq",[load(input,24),f.c("u64",11)]),
  f.op("bool","compare.le",[field(input,"sgn"),f.c("u64",1)]),
  f.op("bool","bool.or",[
   f.op("bool","compare.eq",[field(input,"sgn"),f.c("u64",0)]),
   f.op("bool","compare.ne",[field(input,"a"),f.c("u64",0)])])];
 for(const name of ["b","d","e","f","w0","w1"])
  tests.push(f.op("bool","compare.gt",[field(input,name),f.c("u64",0)]));
 for(const test of tests)valid=f.op("bool","bool.and",[valid,test]);
 f.branch(valid,"initialize",[input,out],"format",[]);
 [input,out]=f.block("initialize",["readbuf","mutbuf"]);
 const cleared=f.call("u32","zero_words",[out,at(0),at(512)]);
 f.branch(ok(cleared),"beta_gate",[input,out],"overflow",[]);
 [input,out]=f.block("beta_gate",["readbuf","mutbuf"]);
 f.branch(f.op("bool","compare.eq",[field(input,"c"),f.c("u64",0)]),
  "zero_beta",[input,out],"gain_gate",[input,out]);
 [input,out]=f.block("zero_beta",["readbuf","mutbuf"]);
 let relation=f.op("u64","select",[
  f.op("bool","compare.eq",[field(input,"a"),f.c("u64",0)]),f.c("u64",0),
  f.op("u64","select",[
   f.op("bool","compare.eq",[field(input,"sgn"),f.c("u64",0)]),
   f.c("u64",1),f.c("u64",2)])]);
 finish(out,relation,0);
 [input,out]=f.block("gain_gate",["readbuf","mutbuf"]);
 f.branch(f.op("bool","compare.eq",[field(input,"a"),f.c("u64",0)]),
  "zero_gain",[input,out],"signed_gate",[input,out]);
 [input,out]=f.block("zero_gain",["readbuf","mutbuf"]);
 let status=product(input,out,0,["v0","w1"],f.c("u32",0));
 status=product(input,out,1,["v1","w0"],status);
 f.branch(ok(status),"zero_gain_finish",[out],"overflow",[]);
 [out]=f.block("zero_gain_finish",["mutbuf"]);
 const cv=cmp(out,0,1);
 relation=f.op("u64","select",[f.op("bool","compare.eq",[cv,f.c("u32",0)]),
  f.c("u64",0),f.op("u64","select",[f.op("bool","compare.eq",[cv,f.c("u32",2)]),
   f.c("u64",1),f.c("u64",2)])]);
 finish(out,relation,1);
 [input,out]=f.block("signed_gate",["readbuf","mutbuf"]);
 f.branch(f.op("bool","compare.eq",[field(input,"sgn"),f.c("u64",0)]),
  "positive_products",[input,out],"negative_products",[input,out]);
 for(const negative of [false,true]){
  const tag=negative?"negative":"positive", sameSign=negative?2:1;
  const prefix=["f","b","b","c","c","e"];
  const U=prefix.concat(negative?["v0","w1"]:["v1","w0"]);
  const V=prefix.concat(negative?["v1","w0"]:["v0","w1"]);
  const W=["a","a","d","d","f","f","w0","w1"];
  [input,out]=f.block(tag+"_products",["readbuf","mutbuf"]);
  let s=product(input,out,0,U,f.c("u32",0));
  s=product(input,out,1,V,s);s=product(input,out,2,W,s);
  f.branch(ok(s),tag+"_U_gt_V",[input,out],"overflow",[]);
  [input,out]=f.block(tag+"_U_gt_V",["readbuf","mutbuf"]);
  f.branch(f.op("bool","compare.eq",[cmp(out,0,1),f.c("u32",2)]),
   tag+"_subtract_V",[input,out],tag+"_T_nonpositive",[out]);
  [out]=f.block(tag+"_T_nonpositive",["mutbuf"]);finish(out,sameSign,2);
  [input,out]=f.block(tag+"_subtract_V",["readbuf","mutbuf"]);
  s=copy(out,3,0,f.c("u32",0));s=sub(out,3,1,s);
  f.branch(ok(s),tag+"_difference_gt_W",[input,out],"overflow",[]);
  [input,out]=f.block(tag+"_difference_gt_W",["readbuf","mutbuf"]);
  f.branch(f.op("bool","compare.eq",[cmp(out,3,2),f.c("u32",2)]),
   tag+"_polynomials",[input,out],tag+"_T_nonpositive",[out]);
  [input,out]=f.block(tag+"_polynomials",["readbuf","mutbuf"]);
  s=set(out,4,0,f.c("u32",0));s=set(out,5,0,s);
  for(const [list,multiplier] of [[U.concat(U),1],[V.concat(V),1],
                                 [W.concat(W),1],[V.concat(W),2]]){
   s=product(input,out,6,list.concat([multiplier]),s);s=add(out,4,6,s);
  }
  const R1=["a","a","d","d","f","f","b","b","c","c",
            "e","e","w0","w0","w1","w1",4];
  const R2=negative?
    ["a","a","d","d","f","f","f","b","b","c","c","e","w1","w0","w0","v1",4]:
    ["a","a","d","d","f","f","f","b","b","c","c","e","w0","w1","w1","v0",4];
  for(const list of [U.concat(V,[2]),U.concat(W,[2]),R1,R2]){
   s=product(input,out,6,list,s);s=add(out,5,6,s);
  }
  f.branch(ok(s),tag+"_polynomial_finish",[out],"overflow",[]);
  [out]=f.block(tag+"_polynomial_finish",["mutbuf"]);
  const comp=negative?cmp(out,4,5):cmp(out,5,4);
  relation=f.op("u64","select",[f.op("bool","compare.eq",[comp,f.c("u32",0)]),
    f.c("u64",0),f.op("u64","select",[f.op("bool","compare.eq",[comp,f.c("u32",2)]),
      f.c("u64",1),f.c("u64",2)])]);
  finish(out,relation,3);
 }

 let resultCode, branchCode;
 [out,resultCode,branchCode]=f.block("finish",["mutbuf","u64","u64"]);
 const finalClear=f.call("u32","zero_words",[out,at(0),at(512)]);
 f.branch(ok(finalClear),"write_header",[out,resultCode,branchCode],"overflow",[]);
 [out,resultCode,branchCode]=f.block("write_header",["mutbuf","u64","u64"]);
 const words=[f.c("u64",0x314f474e),f.c("u64",1),f.c("u64",2432),
              f.c("u64",1),resultCode,branchCode,f.c("u64",0),f.c("u64",0)];
 for(let i=0;i<words.length;i++)f.op(null,"buffer.store.u64.le",[out,at(8*i),words[i]]);
 f.ret(f.c("u32",0));
 f.block("format",[]);f.ret(f.c("u32",1));
 f.block("overflow",[]);f.ret(f.c("u32",3));
 return {schema:"hepta.hia.program.v9",module:"ndu_terminal_gap_q64_v1",
         functions:[...JSON.parse(JSON.stringify(helpers)),f.d]};
}
module.exports={makeProgram};
