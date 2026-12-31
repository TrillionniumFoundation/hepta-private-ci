function verify(rows,spec,owner){
 let count=0,laws=0,refusals=0,stops=0,syms=0;
 const ck=(x,s)=>{count++;if(!x)throw Error(s);};
 const gcd=(a,b)=>{a=a<0n?-a:a;while(b){const c=a%b;a=b;b=c;}return a;};
 const Q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);const g=gcd(n,d);return[n/g,d/g];};
 const R=x=>Q(x.numerator,x.denominator),P=x=>({numerator:String(x[0]),denominator:String(x[1])});
 const A=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),M=(a,b)=>Q(a[0]*b[0],a[1]*b[1]);
 const S=(a,b)=>A(a,[-b[0],b[1]]),D=(a,b)=>Q(a[0]*b[1],a[1]*b[0]),O=Q(1),Z=Q(0);
 const C=x=>Array.isArray(x)?x.map(C):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,C(x[k])])):x;
 const eq=(a,b)=>JSON.stringify(C(a))===JSON.stringify(C(b));
 const sum=x=>x.reduce(A,Z),comp=x=>S(O,x);
 const U=x=>Array.isArray(x)?x.map(U):x&&typeof x==="object"?x.q?P(Q(...x.q)):Object.fromEntries(Object.entries(x).map(([k,v])=>[k,U(v)])):x;
 const masks=[[0,0],[1,0],[0,1],[1,1]];
 function law(g,state,x,saved){
  const rates=[[g[1],g[2]],[g[3],g[4]]],w=[g[0],comp(g[0])],active=[state[0]<2,state[1]<2];
  const raw=masks.map(mask=>sum(rates.map((r,h)=>{const p=[active[0]?M(r[0],x):Z,active[1]?M(r[1],comp(x)):Z];return M(w[h],M(mask[0]?p[0]:comp(p[0]),mask[1]?p[1]:comp(p[1])));})));
  const legal=masks.map((m,k)=>m[0]+m[1]<=state[2]&&m.every((v,j)=>!v||active[j])?k:-1).filter(k=>k>=0);
  const z=sum(legal.map(k=>raw[k])),p=legal.map(k=>D(raw[k],z));
  ck(eq(saved.raw_probabilities,raw.map(P)),"raw direct Bernoulli product");
  ck(eq(saved.normalizer,P(z))&&eq(saved.probabilities,p.map(P)),"conditioned law");
  ck(eq(saved.legal_masks,legal.map(k=>masks[k])),"legal zero mass atoms retained");
  laws++;return{raw,z,p};
 }
 ck(rows.length===17&&rows.every((x,i)=>x.stream_index===i),"full original rows");
 ck(eq(rows.slice(1,-1).map(x=>x.id),spec.cases.map(x=>x.id)),"frozen case order");
 let innerS=0,innerC=0;
 for(let k=0;k<15;k++){
  const r=rows[k+1],a=r.input,e=a.expected,j=r.journal;
  ck(r.status==="PASS"&&r.first_error===null&&eq(a,U(spec.cases[k])),"case full input and success");
  innerS+=j.mask_law_calls_started;innerC+=j.mask_law_calls_completed;
  ck(["risk_calls","H_calls","model_calls","provider_calls","parameter_writes"].every(n=>j[n]===0),"zero scientific/model writes");
  if(e.kind==="REFUSAL"){refusals++;ck(r.result===null&&r.observed_refusal.type===e.class&&r.observed_refusal.message===e.message,"exact refusal");ck(j.mask_law_calls_started===e.inner_started&&j.mask_law_calls_completed===e.inner_completed,"exact failure prefix");continue;}
  if(e.kind==="DIRECT_STOP_REQUIRED"){stops++;ck(r.result.status===e.kind&&r.result.continue_values_evaluated===0,"STOP no continuation");continue;}
  const g=a.gate.map(R),x=R(a.x),box=a.box.map(v=>v.map(R)),v=r.result,base=law(g,a.state,x,v.base_law);
  ck(eq(base.raw.map(P),e.raw)&&eq(base.p.map(P),e.probabilities)&&eq(P(base.z),e.normalizer),"hand expectations");
  const cs=[];for(let b=0;b<32;b++){const bits=Array.from({length:5},(_,i)=>(b>>(4-i))&1);if(bits.some((z,i)=>eq(P(box[i][0]),P(box[i][1]))&&z))continue;cs.push({bits,id:"G"+b.toString(2).padStart(5,"0"),gate:bits.map((z,i)=>box[i][z])});}
  ck(cs.length===e.corner_count&&j.corners.length===cs.length&&eq(v.corner_ids,cs.map(c=>c.id)),"complete independent corners");
  const raw=masks.map(()=>Z),cond=base.p.map(()=>Z),ws=[],alphas=[];
  for(let i=0;i<cs.length;i++){
   const c=cs[i],s=j.corners[i];ck(s.id===c.id&&eq(s.gate,c.gate.map(P))&&eq(s.bits,c.bits),"corner identity");
   const l=law(c.gate,a.state,x,s.law);
   const w=c.bits.reduce((t,b,i)=>{if(eq(P(box[i][0]),P(box[i][1])))return t;const p=D(S(g[i],box[i][0]),S(box[i][1],box[i][0]));return M(t,b?p:comp(p));},O),alpha=D(M(w,l.z),base.z);
   ck(eq(P(w),s.raw_mixture_weight)&&eq(P(alpha),s.conditional_mixture_weight),"correct conditional reweight");
   ws.push(w);alphas.push(alpha);raw.forEach((_,i)=>raw[i]=A(raw[i],M(w,l.raw[i])));cond.forEach((_,i)=>cond[i]=A(cond[i],M(alpha,l.p[i])));
  }
  ck(eq(P(sum(ws)),P(O))&&eq(P(sum(alphas)),P(O)),"both weights normalized");
  ck(eq(v.raw_weights,ws.map(P))&&eq(v.conditional_weights,alphas.map(P)),"saved complete weights");
  ck(eq(raw.map(P),v.raw_reconstructed)&&eq(raw.map(P),base.raw.map(P)),"raw decomposition identity");
  ck(eq(cond.map(P),v.conditional_reconstructed)&&eq(cond.map(P),base.p.map(P)),"conditioned decomposition identity");
  if(r.symmetry_result){syms++;const sr=r.symmetry_result,lookup=new Map(cs.map(c=>[JSON.stringify(c.gate.map(P)),c.id])),reps=new Set();
   for(let i=0;i<cs.length;i++){const c=cs[i],[w,a,b,d,e]=c.gate,partner=lookup.get(JSON.stringify([comp(w),d,e,a,b].map(P))),representative=[c.id,partner].sort()[0];ck(!!partner&&eq(sr.rows[i],{id:c.id,partner,representative}),"symbolic label involution");reps.add(representative);}
   ck(sr.rows.length===cs.length&&sr.class_count===reps.size&&sr.class_count===e.symmetry_classes,"all exact symmetry classes");
  }else ck(r.symmetry_observed_refusal?.type==="GateBoxRefusal"&&r.symmetry_journal.status==="FAILED_OR_REFUSED","retained asymmetric refusal");
 }
 const s=rows.at(-1);
 ck(laws===163&&refusals===5&&stops===2&&syms===7&&innerS===166&&innerC===165,"complete original actual work");
 ck(s.worker_predicates===4544&&s.reference_work.direct_product_calls===652&&s.cases_completed===15,"actual worker counts");
 ck(s.fixed_weight_full_rate_fixed_points===4&&s.fixed_weight_full_rate_pair_orbits===6,"fixed-weight four plus six");
 ck(eq(s.source_before,s.source_after)&&eq(owner.source_before,owner.source_after)&&eq(owner.interpreter_before,owner.interpreter_after),"whole source identities unchanged");
 ck(owner.status==="PASS"&&owner.exit_code===0&&owner.child_launch_attempts===1&&owner.terminal_observed&&owner.worker_summary_accepted&&owner.streams_closed_after_terminal&&!owner.timed_out,"single terminal owner");
 ck(owner.first_error===null&&owner.cleanup_errors.length===0&&owner.retention_errors.length===0&&owner.source_integrity_errors.length===0,"no concealed owner failure");
 return{status:"ROOT_VERIFIED_GATE15_ACTUAL",root_checks:count,independently_reconstructed_laws:laws,worker_checks:4544,cases:15,scope:"exact declared-real gate law and symbolic classes; not H, model or shared-neural qualification"};
}
