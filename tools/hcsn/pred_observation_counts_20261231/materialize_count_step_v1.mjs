/** Deterministic source materializer only. Does not parse, compile or execute HIA. */
export function materialize() {

class Fn {
  constructor(name, types, effects, returns="u32") { this.name=name;this.types=types;this.effects=effects;this.returns=returns;this.n=0;this.blocks=[];this.lines=[];this.block("entry",types); }
  reg(type) { return {name:"v"+(this.n++),type}; }
  block(name, types=[]) { if(this.current&&!this.current.terminated)throw Error("unterminated "+this.name+"/"+this.current.name); const params=types.map(t=>this.reg(t)); this.current={name,params,scope:new Map(params.map(v=>[v.name,v.type])),instructions:[],terminated:false}; this.blocks.push(this.current);this.lines.push("block "+name+"("+params.map(v=>v.name+":"+v.type).join(",")+")");return params; }
  args(args) { for(const a of args)if(!a||this.current.scope.get(a.name)!==a.type)throw Error("scope "+this.name+"/"+this.current.name);return args.map(a=>a.name).join(","); }
  op(type,op,args=[],attrs) { const as=this.args(args); const out=type?this.reg(type):null; if(out)this.current.scope.set(out.name,out.type);this.lines.push("  "+(out?out.name+":"+out.type:"_")+" = "+op+"("+as+")"+(attrs?" "+JSON.stringify(attrs):""));this.current.instructions.push({op,args:args.map(v=>({...v})),out,attrs:attrs||{}});return out; }
  c(type,value){return this.op(type,"const",[],{value});}
  call(type,name,args){return this.op(type,"call",args,{function:name});}
  cmp(op,a,b){if(a.type!==b.type)throw Error("comparison types");return this.op("bool","compare."+op,[a,b]);}
  bool(op,a,b){return this.op("bool","bool."+op,b?[a,b]:[a]);}
  term(t,line){if(this.current.terminated)throw Error("double terminator");this.current.terminated=true;this.current.terminator=t;this.lines.push("  "+line);}
  jump(target,args=[]){const as=this.args(args);this.term({op:"jump",target,args},"jump "+target+"("+as+")");}
  branch(cond,yes,yargs,no,nargs){if(cond.type!=="bool")throw Error("branch condition");this.args([cond]); const ya=this.args(yargs),na=this.args(nargs);this.term({op:"branch",cond,yes,yargs,no,nargs},"branch "+cond.name+" "+yes+"("+ya+") "+no+"("+na+")");}
  ret(v){this.args([v]);if(v.type!==this.returns)throw Error("return");this.term({op:"ret",values:[v]},"ret("+v.name+")");}
  error(name,code){this.block(name);this.ret(this.c("u32",code));}
  finish(){if(!this.current.terminated)throw Error("unfinished");const e=this.blocks[0].params; const source="fn "+this.name+"("+e.map(v=>v.name+":"+v.type).join(",")+") -> ("+this.returns+") effects("+this.effects.join(",")+") entry(entry)\n"+this.lines.join("\n")+"\nend\n"; return {name:this.name,types:this.types,effects:this.effects,returns:this.returns,blocks:this.blocks,source};}
}
const fns=[];
const add=f=>{const out=f.finish();fns.push(out);return out;};
const checkAnd=(f,checks)=>checks.reduce((a,b)=>a?f.bool("and",a,b):b,null);
const addi=(f,v,k)=>f.op(v.type,"int.add.checked",[v,f.c(v.type,k)]);
const cast=(f,type,v)=>f.op(type,"int.cast",[v],{mode:"checked"});
const offset=(f,z,fl,c)=>{const a=f.op("usize","int.mul.checked",[z,f.c("usize",64)]);const b=f.op("usize","int.add.checked",[a,fl]);const d=f.op("usize","int.mul.checked",[b,f.c("usize",65)]);const e=f.op("usize","int.add.checked",[d,c]);const q=f.op("usize","int.mul.checked",[e,f.c("usize",8)]);return f.op("usize","int.add.checked",[q,f.c("usize",128)]);};
const load32=(f,buf,at)=>f.call("u32","pc_load32",[buf,f.c("usize",at)]);
const store32=(f,buf,at,v)=>f.call("u32","pc_store32",[buf,f.c("usize",at),v]);
const wordMagic=s=>Array.from(s).reduce((a,c,i)=>a+c.charCodeAt(0)*2**(8*i),0);


{
 const f=new Fn("pc_load32",["readbuf","usize"],["read","trap"]);const [buf,base]=f.blocks[0].params;let acc=f.c("u32",0);
 for(let i=0;i<4;i++){const at=f.op("usize","int.add.checked",[base,f.c("usize",i)]);const byte=f.op("u8","buffer.load",[buf,at]);const wide=cast(f,"u32",byte);const shifted=f.op("u32","int.shl.checked",[wide,f.c("u32",8*i)]);acc=f.op("u32","bit.or",[acc,shifted]);}
 f.ret(acc);add(f);
}
{
 const f=new Fn("pc_store32",["mutbuf","usize","u32"],["write","trap"]);const [buf,base,value]=f.blocks[0].params;
 for(let i=0;i<4;i++){const shifted=f.op("u32","int.shr.checked",[value,f.c("u32",8*i)]);const byte=f.op("u8","int.cast",[shifted],{mode:"wrap"});const at=f.op("usize","int.add.checked",[base,f.c("usize",i)]);f.op(null,"buffer.store",[buf,at,byte]);}
 f.ret(f.c("u32",0));add(f);
}
{
 const f=new Fn("pc_validate_prefix",["readbuf","usize"],["read","trap"]);
 {const[s,t]=f.blocks[0].params;f.jump("loop",[s,t,f.c("usize",32)]);}
 {const[s,t,i]=f.block("loop",["readbuf","usize","usize"]);f.branch(f.cmp("lt",i,f.c("usize",128)),"item",[s,t,i],"ok",[]);}
 {const[s,t,i]=f.block("item",["readbuf","usize","usize"]);const value=f.op("u8","buffer.load",[s,i]);const end=addi(f,t,64);const active=f.bool("and",f.cmp("ge",i,f.c("usize",64)),f.cmp("lt",i,end));const allowed=f.op("bool","select",[active,f.cmp("le",value,f.c("u8",1)),f.cmp("eq",value,f.c("u8",0))]);f.branch(allowed,"advance",[s,t,i],"error11",[]);}
 {const[s,t,i]=f.block("advance",["readbuf","usize","usize"]);f.jump("loop",[s,t,addi(f,i,1)]);}
 f.block("ok");f.ret(f.c("u32",0));f.error("error11",11);add(f);
}
for(const [name,loan] of [["pc_validate_counts_ro","readbuf"],["pc_validate_counts_rw","mutbuf"]]){
 const f=new Fn(name,[loan,"usize"],["read","trap"]);
 {const[s,t]=f.blocks[0].params;f.branch(f.cmp("le",t,f.c("usize",64)),"setup",[s,t],"error11",[]);}
 {const[s,t]=f.block("setup",[loan,"usize"]);const nz=f.op("usize","select",[f.cmp("eq",t,f.c("usize",0)),f.c("usize",1),t]);const exponent=f.op("usize","int.sub.checked",[nz,f.c("usize",1)]);const bound=f.op("u64","int.shl.checked",[f.c("u64",1),cast(f,"u64",exponent)]);f.jump("plane",[s,t,bound,f.c("usize",0)]);}
 {const[s,t,b,z]=f.block("plane",[loan,"usize","u64","usize"]);f.branch(f.cmp("lt",z,f.c("usize",2)),"row",[s,t,b,z,f.c("usize",0),b],"ok",[]);}
 {const[s,t,b,z,fl,r]=f.block("row",[loan,"usize","u64","usize","usize","u64"]);f.branch(f.cmp("lt",fl,f.c("usize",64)),"cell",[s,t,b,z,fl,f.c("usize",0),r],"plane_end",[s,t,b,z,r]);}
 {const[s,t,b,z,fl,c,r]=f.block("cell",[loan,"usize","u64","usize","usize","usize","u64"]);f.branch(f.cmp("lt",c,f.c("usize",65)),"item",[s,t,b,z,fl,c,r],"row_next",[s,t,b,z,fl,r]);}
 {const[s,t,b,z,fl,c,r]=f.block("item",[loan,"usize","u64","usize","usize","usize","u64"]);const value=f.op("u64","buffer.load.u64.le",[s,offset(f,z,fl,c)]);const flimit=f.op("usize","select",[f.cmp("eq",t,f.c("usize",0)),f.c("usize",1),t]);const active=f.bool("and",f.cmp("lt",fl,flimit),f.cmp("le",c,t));const allowed=f.op("bool","select",[active,f.cmp("le",value,r),f.cmp("eq",value,f.c("u64",0))]);f.branch(allowed,"accepted",[s,t,b,z,fl,c,r,value,active],"error11",[]);}
 {const[s,t,b,z,fl,c,r,value,active]=f.block("accepted",[loan,"usize","u64","usize","usize","usize","u64","u64","bool"]);const decrement=f.op("u64","select",[active,value,f.c("u64",0)]);const remaining=f.op("u64","int.sub.checked",[r,decrement]);f.jump("cell",[s,t,b,z,fl,addi(f,c,1),remaining]);}
 {const[s,t,b,z,fl,r]=f.block("row_next",[loan,"usize","u64","usize","usize","u64"]);f.jump("row",[s,t,b,z,addi(f,fl,1),r]);}
 {const[s,t,b,z,r]=f.block("plane_end",[loan,"usize","u64","usize","u64"]);f.branch(f.cmp("eq",r,f.c("u64",0)),"plane_next",[s,t,b,z],"error11",[]);}
 {const[s,t,b,z]=f.block("plane_next",[loan,"usize","u64","usize"]);f.jump("plane",[s,t,b,addi(f,z,1)]);}
 f.block("ok");f.ret(f.c("u32",0));f.error("error11",11);add(f);
}


{
 const f=new Fn("pc_add_output",["mutbuf","usize","usize","usize","u64","u64"],["read","write","trap"]);
 {const[n,z,fl,c,value,bound]=f.blocks[0].params;const at=offset(f,z,fl,c);const old=f.op("u64","buffer.load.u64.le",[n,at]);f.branch(f.cmp("le",old,bound),"room",[n,at,old,value,bound],"error15",[]);}
 {const[n,at,old,value,bound]=f.block("room",["mutbuf","usize","u64","u64","u64"]);const available=f.op("u64","int.sub.checked",[bound,old]);f.branch(f.cmp("le",value,available),"write",[n,at,old,value],"error15",[]);}
 {const[n,at,old,value]=f.block("write",["mutbuf","usize","u64","u64"]);const sum=f.op("u64","int.add.checked",[old,value]);f.op(null,"buffer.store.u64.le",[n,at,sum]);f.ret(f.c("u32",0));}
 f.error("error15",15);add(f);
}
{
 const f=new Fn("pc_seed_first",["mutbuf","usize"],["write","trap"]);
 {const[n,symbol]=f.blocks[0].params;f.jump("loop",[n,symbol,f.c("usize",0)]);}
 {const[n,symbol,z]=f.block("loop",["mutbuf","usize","usize"]);f.branch(f.cmp("lt",z,f.c("usize",2)),"item",[n,symbol,z],"ok",[]);}
 {const[n,symbol,z]=f.block("item",["mutbuf","usize","usize"]);const correct=f.op("usize","select",[f.cmp("eq",z,symbol),f.c("usize",1),f.c("usize",0)]);f.op(null,"buffer.store.u64.le",[n,offset(f,z,f.c("usize",0),correct),f.c("u64",1)]);f.jump("loop",[n,symbol,addi(f,z,1)]);}
 f.block("ok");f.ret(f.c("u32",0));add(f);
}
{
 const f=new Fn("pc_transition",["readbuf","mutbuf","usize","usize"],["read","write","trap"]);
 {const[s,n,t,symbol]=f.blocks[0].params;const bound=f.op("u64","int.shl.checked",[f.c("u64",1),cast(f,"u64",t)]);f.jump("plane",[s,n,t,symbol,bound,f.c("usize",0)]);}
 {const[s,n,t,symbol,b,z]=f.block("plane",["readbuf","mutbuf","usize","usize","u64","usize"]);f.branch(f.cmp("lt",z,f.c("usize",2)),"row",[s,n,t,symbol,b,z,f.c("usize",0)],"ok",[]);}
 {const[s,n,t,symbol,b,z,fl]=f.block("row",["readbuf","mutbuf","usize","usize","u64","usize","usize"]);f.branch(f.cmp("lt",fl,t),"cell",[s,n,t,symbol,b,z,fl,f.c("usize",0)],"plane_next",[s,n,t,symbol,b,z]);}
 {const[s,n,t,symbol,b,z,fl,c]=f.block("cell",["readbuf","mutbuf","usize","usize","u64","usize","usize","usize"]);f.branch(f.cmp("le",c,t),"item",[s,n,t,symbol,b,z,fl,c],"row_next",[s,n,t,symbol,b,z,fl]);}
 {const[s,n,t,symbol,b,z,fl,c]=f.block("item",["readbuf","mutbuf","usize","usize","u64","usize","usize","usize"]);const value=f.op("u64","buffer.load.u64.le",[s,offset(f,z,fl,c)]);const deltaf=f.op("usize","select",[f.cmp("eq",z,f.c("usize",0)),f.c("usize",0),f.c("usize",1)]);const deltac=f.op("usize","select",[f.cmp("eq",symbol,f.c("usize",0)),f.c("usize",1),f.c("usize",0)]);const code=f.call("u32","pc_add_output",[n,f.c("usize",0),f.op("usize","int.add.checked",[fl,deltaf]),f.op("usize","int.add.checked",[c,deltac]),value,b]);f.branch(f.cmp("eq",code,f.c("u32",0)),"second",[s,n,t,symbol,b,z,fl,c,value],"error15",[]);}
 {const[s,n,t,symbol,b,z,fl,c,value]=f.block("second",["readbuf","mutbuf","usize","usize","u64","usize","usize","usize","u64"]);const deltaf=f.op("usize","select",[f.cmp("eq",z,f.c("usize",1)),f.c("usize",0),f.c("usize",1)]);const deltac=f.op("usize","select",[f.cmp("eq",symbol,f.c("usize",1)),f.c("usize",1),f.c("usize",0)]);const code=f.call("u32","pc_add_output",[n,f.c("usize",1),f.op("usize","int.add.checked",[fl,deltaf]),f.op("usize","int.add.checked",[c,deltac]),value,b]);f.branch(f.cmp("eq",code,f.c("u32",0)),"cell_next",[s,n,t,symbol,b,z,fl,c],"error15",[]);}
 {const[s,n,t,symbol,b,z,fl,c]=f.block("cell_next",["readbuf","mutbuf","usize","usize","u64","usize","usize","usize"]);f.jump("cell",[s,n,t,symbol,b,z,fl,addi(f,c,1)]);}
 {const[s,n,t,symbol,b,z,fl]=f.block("row_next",["readbuf","mutbuf","usize","usize","u64","usize","usize"]);f.jump("row",[s,n,t,symbol,b,z,addi(f,fl,1)]);}
 {const[s,n,t,symbol,b,z]=f.block("plane_next",["readbuf","mutbuf","usize","usize","u64","usize"]);f.jump("plane",[s,n,t,symbol,b,addi(f,z,1)]);}
 f.block("ok");f.ret(f.c("u32",0));f.error("error15",15);add(f);
}


{
 const f=new Fn("pred_count_step_v1",["readbuf","readbuf","mutbuf"],["read","write","trap"]);
 {const[s,o,n]=f.blocks[0].params;const ok=checkAnd(f,[[s,66688],[o,32],[n,66688]].map(([v,len])=>f.cmp("eq",f.op("usize","buffer.len",[v]),f.c("usize",len))));f.branch(ok,"headers",[s,o,n],"error10",[]);}
 {const[s,o,n]=f.block("headers",["readbuf","readbuf","mutbuf"]);const checks=[];for(const[at,value]of[[0,wordMagic("PCT1")],[4,1],[8,1],[16,66560],[20,64],[24,2],[28,64]])checks.push(f.cmp("eq",load32(f,s,at),f.c("u32",value)));for(const[at,value]of[[0,wordMagic("PCE1")],[4,1],[20,0],[24,0],[28,0]])checks.push(f.cmp("eq",load32(f,o,at),f.c("u32",value)));const t=cast(f,"usize",load32(f,s,12));const symbol=cast(f,"usize",load32(f,o,12));f.branch(checkAnd(f,checks),"domain",[s,o,n,t,symbol],"error10",[]);}
 {const[s,o,n,t,symbol]=f.block("domain",["readbuf","readbuf","mutbuf","usize","usize"]);const expected=cast(f,"usize",load32(f,o,8));const ok=checkAnd(f,[f.cmp("le",t,f.c("usize",63)),f.cmp("le",symbol,f.c("usize",1)),f.cmp("eq",t,expected)]);f.branch(ok,"cursor",[s,o,n,t,symbol],"error11",[]);}
 {const[s,o,n,t,symbol]=f.block("cursor",["readbuf","readbuf","mutbuf","usize","usize"]);const nt=addi(f,t,1);const expected=cast(f,"usize",load32(f,o,16));f.branch(f.cmp("eq",nt,expected),"prefix",[s,n,t,symbol,nt],"error11",[]);}
 {const[s,n,t,symbol,nt]=f.block("prefix",["readbuf","mutbuf","usize","usize","usize"]);const code=f.call("u32","pc_validate_prefix",[s,t]);f.branch(f.cmp("eq",code,f.c("u32",0)),"counts",[s,n,t,symbol,nt],"error11",[]);}
 {const[s,n,t,symbol,nt]=f.block("counts",["readbuf","mutbuf","usize","usize","usize"]);const code=f.call("u32","pc_validate_counts_ro",[s,t]);f.branch(f.cmp("eq",code,f.c("u32",0)),"begin",[s,n,t,symbol,nt],"error11",[]);}
 {const[s,n,t,symbol,nt]=f.block("begin",["readbuf","mutbuf","usize","usize","usize"]);
  store32(f,n,8,f.c("u32",0));
  f.op(null,"buffer.fill_range",[n,f.c("usize",0),f.c("usize",66688),f.c("u8",0)]);
  f.op(null,"buffer.copy_range",[n,s,f.c("usize",0),f.c("usize",0),f.c("usize",8)]);
  f.op(null,"buffer.copy_range",[n,s,f.c("usize",12),f.c("usize",12),f.c("usize",116)]);
  store32(f,n,12,cast(f,"u32",nt));
  f.op(null,"buffer.store",[n,addi(f,t,64),cast(f,"u8",symbol)]);
  f.branch(f.cmp("eq",t,f.c("usize",0)),"first",[n,symbol,nt],"later",[s,n,t,symbol,nt]);
 }
 {const[n,symbol,nt]=f.block("first",["mutbuf","usize","usize"]);const code=f.call("u32","pc_seed_first",[n,symbol]);f.branch(f.cmp("eq",code,f.c("u32",0)),"verify",[n,nt],"error15",[]);}
 {const[s,n,t,symbol,nt]=f.block("later",["readbuf","mutbuf","usize","usize","usize"]);const code=f.call("u32","pc_transition",[s,n,t,symbol]);f.branch(f.cmp("eq",code,f.c("u32",0)),"verify",[n,nt],"error15",[]);}
 {const[n,nt]=f.block("verify",["mutbuf","usize"]);const code=f.call("u32","pc_validate_counts_rw",[n,nt]);f.branch(f.cmp("eq",code,f.c("u32",0)),"commit",[n],"error15",[]);}
 {const[n]=f.block("commit",["mutbuf"]);store32(f,n,8,f.c("u32",1));f.ret(f.c("u32",0));}
 f.error("error10",10);f.error("error11",11);f.error("error15",15);add(f);
}


let structuralChecks=0;const demand=(v,m)=>{structuralChecks++;if(!v)throw Error(m);};
const signatures=new Map(fns.map(f=>[f.name,f]));demand(signatures.size===fns.length,"function names");
const integers=new Set(["u8","u32","u64","usize"]);
const used=new Set();
for(const fn of fns){
 const blocks=new Map(fn.blocks.map(b=>[b.name,b]));demand(blocks.size===fn.blocks.length,"block names");
 const edge=(target,args)=>{const b=blocks.get(target);demand(!!b,"missing target");demand(b.params.length===args.length,"edge arity");demand(b.params.every((p,i)=>p.type===args[i].type),"edge types");};
 for(const b of fn.blocks){
  demand(b.terminated,"terminator");
  for(const x of b.instructions){
   used.add(x.op);const a=x.args.map(v=>v.type),r=x.out?.type;
   if(x.op==="call"){const callee=signatures.get(x.attrs.function);demand(!!callee,"callee");demand(callee.types.join()===a.join(),"call types");demand(callee.returns===r,"call return");demand(callee.effects.every(e=>fn.effects.includes(e)),"callee effect");}
   else if(x.op==="const"){demand(a.length===0&&Number.isSafeInteger(x.attrs.value)&&x.attrs.value>=0,"constant");}
   else if(x.op==="int.cast"){demand(a.length===1&&integers.has(a[0])&&integers.has(r)&&["checked","wrap"].includes(x.attrs.mode),"cast");}
   else if(x.op.startsWith("int.")||x.op.startsWith("bit.")){demand(a.length===2&&a[0]===a[1]&&a[0]===r&&integers.has(r),"integer operation");}
   else if(x.op.startsWith("compare.")){demand(a.length===2&&a[0]===a[1]&&r==="bool","compare");}
   else if(x.op.startsWith("bool.")){demand(a.length===2&&a.every(t=>t==="bool")&&r==="bool","bool");}
   else if(x.op==="select"){demand(a.length===3&&a[0]==="bool"&&a[1]===a[2]&&r===a[1],"select");}
   else if(x.op==="buffer.len"){demand(a.length===1&&["readbuf","mutbuf"].includes(a[0])&&r==="usize","len");}
   else if(x.op==="buffer.load"||x.op==="buffer.load.u64.le"){demand(a.length===2&&["readbuf","mutbuf"].includes(a[0])&&a[1]==="usize"&&r===(x.op==="buffer.load"?"u8":"u64"),"load");}
   else if(x.op==="buffer.store"||x.op==="buffer.store.u64.le"){demand(a.join()===(x.op==="buffer.store"?"mutbuf,usize,u8":"mutbuf,usize,u64")&&!x.out,"store");}
   else if(x.op==="buffer.fill_range"){demand(a.join()==="mutbuf,usize,usize,u8"&&!x.out,"fill");}
   else if(x.op==="buffer.copy_range"){demand(a.join()==="mutbuf,readbuf,usize,usize,usize"&&!x.out,"copy");}
   else throw Error("unreviewed opcode "+x.op);
  }
  const t=b.terminator;if(t.op==="jump")edge(t.target,t.args);else if(t.op==="branch"){edge(t.yes,t.yargs);edge(t.no,t.nargs);}else demand(t.op==="ret"&&t.values[0].type===fn.returns,"ret");
 }
}
const assembly="hia-asm.v1 hepta.hia.program.v9 pred_observation_counts_v1\n"+fns.map(f=>f.source).join("");
const stats={schema:"source-materialization-static.v1",official_hia_validation:false,numerical_cases_executed:0,compilations:0,core_vm_cases:0,native_calls:0,functions:fns.length,blocks:fns.reduce((n,f)=>n+f.blocks.length,0),instructions:fns.reduce((n,f)=>n+f.blocks.reduce((m,b)=>m+b.instructions.length,0),0),structural_checks:structuralChecks,opcodes:[...used].sort(),function_summaries:fns.map(f=>({name:f.name,params:f.types,returns:f.returns,effects:f.effects,blocks:f.blocks.length,instructions:f.blocks.reduce((n,b)=>n+b.instructions.length,0)}))};
return {assembly,stats,functions:fns};

}
