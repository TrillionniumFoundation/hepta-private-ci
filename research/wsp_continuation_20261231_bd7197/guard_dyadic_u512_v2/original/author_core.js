// Source construction only; no Hepta/SDK invocation or payoff evaluation.
function makeProgram(){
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
const functions=[],reg=r=>64+64*r;
const fields={b:0,c:1,d:2,e:3,k:4,ell:5,gain_sign:6,a:7,gden:8,e0:9,f0:10,e1:11,f1:12,t0:13,u0:14,t1:15,u1:16,m:17,mden:18,v:19,w:20};
const at=(f,n)=>f.c("usize",n);
const load=(f,b,n)=>f.op("u64","buffer.load.u64.le",[b,at(f,n)]);
const field=(f,b,n)=>load(f,b,32+8*fields[n]);
const store=(f,b,n,v)=>f.op(null,"buffer.store.u64.le",[b,at(f,n),v]);
const mergeStatus=(f,a,b)=>f.op("u32","bit.or",[a,b]);
const hc=(f,name,args,s)=>mergeStatus(f,s,f.call("u32",name,args));
function product(f,input,out,r,names,s){const base=at(f,reg(r));s=hc(f,"set_u64",[out,base,f.c("u64",1)],s);for(const name of names)s=hc(f,"mul_u64",[out,base,field(f,input,name)],s);return s;}
function times(f,input,out,r,names,s){const base=at(f,reg(r));for(const name of names)s=hc(f,"mul_u64",[out,base,field(f,input,name)],s);return s;}
const copy=(f,b,d,s,status)=>hc(f,"copy512",[b,at(f,reg(d)),at(f,reg(s))],status);
const add=(f,b,d,s,status)=>hc(f,"add512",[b,at(f,reg(d)),at(f,reg(s))],status);
const sub=(f,b,d,s,status)=>hc(f,"sub512",[b,at(f,reg(d)),at(f,reg(s))],status);
const cmp=(f,b,a,d)=>f.call("u32","cmp512",[b,at(f,reg(a)),at(f,reg(d))]);

{
 const f=new Fn("zero_words",["mutbuf","usize","usize"]);
 let[b,base,n]=f.p();f.jump("loop",[b,base,n,f.c("usize",0)]);
 let i;[b,base,n,i]=f.block("loop",["mutbuf","usize","usize","usize"]);
 f.branch(f.op("bool","compare.lt",[i,n]),"write",[b,base,n,i],"done",[]);
 [b,base,n,i]=f.block("write",["mutbuf","usize","usize","usize"]);
 const off=f.op("usize","int.add.checked",[base,f.op("usize","int.mul.checked",[i,f.c("usize",8)])]);
 f.op(null,"buffer.store.u64.le",[b,off,f.c("u64",0)]);
 f.jump("loop",[b,base,n,f.op("usize","int.add.checked",[i,f.c("usize",1)])]);
 f.block("done",[]);f.status(0);functions.push(f.d);
}
{
 const f=new Fn("set_u64",["mutbuf","usize","u64"]);const[b,base,k]=f.p();
 const status=f.call("u32","zero_words",[b,base,f.c("usize",8)]);
 f.op(null,"buffer.store.u64.le",[b,base,k]);f.ret(status);functions.push(f.d);
}
{
 const f=new Fn("copy512",["mutbuf","usize","usize"]);
 let[b,d,s]=f.p();f.jump("loop",[b,d,s,f.c("usize",0)]);
 let i;[b,d,s,i]=f.block("loop",["mutbuf","usize","usize","usize"]);
 f.branch(f.op("bool","compare.lt",[i,f.c("usize",8)]),"step",[b,d,s,i],"done",[]);
 [b,d,s,i]=f.block("step",["mutbuf","usize","usize","usize"]);
 const off=f.op("usize","int.mul.checked",[i,f.c("usize",8)]);
 const val=f.op("u64","buffer.load.u64.le",[b,f.op("usize","int.add.checked",[s,off])]);
 f.op(null,"buffer.store.u64.le",[b,f.op("usize","int.add.checked",[d,off]),val]);
 f.jump("loop",[b,d,s,f.op("usize","int.add.checked",[i,f.c("usize",1)])]);
 f.block("done",[]);f.status(0);functions.push(f.d);
}

{
 const f=new Fn("get32",["mutbuf","usize","usize"],["u64"],["read","trap"]);const[b,base,i]=f.p();
 const j=f.op("usize","int.shr.checked",[i,f.c("usize",1)]);
 const addr=f.op("usize","int.add.checked",[base,f.op("usize","int.mul.checked",[j,f.c("usize",8)])]);
 const odd=f.op("usize","bit.and",[i,f.c("usize",1)]);
 const shift=f.op("u64","int.cast",[f.op("usize","int.mul.checked",[odd,f.c("usize",32)])],{mode:"wrap"});
 const val=f.op("u64","buffer.load.u64.le",[b,addr]);
 f.ret(f.op("u64","bit.and",[f.op("u64","int.shr.checked",[val,shift]),f.c("u64",4294967295)]));functions.push(f.d);
}
{
 const f=new Fn("put32",["mutbuf","usize","usize","u64"]);const[b,base,i,x]=f.p();
 const j=f.op("usize","int.shr.checked",[i,f.c("usize",1)]);
 const addr=f.op("usize","int.add.checked",[base,f.op("usize","int.mul.checked",[j,f.c("usize",8)])]);
 const odd=f.op("usize","bit.and",[i,f.c("usize",1)]);
 const shift=f.op("u64","int.cast",[f.op("usize","int.mul.checked",[odd,f.c("usize",32)])],{mode:"wrap"});
 const scale=f.op("u64","int.shl.checked",[f.c("u64",1),shift]);
 const mask=f.op("u64","int.mul.checked",[f.c("u64",4294967295),scale]);
 const old=f.op("u64","buffer.load.u64.le",[b,addr]);
 const kept=f.op("u64","bit.and",[old,f.op("u64","bit.not",[mask])]);
 const next=f.op("u64","bit.or",[kept,f.op("u64","int.mul.checked",[x,scale])]);
 f.op(null,"buffer.store.u64.le",[b,addr,next]);f.status(0);functions.push(f.d);
}

for(const subtract of [false,true]){
 const f=new Fn(subtract?"sub512":"add512",["mutbuf","usize","usize"]);
 let[b,d,s]=f.p();f.jump("loop",[b,d,s,f.c("usize",0),f.c("u64",0)]);
 let i,carry;[b,d,s,i,carry]=f.block("loop",["mutbuf","usize","usize","usize","u64"]);
 f.branch(f.op("bool","compare.lt",[i,f.c("usize",8)]),"step",[b,d,s,i,carry],"done",[carry]);
 [b,d,s,i,carry]=f.block("step",["mutbuf","usize","usize","usize","u64"]);
 const off=f.op("usize","int.mul.checked",[i,f.c("usize",8)]);
 const da=f.op("usize","int.add.checked",[d,off]),sa=f.op("usize","int.add.checked",[s,off]);
 const x=f.op("u64","buffer.load.u64.le",[b,da]),y=f.op("u64","buffer.load.u64.le",[b,sa]);
 const first=f.op("u64",subtract?"int.sub.wrap":"int.add.wrap",[x,y]);
 const value=f.op("u64",subtract?"int.sub.wrap":"int.add.wrap",[first,carry]);
 const c0=f.op("bool","compare.lt",subtract?[x,y]:[first,x]);
 const c1=f.op("bool","compare.lt",subtract?[first,carry]:[value,first]);
 const cb=f.op("bool","bool.or",[c0,c1]);
 const next=f.op("u64","select",[cb,f.c("u64",1),f.c("u64",0)]);
 f.op(null,"buffer.store.u64.le",[b,da,value]);
 f.jump("loop",[b,d,s,f.op("usize","int.add.checked",[i,f.c("usize",1)]),next]);
 [carry]=f.block("done",["u64"]);
 f.ret(f.op("u32","select",[f.op("bool","compare.eq",[carry,f.c("u64",0)]),f.c("u32",0),f.c("u32",3)]));
 functions.push(f.d);
}

{
 const f=new Fn("cmp512",["mutbuf","usize","usize"],["u32"],["read","trap"]);
 let[b,a,d]=f.p();f.jump("loop",[b,a,d,f.c("usize",8)]);
 let n;[b,a,d,n]=f.block("loop",["mutbuf","usize","usize","usize"]);
 f.branch(f.op("bool","compare.eq",[n,f.c("usize",0)]),"equal",[],"step",[b,a,d,n]);
 [b,a,d,n]=f.block("step",["mutbuf","usize","usize","usize"]);
 const j=f.op("usize","int.sub.checked",[n,f.c("usize",1)]);
 const off=f.op("usize","int.mul.checked",[j,f.c("usize",8)]);
 const x=f.op("u64","buffer.load.u64.le",[b,f.op("usize","int.add.checked",[a,off])]);
 const y=f.op("u64","buffer.load.u64.le",[b,f.op("usize","int.add.checked",[d,off])]);
 f.branch(f.op("bool","compare.eq",[x,y]),"loop",[b,a,d,j],"different",[x,y]);
 let xx,yy;[xx,yy]=f.block("different",["u64","u64"]);
 f.ret(f.op("u32","select",[f.op("bool","compare.lt",[xx,yy]),f.c("u32",1),f.c("u32",2)]));
 f.block("equal",[]);f.status(0);functions.push(f.d);
}

{
 const f=new Fn("mul_u64",["mutbuf","usize","u64"]);
 let[b,base,k]=f.p();
 let lo=f.op("u64","bit.and",[k,f.c("u64",4294967295)]);
 let hi=f.op("u64","int.shr.checked",[k,f.c("u64",32)]);
 f.jump("loop",[b,base,lo,hi,f.c("usize",0),f.c("u64",0)]);
 let i,carry;[b,base,lo,hi,i,carry]=f.block("loop",["mutbuf","usize","u64","u64","usize","u64"]);
 f.branch(f.op("bool","compare.lt",[i,f.c("usize",16)]),"step",[b,base,lo,hi,i,carry],"done",[carry]);
 [b,base,lo,hi,i,carry]=f.block("step",["mutbuf","usize","u64","u64","usize","u64"]);
 const digit=f.call("u64","get32",[b,base,i]),mask=f.c("u64",4294967295),sh=f.c("u64",32);
 const p0=f.op("u64","int.mul.checked",[digit,lo]),p1=f.op("u64","int.mul.checked",[digit,hi]);
 const low=f.op("u64","int.add.checked",[f.op("u64","bit.and",[p0,mask]),f.op("u64","bit.and",[carry,mask])]);
 let middle=f.op("u64","int.add.checked",[f.op("u64","int.shr.checked",[p0,sh]),f.op("u64","bit.and",[p1,mask])]);
 middle=f.op("u64","int.add.checked",[middle,f.op("u64","int.shr.checked",[carry,sh])]);
 middle=f.op("u64","int.add.checked",[middle,f.op("u64","int.shr.checked",[low,sh])]);
 const high=f.op("u64","int.add.checked",[f.op("u64","int.shr.checked",[p1,sh]),f.op("u64","int.shr.checked",[middle,sh])]);

 const outDigit=f.op("u64","bit.and",[low,mask]),midDigit=f.op("u64","bit.and",[middle,mask]);
 f.branch(f.op("bool","compare.lt",[high,f.c("u64",4294967296)]),"write",[b,base,lo,hi,i,outDigit,midDigit,high],"overflow",[]);
 let x,y,h;[b,base,lo,hi,i,x,y,h]=f.block("write",["mutbuf","usize","u64","u64","usize","u64","u64","u64"]);
 const next=f.op("u64","int.add.checked",[f.op("u64","int.mul.checked",[h,f.c("u64",4294967296)]),y]);
 f.call("u32","put32",[b,base,i,x]);
 f.jump("loop",[b,base,lo,hi,f.op("usize","int.add.checked",[i,f.c("usize",1)]),next]);
 [carry]=f.block("done",["u64"]);
 f.ret(f.op("u32","select",[f.op("bool","compare.eq",[carry,f.c("u64",0)]),f.c("u32",0),f.c("u32",3)]));
 f.block("overflow",[]);f.status(3);functions.push(f.d);
}

{
 const f=new Fn("ndu_conditional_bound_v1",["readbuf","mutbuf"]);
 let[input,out]=f.p();
 const ni=f.op("usize","buffer.len",[input]),no=f.op("usize","buffer.len",[out]);
 const shape=f.op("bool","bool.and",[f.op("bool","compare.eq",[ni,f.c("usize",200)]),f.op("bool","compare.eq",[no,f.c("usize",704)])]);
 f.branch(shape,"domain",[input,out],"format",[]);
 [input,out]=f.block("domain",["readbuf","mutbuf"]);
 const mode=load(f,input,16),gainSign=field(f,input,"gain_sign"),gainMag=field(f,input,"a");
 let valid=f.op("bool","compare.eq",[load(f,input,0),f.c("u64",0x3155444e)]);
 for(const test of [
 f.op("bool","compare.eq",[load(f,input,8),f.c("u64",1)]),
 f.op("bool","compare.eq",[load(f,input,24),f.c("u64",0)]),
 f.op("bool","compare.le",[mode,f.c("u64",1)]),
 f.op("bool","compare.le",[gainSign,f.c("u64",1)]),
 f.op("bool","bool.or",[f.op("bool","compare.eq",[gainSign,f.c("u64",0)]),f.op("bool","compare.ne",[gainMag,f.c("u64",0)])])
 ])valid=f.op("bool","bool.and",[valid,test]);
 for(const name of ["c","d","e","k","ell","gden","f0","f1","u0","u1","mden","w"])
   valid=f.op("bool","bool.and",[valid,f.op("bool","compare.gt",[field(f,input,name),f.c("u64",0)])]);
 const globalVariance=f.op("bool","bool.and",[f.op("bool","compare.eq",[field(f,input,"v"),f.c("u64",0)]),f.op("bool","compare.eq",[field(f,input,"w"),f.c("u64",1)])]);
 valid=f.op("bool","bool.and",[valid,f.op("bool","bool.or",[f.op("bool","compare.eq",[mode,f.c("u64",1)]),globalVariance])]);
 f.branch(valid,"initialize",[input,out,mode],"format",[]);
 let md;[input,out,md]=f.block("initialize",["readbuf","mutbuf","u64"]);
 f.call("u32","zero_words",[out,f.c("usize",0),f.c("usize",88)]);
 store(f,out,0,f.c("u64",0x314f444e));store(f,out,8,md);
 f.branch(f.op("bool","compare.eq",[md,f.c("u64",0)]),"global",[input,out],"local",[input,out]);

 [input,out]=f.block("global",["readbuf","mutbuf"]);
 let s=f.c("u32",0);
 s=product(f,input,out,0,["k","k","c","c","e"],s);
 s=product(f,input,out,1,["c","c","e"],s);
 s=product(f,input,out,2,["b","b","d"],s);
 s=add(f,out,1,2,s);s=times(f,input,out,1,["ell","ell"],s);
 f.branch(f.op("bool","compare.eq",[s,f.c("u32",0)]),"check_kappa",[input,out],"overflow",[]);
 [input,out]=f.block("local",["readbuf","mutbuf"]);
 s=f.c("u32",0);
 s=product(f,input,out,3,["d","w"],s);s=product(f,input,out,2,["v","e"],s);
 s=add(f,out,3,2,s);
 s=copy(f,out,0,3,s);s=times(f,input,out,0,["k","k","c","c"],s);
 s=copy(f,out,1,3,s);s=times(f,input,out,1,["c","c"],s);
 s=product(f,input,out,2,["b","b","v","d"],s);
 s=add(f,out,1,2,s);s=times(f,input,out,1,["ell","ell"],s);
 f.branch(f.op("bool","compare.eq",[s,f.c("u32",0)]),"check_kappa",[input,out],"overflow",[]);
 [input,out]=f.block("check_kappa",["readbuf","mutbuf"]);
 const comparison=cmp(f,out,0,1);
 f.branch(f.op("bool","compare.ne",[comparison,f.c("u32",1)]),"gain_terms",[input,out],"kappa_rejected",[]);
 [input,out]=f.block("gain_terms",["readbuf","mutbuf"]);
 store(f,out,16,f.c("u64",1));s=f.c("u32",0);
 s=product(f,input,out,4,["gden","ell","f0","f1","u0","u1"],s);
 s=product(f,input,out,5,["a","ell","f0","f1","u0","u1"],s);
 s=hc(f,"set_u64",[out,at(f,reg(6)),f.c("u64",0)],s);
 for(const term of [["k","e0","gden","f1","u0","u1"],
                    ["k","e1","gden","f0","u0","u1"],
                    ["t0","gden","ell","f0","f1","u1"],
                    ["t1","gden","ell","f0","f1","u0"]]){
   s=product(f,input,out,2,term,s);s=add(f,out,6,2,s);
 }
 f.branch(f.op("bool","compare.eq",[s,f.c("u32",0)]),"gain_sign",[input,out],"overflow",[]);

 [input,out]=f.block("gain_sign",["readbuf","mutbuf"]);
 f.branch(f.op("bool","compare.eq",[field(f,input,"gain_sign"),f.c("u64",0)]),"lower_compare",[input,out],"negative_gain",[input,out]);
 [input,out]=f.block("negative_gain",["readbuf","mutbuf"]);
 s=add(f,out,6,5,f.c("u32",0));
 s=hc(f,"set_u64",[out,at(f,reg(5)),f.c("u64",0)],s);
 f.branch(f.op("bool","compare.eq",[s,f.c("u32",0)]),"lower_compare",[input,out],"overflow",[]);
 [input,out]=f.block("lower_compare",["readbuf","mutbuf"]);
 f.branch(f.op("bool","compare.ne",[cmp(f,out,5,6),f.c("u32",1)]),"lower_nonnegative",[input,out],"lower_negative",[input,out]);
 [input,out]=f.block("lower_nonnegative",["readbuf","mutbuf"]);
 s=copy(f,out,7,5,f.c("u32",0));s=sub(f,out,7,6,s);
 store(f,out,32,f.c("u64",0));
 f.branch(f.op("bool","compare.eq",[s,f.c("u32",0)]),"margin_terms",[input,out],"overflow",[]);
 [input,out]=f.block("lower_negative",["readbuf","mutbuf"]);
 s=copy(f,out,7,6,f.c("u32",0));s=sub(f,out,7,5,s);
 store(f,out,32,f.c("u64",1));
 f.branch(f.op("bool","compare.eq",[s,f.c("u32",0)]),"margin_terms",[input,out],"overflow",[]);
 [input,out]=f.block("margin_terms",["readbuf","mutbuf"]);
 s=copy(f,out,8,4,f.c("u32",0));s=times(f,input,out,8,["mden"],s);
 s=copy(f,out,9,7,s);s=times(f,input,out,9,["mden"],s);
 s=copy(f,out,2,4,s);s=times(f,input,out,2,["m"],s);
 f.branch(f.op("bool","compare.eq",[s,f.c("u32",0)]),"margin_sign",[input,out],"overflow",[]);
 [input,out]=f.block("margin_sign",["readbuf","mutbuf"]);
 f.branch(f.op("bool","compare.eq",[load(f,out,32),f.c("u64",0)]),"margin_compare",[out],"margin_negative_sum",[out]);
 [out]=f.block("margin_negative_sum",["mutbuf"]);
 s=add(f,out,9,2,f.c("u32",0));store(f,out,40,f.c("u64",1));
 f.branch(f.op("bool","compare.eq",[s,f.c("u32",0)]),"finish",[out],"overflow",[]);

 [out]=f.block("margin_compare",["mutbuf"]);
 f.branch(f.op("bool","compare.ne",[cmp(f,out,9,2),f.c("u32",1)]),"margin_nonnegative",[out],"margin_negative_difference",[out]);
 [out]=f.block("margin_nonnegative",["mutbuf"]);
 s=sub(f,out,9,2,f.c("u32",0));store(f,out,40,f.c("u64",0));
 f.branch(f.op("bool","compare.eq",[s,f.c("u32",0)]),"finish",[out],"overflow",[]);
 [out]=f.block("margin_negative_difference",["mutbuf"]);
 s=sub(f,out,2,9,f.c("u32",0));s=copy(f,out,9,2,s);
 store(f,out,40,f.c("u64",1));
 f.branch(f.op("bool","compare.eq",[s,f.c("u32",0)]),"finish",[out],"overflow",[]);
 [out]=f.block("finish",["mutbuf"]);
 f.call("u32","set_u64",[out,at(f,reg(3)),f.c("u64",0)]);
 const nonzero=f.op("bool","compare.ne",[cmp(f,out,9,3),f.c("u32",0)]);
 const positive=f.op("bool","bool.and",[nonzero,f.op("bool","compare.eq",[load(f,out,40),f.c("u64",0)])]);
 store(f,out,24,f.op("u64","select",[positive,f.c("u64",1),f.c("u64",0)]));
 f.status(0);
 f.block("format",[]);f.status(1);
 f.block("kappa_rejected",[]);f.status(2);
 f.block("overflow",[]);f.status(3);
 functions.push(f.d);
}
return {schema:"hepta.hia.program.v9",module:"ndu_conditional_bound_u512_v1",functions};
}
