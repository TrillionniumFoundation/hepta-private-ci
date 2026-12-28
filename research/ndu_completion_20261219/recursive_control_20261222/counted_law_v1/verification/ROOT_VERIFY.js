"use strict";
function reviewCountedLaw(h, source, actual, originalCoreSource) {
 const out={schema:"hepta.counted-law-root-review.v1",passed:false,checks:0,profiles:0,accepted:0,rejected:0,first_error:null,original_reference_reexecuted:false,new_H:0,new_Rust:0,new_model:0};
 const ck=(v,s)=>{out.checks++;if(!v)throw Error(s);};
 const equal=(a,b,s)=>ck(JSON.stringify(a)===JSON.stringify(b),s);
 const map=b=>{const m={};for(const p of b.payloads){ck(m[p.name]===undefined&&p.encoding==="utf-8","unique UTF8 member");const bytes=h.utf8(p.content);ck(bytes.length===p.bytes&&h.sha256(bytes)===p.sha256,"member pin "+p.name);m[p.name]=p.content;}return m;};
 const Q=1n<<32n,S=1n<<48n,ED=1n<<38n;
 function rat(n,d=1n){if(d===0n)throw Error("zero rational denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){[a,b]=[b,a%b];}return [n/a,d/a];}
 const R=x=>rat(BigInt(x[0]),BigInt(x[1])),add=(a,b)=>rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>rat(a[0]*b[0],a[1]*b[1]),div=(a,b)=>rat(a[0]*b[1],a[1]*b[0]),cmp=(a,b)=>a[0]*b[1]-b[0]*a[1],eq=(a,b,s)=>ck(cmp(a,b)===0n,s);
 const floor=a=>a[0]/a[1]-(a[0]<0n&&a[0]%a[1]!==0n?1n:0n),ceil=a=>-floor(neg(a));
 const F=(e,y)=>sub(div(mul(rat(4n),add(y,rat(4n))),add(rat(4n),mul(sub(rat(1n),e),y))),rat(4n));
 function exp128(x){
  const fac=[1n];for(let k=1;k<=129;k++)fac.push(fac[k-1]*BigInt(k));
  let polynomial=rat(1n,fac[128]);for(let k=127;k>=0;k--)polynomial=add(mul(polynomial,x),rat(1n,fac[k]));
  const tail=div(rat(x[0]**129n,x[1]**129n*fac[129]),sub(rat(1n),div(x,rat(130n))));
  return [polynomial,add(polynomial,tail)];
 }
 try {
  const sm=map(source),am=map(actual);for(const [n,c]of Object.entries(sm))ck(am[n]===c,"unchanged source "+n);
  ck(sm["provenance/Q48_RICCATI_REFERENCE.js"]===originalCoreSource,"old pure core exact source");
  ck(source.actual===null&&actual.actual.complete&&actual.actual.entry_attempts===1,"source before sole original entry");
  const p=JSON.parse(sm["FIXED_PLAN.json"]),r=JSON.parse(am["actual/RESULT.json"]),ex=JSON.parse(am["actual/EXECUTION.json"]);
  ck(r.complete&&r.first_error===null&&ex.complete&&ex.entry_attempts===1,"reference complete once");
  ck(ex.result.bytes===h.utf8(am["actual/RESULT.json"]).length&&ex.result.sha256===h.sha256(h.utf8(am["actual/RESULT.json"])),"result execution pin");
  ck(p.cases.length===18&&r.rows.length===18&&p.profiles.length===4&&r.profiles.length===4,"frozen profile and case counts");
  const profiles=new Map();
  for(const a of r.profiles){
   const frozen=p.profiles.find(v=>v.id===a.id);for(const k of Object.keys(frozen))equal(a[k],frozen[k],"profile input "+k);
   const U=(4n*Q-BigInt(a.P[0])-BigInt(a.P[1]))*BigInt(a.duration),e=a.exponential,coarse=e.E.map(BigInt);
   ck(e.U===String(U)&&U>=0n&&U<=54n*Q,"Q38 exponent input");
   let lo=S,hi=S,lt=S,ht=S;
   for(let k=1;k<=40&&U!==0n;k++){
    const d=BigInt(k)*ED;lt=lt*U/d;ht=ceil(rat(ht*U,d));lo+=lt;hi+=ht;
    equal(e.terms[k-1],{k,lo:String(lt),hi:String(ht),sum_lo:String(lo),sum_hi:String(hi)},"all original Q48 term words");
   }
   const tail=U===0n?0n:ceil(rat(ht*U*42n,41n*(42n*ED-U)));hi+=tail;
   equal(coarse.map(String),[String(lo),String(hi)],"Q48 exp endpoints");ck(e.tail===String(tail),"Q48 tail word");
   const tight=exp128(rat(U,ED)),recorded=a.precise_exp.map(R);
   ck(cmp(rat(lo,S),tight[0])<=0n&&cmp(tight[1],rat(hi,S))<=0n,"independent 128 exponent enclosure");
   ck(cmp(recorded[0],tight[0])<=0n&&cmp(tight[1],recorded[1])<=0n,"128 is within original 96");
   profiles.set(a.id,{a,coarse,tight});out.profiles++;
  }
  for(let i=0;i<p.cases.length;i++){
   const c=p.cases[i],row=r.rows[i],profile=p.profiles.find(v=>v.id===c.profile);
   ck(row.name===c.name&&row.profile===c.profile&&row.status===c.expected,"case identity and expected status");
   let error=null,mass=0n,A=0n,B=0n;const ids=new Set(),evidence=new Set();
   if(c.children.length===0||c.children.length>1024)error="shape";
   if(!error)for(const child of c.children){
    if(!child.atom||!child.evidence||ids.has(child.atom)||evidence.has(child.evidence)){error="identity";break;}ids.add(child.atom);evidence.add(child.evidence);
    if(child.count<1||child.count>16384){error="mass";break;}mass+=BigInt(child.count);if(mass>16384n){error="mass";break;}
    const lo=BigInt(child.value[0]),hi=BigInt(child.value[1]);if(lo< -4n*Q||lo>hi||hi>0n){error="value";break;}
    if(child.clock!==profile.clock+profile.duration){error="clock";break;}
    if(BigInt(child.cost)!==BigInt(profile.cost)+BigInt(profile.fee)){error="cost";break;}
    A+=BigInt(child.count)*lo;B+=BigInt(child.count)*hi;
   }
   if(error){ck(row.status===error&&row.physical_actions===0,"independent negative admission");out.rejected++;continue;}
   out.accepted++;ck(row.status==="accepted"&&row.mass===String(mass)&&row.atoms===c.children.length,"exact original mass and support");
   equal(row.weighted_raw_numerators,[String(A),String(B)],"exact weighted sums");
   const lower=floor(rat(A,mass)),upper=ceil(rat(B,mass)),extra=mass*(upper-lower)-(B-A);
   equal(row.mean_interval_raw,[String(lower),String(upper)],"independent signed floor and ceil");ck(row.mean_extra_raw_numerator===String(extra)&&extra>=0n&&extra<2n*mass,"exact mean error numerator");
   const {coarse,tight}=profiles.get(c.profile),v=row.value.map(BigInt),truth=[F(tight[1],rat(A,mass*Q)),F(tight[0],rat(B,mass*Q))];
   const lowerFlow=F(rat(coarse[1],S),rat(lower,Q)),upperFlow=F(rat(coarse[0],S),rat(upper,Q));
   equal(row.value,[String(floor(mul(lowerFlow,rat(Q)))),String(ceil(mul(upperFlow,rat(Q))))],"independent Mobius endpoint words");
   ck(cmp(rat(v[0],Q),truth[0])<=0n&&cmp(truth[1],rat(v[1],Q))<=0n,"true counted conditional mean enclosed");
   const originalOracle=row.precise_reference_interval.map(R);ck(cmp(originalOracle[0],truth[0])<=0n&&cmp(truth[1],originalOracle[1])<=0n,"128 reference lies inside recorded 96 oracle");
   const kappa=rat(coarse[1],S),beta=add(add(rat(coarse[1]-coarse[0],S),mul(kappa,rat(extra,mass*Q))),rat(2n,Q)),budget=add(mul(kappa,rat(B-A,mass*Q)),beta);
   eq(R(row.numeric_beta_upper),beta,"full numerical defect");eq(R(row.width_budget),budget,"full inherited-width budget");
   ck(cmp(rat(v[1]-v[0],Q),budget)<=0n&&row.raw_width===String(v[1]-v[0]),"actual raw width");
   const point=c.children.every(child=>child.value[0]===child.value[1]);ck(row.point_children===point,"point classification");if(point)ck(v[1]-v[0]<=4n,"single-service four tick bound");
   const numeric=row.pure_flow_receipt;ck(numeric.M==="1","pure mean intermediate only");equal(numeric.children,[["1",String(lower),String(upper)]],"mean intermediate input");
   for(const n of numeric.numerator)ck(BigInt(n)<1n<<118n,"new numeric numerator bound");
   for(const d of numeric.denominator)ck(BigInt(d)>0n&&BigInt(d)<1n<<84n,"new numeric denominator bound");
   ck(row.probability_compression_error==="0"&&row.profile_registered===false&&row.world_masks_synthesized===false,"separate counted profile");
   if(row.original_mass64_comparison!==null){
    ck(mass<=64n,"legacy comparison mass scope");
    const prior=row.original_mass64_comparison,vl=floor(mul(F(rat(coarse[1],S),rat(A,mass*Q)),rat(Q))),vu=ceil(mul(F(rat(coarse[0],S),rat(B,mass*Q)),rat(Q)));
    equal(prior.value,[String(vl),String(vu)],"legacy exact-mean comparison recomputed");ck(v[0]<=vl&&vu<=v[1],"new interval contains old interval");
   }
  }
  ck(out.accepted===9&&out.rejected===9&&out.profiles===4,"all fixed scenarios verified");
  ck(r.actual_work.attempts===18&&r.actual_work.accepted===9&&r.actual_work.rejected===9,"original case counters");
  ck(r.reused_core_work.exp_calls===4&&r.reused_core_work.term_steps===120&&r.reused_core_work.mean_calls===12&&r.reused_core_work.first_error===null,"exact reused math core calls");
  ck(r.scope.original_reference_entry_calls===0&&r.scope.old_math_factory_reused_for_new_fixed_inputs===true,"old entry not reexecuted");
  out.passed=true;
 }catch(e){out.first_error={name:e.name,message:String(e.message)};}
 return out;
}
return {reviewCountedLaw};
