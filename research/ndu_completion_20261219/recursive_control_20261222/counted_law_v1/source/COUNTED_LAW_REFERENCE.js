"use strict";
function runCountedLawReference(plan, frozenCoreSource) {
 const out={schema:"hepta.counted-law-riccati-result.v1",complete:false,rows:[],profiles:[],first_error:null,scope:plan.scope};
 const work={assertions:0,attempts:0,accepted:0,rejected:0,atoms_processed:0,max_aggregate_bits:0,rational_operations:0,max_reference_bits:0};
 const Q=1n<<32n,S=1n<<48n,ED=1n<<38n,cache=new Map(),core=Function(frozenCoreSource)().createProductionRiccatiReference();
 const ck=(v,s)=>{work.assertions++;if(!v)throw Error(s);};
 const reject=kind=>{const e=Error(kind);e.kind=kind;throw e;};
 const word=x=>String(x),pack=x=>x.map(word),ceil=(n,d)=>n/d+(n%d===0n?0n:1n);
 function rat(n,d=1n){if(++work.rational_operations>plan.caps.reference_rational_operations)throw Error("reference operation cap");if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}for(const x of [n,d]){const b=(x<0n?-x:x).toString(2).length;work.max_reference_bits=Math.max(work.max_reference_bits,b);if(b>plan.caps.integer_bits)throw Error("reference bit cap");}let a=n<0n?-n:n,b=d;while(b){[a,b]=[b,a%b];}return [n/a,d/a];}
 const R=(n,d=1n)=>rat(n,d),A=(a,b)=>rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),N=a=>[-a[0],a[1]],SUB=(a,b)=>A(a,N(b)),MUL=(a,b)=>rat(a[0]*b[0],a[1]*b[1]),DIV=(a,b)=>rat(a[0]*b[1],a[1]*b[0]),CMP=(a,b)=>a[0]*b[1]-b[0]*a[1];
 const flow=(e,y)=>DIV(MUL(MUL(R(4n),e),y),A(R(4n),MUL(SUB(R(1n),e),y)));
 function preciseExp(u){
  const x=R(u,ED);let term=R(1n),sum=R(1n);
  for(let k=1n;k<=96n;k++){term=DIV(MUL(term,x),R(k));sum=A(sum,term);}
  const tail=DIV(DIV(MUL(term,x),R(97n)),SUB(R(1n),DIV(x,R(98n))));
  return [sum,A(sum,tail)];
 }
 function getProfile(profile){
  if(cache.has(profile.id))return cache.get(profile.id);
  const exponential=core.exponential(profile.P,profile.duration),precise=preciseExp(BigInt(exponential.U));
  ck(CMP(R(BigInt(exponential.E[0]),S),precise[0])<=0n&&CMP(precise[1],R(BigInt(exponential.E[1]),S))<=0n,"independent precise exponent inside original Q48 enclosure");
  const joined={...profile,exponential,precise_exp:precise.map(pack)};cache.set(profile.id,{exponential,precise});out.profiles.push(joined);
  return cache.get(profile.id);
 }
 function evaluate(c){
  const p=plan.profiles.find(p=>p.id===c.profile);if(!p)reject("profile");
  if(c.children.length<1||c.children.length>plan.caps.atoms)reject("shape");
  if(!Number.isSafeInteger(p.clock)||!Number.isSafeInteger(p.deadline)||!Number.isSafeInteger(p.duration)||p.clock<0||p.duration<0||p.duration>9||p.deadline>11||p.clock+p.duration>p.deadline)reject("clock");
  const cost=BigInt(p.cost),fee=BigInt(p.fee),childCost=cost+fee,childClock=p.clock+p.duration;
  if(cost<0n||fee<0n||childCost>4n*Q)reject("cost");
  const ids=new Set(),evidence=new Set();let total=0n,a=0n,b=0n,point=true;
  for(const child of c.children){
   work.atoms_processed++;
   if(!child.atom||!child.evidence||ids.has(child.atom)||evidence.has(child.evidence))reject("identity");
   ids.add(child.atom);evidence.add(child.evidence);
   if(!Number.isSafeInteger(child.count)||child.count<1||child.count>plan.caps.count_per_atom)reject("mass");
   total+=BigInt(child.count);if(total>BigInt(plan.caps.mass))reject("mass");
   const lo=BigInt(child.value[0]),hi=BigInt(child.value[1]);
   if(lo< -4n*Q||lo>hi||hi>0n)reject("value");
   if(child.clock!==childClock)reject("clock");
   if(BigInt(child.cost)!==childCost)reject("cost");
   a+=BigInt(child.count)*lo;b+=BigInt(child.count)*hi;point=point&&lo===hi;
   for(const x of [a,b])work.max_aggregate_bits=Math.max(work.max_aggregate_bits,(x<0n?-x:x).toString(2).length);
  }
  ck(total>=1n&&a>=-4n*Q*total&&a<=b&&b<=0n,"exact aggregate bound");
  const lo=-ceil(-a,total),hi=-((-b)/total),extra=total*(hi-lo)-(b-a);
  ck(lo>=-4n*Q&&lo<=hi&&hi<=0n&&extra>=0n&&extra<2n*total,"outward mean interval and exact extra");
  const {exponential,precise}=getProfile(p),receipt=core.meanFlow(exponential,[["1",word(lo),word(hi)]]),v=receipt.value.map(BigInt);
  const truth=[flow(precise[1],R(a,total*Q)),flow(precise[0],R(b,total*Q))];
  ck(CMP(R(v[0],Q),truth[0])<=0n&&CMP(truth[1],R(v[1],Q))<=0n,"full counted mean independent Riccati inclusion");
  const kappa=R(BigInt(exponential.E[1]),S),delta=R(BigInt(exponential.E[1])-BigInt(exponential.E[0]),S),width=R(b-a,total*Q),dm=R(extra,total*Q);
  const beta=A(A(delta,MUL(kappa,dm)),R(2n,Q)),budget=A(MUL(kappa,width),beta);
  ck(CMP(R(v[1]-v[0],Q),budget)<=0n,"counted width budget");
  if(point)ck(hi-lo<=1n&&v[1]-v[0]<=4n,"point children at most four raw ticks");
  for(const n of receipt.numerator)ck(BigInt(n)<(1n<<118n),"reused numerator below 2^118");
  for(const d of receipt.denominator)ck(BigInt(d)>0n&&BigInt(d)<(1n<<84n),"reused denominator below 2^84");
  let oldComparison=null;
  if(total<=64n&&c.children.length<=32){
   oldComparison=core.meanFlow(exponential,c.children.map(x=>[String(x.count),x.value[0],x.value[1]]));
   ck(v[0]<=BigInt(oldComparison.value[0])&&BigInt(oldComparison.value[1])<=v[1],"contains original exact-mean outward interval");
  }
  return {name:c.name,status:"accepted",profile:c.profile,atoms:c.children.length,mass:word(total),weighted_raw_numerators:pack([a,b]),mean_interval_raw:pack([lo,hi]),mean_extra_raw_numerator:word(extra),point_children:point,value:receipt.value,raw_width:word(v[1]-v[0]),numeric_beta_upper:pack(beta),width_budget:pack(budget),precise_reference_interval:truth.map(pack),pure_flow_receipt:receipt,original_mass64_comparison:oldComparison,projected_child_clock:childClock,projected_child_cost:word(childCost),probability_compression_error:"0",profile_registered:false,world_masks_synthesized:false};
 }
 try{
  ck(plan.schema==="hepta.counted-law-riccati-plan.v1"&&plan.cases.length===18&&plan.profiles.length===4,"frozen finite workload");
  for(const c of plan.cases){
   work.attempts++;ck(work.attempts<=plan.caps.cases,"case cap");
   const before=core.snapshot();let row;
   try{row=evaluate(c);work.accepted++;}
   catch(e){if(!e.kind)throw e;row={name:c.name,status:e.kind,profile:c.profile,physical_actions:0};work.rejected++;ck(core.snapshot().mean_calls===before.mean_calls,"rejected request does not call flow");}
   out.rows.push(row);ck(row.status===c.expected,"declared scenario "+c.name);
  }
  ck(work.accepted===9&&work.rejected===9,"fixed acceptance counts");
  const a=out.rows.find(x=>x.name==="left_fixed_point"),b=out.rows.find(x=>x.name==="right_fixed_point");
  ck(a.value[0]===word(-4n*Q)&&a.value[1]===word(-4n*Q)&&b.value[0]==="0"&&b.value[1]==="0","true fixed points exact");
  const zero=out.rows.find(x=>x.name==="zero_clock_thirds");
  ck(zero.value[0]===word(-ceil(Q,3n))&&zero.value[1]===word(-(Q/3n)),"zero-time weighted thirds");
  ck(out.rows.find(x=>x.name==="sixty_five_no_compression").mass==="65"&&out.rows.find(x=>x.name==="full_support_cap").atoms===1024,"large laws actually processed");
  out.complete=true;
 }catch(e){out.first_error={name:e.name,message:String(e.message),completed_rows:out.rows.length,core_prefix:core.failurePrefix()};}
 out.actual_work=work;out.reused_core_work=core.snapshot();return out;
}
return {runCountedLawReference};
