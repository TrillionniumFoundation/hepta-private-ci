"use strict";
// Fixed finite algebra only. No I/O, model, RNG, exp/log, solver, or host program.
function runFiniteInformationExperiment() {
  const cap = {rational_operations:500000, integer_checks:5000000, integer_bits:4096};
  const work = {rational_operations:0, integer_checks:0, gcd_steps:0, max_integer_bits:0};
  const abs = n => n < 0n ? -n : n;
  const bits = n => abs(n).toString(2).length;
  function ck(n) {
    work.integer_checks++;
    if(work.integer_checks>cap.integer_checks || bits(n)>cap.integer_bits) throw Error("fixed_integer_cap");
    work.max_integer_bits=Math.max(work.max_integer_bits,bits(n)); return n;
  }
  function tick() { if(++work.rational_operations>cap.rational_operations) throw Error("fixed_operation_cap"); }
  function product(a,b) {
    if(bits(a)+bits(b)>cap.integer_bits) throw Error("product_reservation");
    return ck(a*b);
  }
  function plus(a,b) {
    if(Math.max(bits(a),bits(b))+1>cap.integer_bits) throw Error("addition_reservation");
    return ck(a+b);
  }
  function R(n,d=1n) {
    n=ck(BigInt(n)); d=ck(BigInt(d)); if(d===0n) throw Error("zero_denominator");
    if(d<0n){n=-n;d=-d;}
    let a=abs(n),b=d; while(b!==0n){if(++work.gcd_steps>5000000) throw Error("gcd_cap");[a,b]=[b,a%b];}
    return [ck(n/a),ck(d/a)];
  }
  const add=(a,b)=>{tick();return R(plus(product(a[0],b[1]),product(b[0],a[1])),product(a[1],b[1]));};
  const mul=(a,b)=>{tick();return R(product(a[0],b[0]),product(a[1],b[1]));};
  const neg=a=>R(-a[0],a[1]);
  const sub=(a,b)=>add(a,neg(b));
  const div=(a,b)=>{tick();if(b[0]===0n)throw Error("zero_denominator");return R(product(a[0],b[1]),product(a[1],b[0]));};
  const sum=a=>a.reduce(add,R(0));
  const dot=(a,b)=>{if(a.length!==b.length)throw Error("shape");return sum(a.map((v,i)=>mul(v,b[i])));};
  const eq=(a,b)=>a[0]===b[0]&&a[1]===b[1];
  const text=a=>a[0].toString()+"/"+a[1].toString();
  function need(v,name){if(!v)throw Error(name);}
  const same=(a,n,d=1)=>need(eq(a,R(n,d)),"exact_oracle");

  const counts={policy_prescriptions:0,latent_paths:0,filter_events:0,terminal_candidates:0,phi_prescriptions:0,phi_paths:0,comparisons:0};
  const limit={policy_prescriptions:1024,latent_paths:8192,filter_events:36,terminal_candidates:72,phi_prescriptions:4,phi_paths:18,comparisons:30000};
  const cmp=(a,b)=>{if(++counts.comparisons>limit.comparisons)throw Error("comparison_cap");const x=product(a[0],b[1]),y=product(b[0],a[1]);return x<y?-1:x>y?1:0;};
  const half=R(1,2), quarter=R(1,4), zero=R(0), one=R(1);
  const obs=[[[half,half],[half,half]],[[R(3,4),R(1,4)],[R(1,4),R(3,4)]]]; // [u][x][y]
  const multiplier=[[one,one],[R(2),half]],cost=[[one,one],[R(2),R(4)]],ct=[one,R(3)];
  const terminal=[[half,one],[one,half]]; // [a][x]
  const prefix=[{o:0,x:0,p:quarter,D:one},{o:0,x:1,p:quarter,D:quarter},{o:1,x:0,p:quarter,D:quarter},{o:1,x:1,p:quarter,D:one}];
  const rootAction=(mask,o)=>(mask>>o)&1;
  const leafAction=(mask,o,u,y)=>(mask>>(2+4*o+2*u+y))&1;
  const erased=mask=>rootAction(mask,0)===rootAction(mask,1)&&[0,1].every(u=>[0,1].every(y=>leafAction(mask,0,u,y)===leafAction(mask,1,u,y)));
  const table=[],profiles=[],filterAudit=[],phiTable=[];
  let stage="initialize",costCounterexample=null;
  function minimum(rows) {
    need(rows.length>0,"empty_legal_menu");
    let best=rows[0],ties=[best.id];
    for(const row of rows.slice(1)){const c=cmp(row.value,best.value);if(c<0){best=row;ties=[row.id];}else if(c===0)ties.push(row.id);}
    return {best,ties};
  }
  function initial(o) {
    const mass=sum(prefix.filter(a=>(o===null||a.o===o)).map(a=>a.p));
    const pi=[0,1].map(x=>div(sum(prefix.filter(a=>(o===null||a.o===o)&&a.x===x).map(a=>a.p)),mass));
    const sig=[0,1].map(x=>div(sum(prefix.filter(a=>(o===null||a.o===o)&&a.x===x).map(a=>mul(a.p,a.D))),mass));
    return {mass,pi,sig};
  }
  function filtered(profile,eraseO=false) {
    let rootValue=zero,rootNormalized=zero;const decisions=[];
    for(const o of (eraseO?[null]:[0,1])) {
      const {mass,pi,sig}=initial(o),d=sum(sig),rho=sig.map(x=>div(x,d)),xi=div(profile.lambda,d);
      const candidates=[];
      for(const u of [0,1]) {
        let W=mul(profile.lambda,dot(pi,cost[u])),w=mul(xi,dot(pi,cost[u]));
        const maxCost=[0,1].map(x=>add(cost[u][x],ct[x]));
        const legal=maxCost.every((v,x)=>eq(pi[x],zero)||cmp(v,profile.budget)<=0);
        const chosen=[];
        for(const y of [0,1]) {
          need(++counts.filter_events<=limit.filter_events,"filter_event_cap");
          const P=[0,1].map(x=>obs[u][x][y]),Q=P.map((v,x)=>mul(v,multiplier[u][x]));
          const ell=dot(pi,P),risk=dot(rho,Q);
          need(cmp(ell,zero)>0&&cmp(risk,zero)>0,"positive_branch");
          const pi1=pi.map((v,x)=>div(mul(v,P[x]),ell)),sig1=sig.map((v,x)=>div(mul(v,Q[x]),ell));
          const d1=sum(sig1),rho1=sig1.map(v=>div(v,d1)),xi1=div(mul(xi,ell),risk);
          need(eq(d1,div(mul(d,risk),ell))&&eq(xi1,div(profile.lambda,d1)),"filter_normalization");
          const physicalTerminal=dot(pi1,ct),aRows=[];
          for(const a of [0,1]){
            need(++counts.terminal_candidates<=limit.terminal_candidates,"terminal_cap");
            const z=add(dot(sig1,terminal[a]),mul(profile.lambda,physicalTerminal));
            const zNormalized=add(dot(rho1,terminal[a]),mul(xi1,physicalTerminal));
            need(eq(z,mul(d1,zNormalized)),"terminal_scaling");
            aRows.push({id:a,value:z,normalized:zNormalized});
          }
          const best=minimum(aRows).best;
          W=add(W,mul(ell,best.value));w=add(w,mul(risk,best.normalized));chosen.push(best.id);
          filterAudit.push([profile.name,eraseO?"erased":"full",o,u,y,text(ell),text(risk),text(d1),text(xi1),best.id,text(best.value)]);
        }
        need(eq(W,mul(d,w)),"full_normalization");
        candidates.push({id:u,value:W,normalized:mul(d,w),legal,chosen,max_cost:maxCost.map(text)});
      }
      const best=minimum(candidates.filter(x=>x.legal)).best;
      rootValue=add(rootValue,mul(mass,best.value));rootNormalized=add(rootNormalized,mul(mass,best.normalized));
      decisions.push({o,u:best.id,terminal_actions:best.chosen,all_actions:candidates.map(v=>({u:v.id,legal:v.legal,value:text(v.value),max_cost:v.max_cost}))});
    }
    need(eq(rootValue,rootNormalized),"root_normalization");
    return {value:rootValue,normalized:rootNormalized,decisions};
  }
  try {
    stage="direct_entropic_full_policy_table";
    for(let mask=0;mask<1024;mask++){
      need(++counts.policy_prescriptions<=limit.policy_prescriptions,"policy_cap");
      let M=zero,C=zero,maxCost=zero;
      for(const atom of prefix)for(const y of [0,1]){
        need(++counts.latent_paths<=limit.latent_paths,"latent_path_cap");
        const u=rootAction(mask,atom.o),a=leafAction(mask,atom.o,u,y),p=mul(atom.p,obs[u][atom.x][y]);
        const z=mul(mul(atom.D,multiplier[u][atom.x]),terminal[a][atom.x]),c=add(cost[u][atom.x],ct[atom.x]);
        M=add(M,mul(p,z));C=add(C,mul(p,c));if(cmp(c,maxCost)>0)maxCost=c;
      }
      table.push({id:mask,M,C,maxCost,erased:erased(mask)});
    }
    const fixedProfiles=[
      {name:"entropic_unpriced_budget7",lambda:zero,budget:R(7),best:R(11,32),compressed:R(15,32),valid:1024,compressed_valid:32,min_mask:514,ties:16,compressed_ties:20,first_M:R(11,32),first_C:R(4)},
      {name:"entropic_physical_lambda_quarter_budget7",lambda:quarter,budget:R(7),best:R(9,8),compressed:R(39,32),valid:1024,compressed_valid:32,min_mask:192,ties:16,compressed_ties:16,first_M:R(3,8),first_C:R(3)},
      {name:"entropic_unpriced_budget4",lambda:zero,budget:R(4),best:R(3,8),compressed:R(15,32),valid:256,compressed_valid:16,min_mask:192,ties:16,compressed_ties:16,first_M:R(3,8),first_C:R(3)}
    ];
    for(const p of fixedProfiles){
      stage=p.name;
      const legal=table.filter(row=>cmp(row.maxCost,p.budget)<=0).map(row=>({...row,value:add(row.M,mul(p.lambda,row.C))}));
      const compressed=legal.filter(row=>row.erased),best=minimum(legal),small=minimum(compressed),filter=filtered(p),coarseFilter=filtered(p,true);
      need(legal.length===p.valid&&compressed.length===p.compressed_valid,"policy_counts");
      need(eq(best.best.value,p.best)&&eq(small.best.value,p.compressed)&&best.best.id===p.min_mask,"predeclared_profile_oracle");
      need(best.ties.length===p.ties&&small.ties.length===p.compressed_ties&&eq(best.best.M,p.first_M)&&eq(best.best.C,p.first_C),"minimizer_and_physical_cost_oracle");
      need(eq(filter.value,best.best.value)&&eq(filter.normalized,best.best.value),"enumeration_filter_equality");
      need(eq(coarseFilter.value,small.best.value)&&eq(coarseFilter.normalized,small.best.value),"compressed_enumeration_filter_equality");
      profiles.push({name:p.name,lambda:text(p.lambda),hard_budget:text(p.budget),enumerated:1024,admissible:legal.length,hard_rejected:1024-legal.length,minimum:text(best.best.value),minimizing_masks:best.ties,first_minimizer:best.best.id,first_M:text(best.best.M),first_physical_C:text(best.best.C),compressed_admissible:compressed.length,compressed_minimum:text(small.best.value),compressed_minimizing_masks:small.ties,gap:text(sub(small.best.value,best.best.value)),filter:filter.decisions,compressed_filter:coarseFilter.decisions});
    }
    stage="physical_cost_counterexample";
    const init0=initial(0),physical=dot(init0.pi,cost[1]),wrong=dot(init0.sig,cost[1]);
    same(physical,3);same(wrong,3,2);
    costCounterexample={public_O:0,action_u:1,physical_immediate:text(physical),wrong_sigma_immediate:text(wrong),physical_priced:text(mul(quarter,physical)),wrong_priced:text(mul(quarter,wrong))};
    stage="non_entropic_complete_history";
    const Dlaw=[[[one,half]],[[half,quarter],[half,R(3,4)]]];
    const Ylaw=[[[one,one]],[[R(27,40),quarter],[R(13,40),R(2)]]];
    for(let mask=0;mask<4;mask++){
      need(++counts.phi_prescriptions<=limit.phi_prescriptions,"phi_policy_cap");
      let value=zero;
      for(const h of [0,1])for(const [pd,D] of Dlaw[h])for(const [py,Y] of Ylaw[(mask>>h)&1]){
        need(++counts.phi_paths<=limit.phi_paths,"phi_path_cap");
        const Z=mul(D,Y),utility=add(Z,mul(Z,Z)),p=mul(half,mul(pd,py));
        value=add(value,mul(p,utility));
      }
      phiTable.push({id:mask,value});
    }
    const oracle=[R(25,32),R(3987,5120),R(16167,20480),R(3223,4096)];
    phiTable.forEach((v,i)=>need(eq(v.value,oracle[i]),"phi_direct_oracle"));
    let phiFiltered=zero;const phiDetails=[];
    for(const h of [0,1]){
      const s1=sum(Dlaw[h].map(([p,D])=>mul(p,D))),s2=sum(Dlaw[h].map(([p,D])=>mul(p,mul(D,D))));
      same(s1,1,2);same(s2,h===0?1:5,h===0?4:16);
      const choices=[0,1].map(a=>{
        const y1=sum(Ylaw[a].map(([p,Y])=>mul(p,Y))),y2=sum(Ylaw[a].map(([p,Y])=>mul(p,mul(Y,Y))));
        return {id:a,value:add(mul(s1,y1),mul(s2,y2))};
      });
      const best=minimum(choices).best;
      phiFiltered=add(phiFiltered,mul(half,best.value));
      phiDetails.push({history:h,sigma1:text(s1),sigma2:text(s2),best_action:best.id,A:text(choices[0].value),B:text(choices[1].value)});
    }
    const phiBest=minimum(phiTable),phiCompressed=minimum(phiTable.filter(v=>v.id===0||v.id===3));
    need(phiBest.best.id===1&&phiCompressed.best.id===0,"phi_policy_identity");
    need(eq(phiFiltered,phiBest.best.value),"phi_enumeration_filter");
    same(sub(phiCompressed.best.value,phiBest.best.value),13,5120);
    const phi={prescriptions:4,minimum:text(phiBest.best.value),best_mask:phiBest.best.id,compressed_prescriptions:2,compressed_minimum:text(phiCompressed.best.value),gap:"13/5120",conditional:phiDetails};
    for(const k of Object.keys(limit))if(k!=="comparisons")need(counts[k]===limit[k],"complete_"+k);
    stage="complete";
    return pack(true,null,phi);
  } catch(e) {
    return pack(false,{stage,name:e?.name||"Error",message:String(e?.message||e)},null);
  }
  function pack(passed,first_error,phi) {
    return {
      summary:{schema:"hepta.dynamic-information.finite-experiment.v1",passed,first_error,scope:"fixed finite joint kernels only; no actual encoder certification",counts,limits:limit,work,arithmetic_caps:{...cap,gcd_steps:5000000},profiles,physical_cost_counterexample:costCounterexample,non_entropic:phi,
        filter_audit_columns:["profile","information_class","public_O_or_null","first_action_u","observation_y","physical_ell","risk_mass","next_d","next_xi","best_terminal_action","terminal_W"],
        filter_audit:filterAudit,
        execution:{model:0,ad:0,rng:0,exp:0,log:0,H:0,host_program:0,solver:0}},
      policy_tables:{schema:"hepta.dynamic-information.complete-policy-table.v1",mask_rule:"root u uses bits 0,1 by O; terminal a uses bit 2+4*O+2*u+y; unvisited prescriptions retained",
        entropic_columns:["mask","moment","expected_physical_cost","max_path_cost","erases_public_O"],
        entropic:table.map(v=>[v.id,text(v.M),text(v.C),text(v.maxCost),v.erased]),
        phi_columns:["mask_bit0_action_L_bit1_action_H","phi_moment"],
        phi:phiTable.map(v=>[v.id,text(v.value)])}
    };
  }
}
function finiteInformationFiles() {
  const output=runFiniteInformationExperiment();
  const result=JSON.stringify(output.summary)+"\n",policies=JSON.stringify(output.policy_tables)+"\n";
  const asciiBytes=s=>{for(let i=0;i<s.length;i++)if(s.charCodeAt(i)>127)throw Error("output_non_ascii");return s.length;};
  const byte_counts={result:asciiBytes(result),policy_tables:asciiBytes(policies)};
  if(byte_counts.result+byte_counts.policy_tables>262144)throw Error("output_byte_cap");
  return {result,policies,byte_counts};
}
