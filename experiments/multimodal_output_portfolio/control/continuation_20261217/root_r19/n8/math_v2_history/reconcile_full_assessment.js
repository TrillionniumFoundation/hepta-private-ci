function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){[a,b]=[b,a%b];}return a;}
function F(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return [n/g,d/g];}
const parse=x=>F(x[0],x[1]), add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]), sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]), mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]), div=(a,b)=>F(a[0]*b[1],a[1]*b[0]), cmp=(a,b)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0, pair=a=>a.map(String), approx=a=>Number(a[0])/Number(a[1]);
const sum=a=>a.reduce(add,F(0)), min=a=>a.reduce((x,y)=>cmp(x,y)<=0?x:y), max=a=>a.reduce((x,y)=>cmp(x,y)>=0?x:y);
function rn(a){const sign=a[0]<0n?-1n:1n,n=a[0]*sign,q=n/a[1],r=n%a[1],twice=r*2n;return sign*(q+(twice>a[1]||(twice===a[1]&&q%2n===1n)?1n:0n));}
function f32hex(h){if(h.length!==8)throw Error("word");const u=parseInt(h.match(/../g).reverse().join(""),16)>>>0,s=(u>>>31)?-1n:1n,e=(u>>>23)&255,m=BigInt(u&0x7fffff);if(e===255)throw Error("nonfinite");const n=e?s*((1n<<23n)+m):s*m,k=e?e-150:-149;return k>=0?F(n<<BigInt(k)):F(n,1n<<BigInt(-k));}
function lawRows(nodes){return nodes.map(n=>{const ps=n.policy_f32_hex.match(/.{8}/g).map(f32hex);const total=sum(ps),p=ps.map(x=>div(x,total));if(!p.every((x,i)=>cmp(x,parse(n.normalized_represented_probabilities[i]))===0))throw Error("raw policy mismatch");if(n.legal_actions.join(",")!=="0,1,2,3,4")throw Error("unsupported");const continuous=p.map(x=>div(add(F(1),mul(F(11),x)),F(16)));const quota=p.map(x=>mul(x,F(1n<<60n))),w=quota.map(x=>x[0]/x[1]),left=(1n<<60n)-w.reduce((a,b)=>a+b,0n);const order=[0,1,2,3,4].sort((a,b)=>-cmp(sub(quota[a],F(w[a])),sub(quota[b],F(w[b])))||a-b);for(let i=0;i<Number(left);i++)w[order[i]]++;return {continuous_q:continuous,fine64_q:w.map(x=>F((1n<<60n)+11n*x,1n<<64n)),legacy_hamilton16:n.integer_counts.map(x=>F(x,16))};});}
function masses(rows,law){const r=rows.map(x=>x[law]);const out=[r[0][4]];for(let n=0;n<8;n++){const reach=div(r[0][Math.floor(n/2)],F(2));out.push(mul(reach,r[n+1][4]));for(let j=0;j<4;j++){const x=div(mul(reach,r[n+1][j]),F(2));out.push(x,x);}}if(cmp(sum(out),F(1)))throw Error("whole law");return out;}

function implicit(values,weights){
 const norm=sum(weights),p=weights.map(x=>div(x,norm)),mu=sum(values.map((x,i)=>mul(x,p[i]))),variance=sum(values.map((x,i)=>mul(p[i],mul(sub(x,mu),sub(x,mu))))),rhs=sub(mu,div(variance,F(4)));
 if(cmp(rhs,F(0))<0||cmp(rhs,F(1))>0)throw Error("implicit domain");
 const G=1n<<80n,G2=G*G,G3=G2*G,target=64n*G3*rhs[0];let k=0n;
 for(let i=79n;i>=0n;i--){const n=k+(1n<<i);if((72n*n*G2+n*n*n)*rhs[1]<=target)k=n;}
 const exact=(72n*k*G2+k*k*k)*rhs[1]===target;return [F(k,G),F(k+(exact?0n:1n),G)];
}

function reconcileWholeAssessment(seedTrees, result, assessment) {
 let checks=0;
 const yes=(ok,why)=>{checks++;if(!ok)throw Error("actual N7 full-assessment reconciliation: "+why);};
 const eq=(a,b,why)=>yes(cmp(a,b)===0,why);
 const rows=result.result.probe_guard.all_terminal_integer_SSE;
 yes(seedTrees.length===8&&rows.length===128,"eight original seed trees and128 actual SSE rows");
 yes(result.result.warm_scientific_accepted===true&&result.result.actual.summary.all_original_96_pass===true,"received warm scope");
 yes(assessment.domain_failures.length===0&&assessment.incomplete_paths.length===0,"actual domain and completion");
 const byId=new Map();for(const x of rows){const key=x.context+"/"+x.payload_id;yes(!byId.has(key),"unique actual video payload");byId.set(key,x);}
 const derived=seedTrees.map((tree,c)=>{
  yes(tree.policy_nodes.length===9&&tree.leaves.length===73&&tree.payloads.length===76,"whole original catalog");
  const qualities=tree.payloads.map((p,i)=>{
   let q=parse(p.quality),row=byId.get(c+"/"+i);
   if(row){yes(p.mode==="video","actual SSE on video only");eq(q,sub(F(1),F(row.SSE_before,799027200)),"old raw integer SSE identity");
    q=sub(F(1),F(row.SSE_after,799027200));yes(cmp(q,F(0))>=0&&cmp(q,F(1))<=0,"new actual video quality domain");}
   return q;
  });
  const leaves=tree.leaves.map((l,i)=>{
   const q=l.payload_ids.map(j=>qualities[j]),joint=add(div(sum(q),F(8)),div(min(q),F(2))),
    fee=parse(l.fee),reward=sub(joint,fee),phi=F(rn(mul(reward,F(1n<<32n))),1n<<32n);
   yes(cmp(phi,F(0))>=0&&cmp(phi,F(1))<=0,"whole actual terminal domain");
   return {quality:q,phi,fee,depth:l.depth};
  });
  const laws=lawRows(tree.policy_nodes);
  yes(assessment.node_law_audit[c].length===9,"all actual node-law records");
  for(let n=0;n<9;n++){
   const old=tree.policy_nodes[n],actual=assessment.node_law_audit[c][n];
   yes(actual.node===n&&actual.policy_f32_hex===old.policy_f32_hex,"actual original actor words unchanged");
   yes(JSON.stringify(actual.Hamilton16_counts)===JSON.stringify(old.integer_counts),"actual original node counts unchanged");
   for(let k=0;k<5;k++){
    eq(parse(actual.normalized_probability[k]),parse(old.normalized_represented_probabilities[k]),"actual normalized F32 probabilities");
    eq(F(actual.fine64.action_numerators[k],actual.fine64.denominator),laws[n].fine64_q[k],"actual fine64 measure");
   }
  }
  return {tree,leaves,law: Object.fromEntries(["continuous_q","fine64_q","legacy_hamilton16"].map(n=>[n,masses(laws,n)]))};
 });
 const floors=new Map(result.result.actual.summary.actual_original_quality_rows.map(r=>[r.law+"/"+r.context+"/"+r.mode,r]));
 yes(floors.size===96,"all distinct original result quality rows");
 let terminalReferences=0,qualityRows=0,leafMasses=0,localChecks=0;
 function localCheck(record,values,weights,profile) {
  localChecks++;
  yes(record.values.length===values.length&&record.weights.length===weights.length,"complete actual local vectors");
  for(let i=0;i<values.length;i++){eq(parse(record.values[i]),values[i],"actual local terminal/continuation value");eq(parse(record.weights[i]),weights[i],"actual full local law weight");}
  const norm=sum(weights),p=weights.map(w=>div(w,norm)),mu=sum(values.map((x,i)=>mul(x,p[i]))),
   variance=sum(values.map((x,i)=>mul(p[i],mul(sub(x,mu),sub(x,mu))))),
   rhs=profile==="mean"?mu:sub(mu,div(variance,F(4)));
  eq(parse(record.normalizer),norm,"complete conditional normalizer");
  eq(parse(record.mean),mu,"actual local exact mean");eq(parse(record.variance),variance,"actual local exact variance");eq(parse(record.rhs),rhs,"actual local exact rhs");
  const expected=profile==="implicit_cubic_q8over9"?implicit(values,weights):[rhs,rhs];
  eq(parse(record.value_interval[0]),expected[0],"actual local lower80 endpoint");eq(parse(record.value_interval[1]),expected[1],"actual local upper80 endpoint");
  return expected;
 }

 for(const law of ["continuous_q","fine64_q","legacy_hamilton16"]){
  const actual=assessment.laws[law];
  yes(actual.available===true&&actual.quality.length===32&&actual.leaf_probabilities.length===8,"whole original law supported");
  let fee=F(0);
  for(let c=0;c<8;c++){
   yes(actual.leaf_probabilities[c].length===73,"all actual leaf probabilities");
   for(let i=0;i<73;i++){
    eq(parse(actual.leaf_probabilities[c][i]),derived[c].law[law][i],"actual complete leaf mass");
    fee=add(fee,div(mul(derived[c].law[law][i],derived[c].leaves[i].fee),F(8)));leafMasses++;
   }
   for(let m=0;m<4;m++){
    const q=sum(derived[c].leaves.map((l,i)=>mul(derived[c].law[law][i],l.quality[m]))),
     r=actual.quality[4*c+m],reference=floors.get(law+"/"+c+"/"+m);
    yes(r.context===c&&r.modality===m,"original exact coordinate");
    eq(parse(r.expected),q,"full actual expected quality");
    eq(parse(reference.quality),q,"actual summary expected quality");
    eq(parse(r.floor),parse(reference.kappa),"unchanged original quality floor");
    eq(parse(r.margin),sub(q,parse(r.floor)),"actual exact quality margin");
    yes(r.passed===(cmp(q,parse(r.floor))>=0)&&r.passed===true,"actual original quality pass");qualityRows++;
   }
  }
  eq(fee,parse(result.result.actual.summary.expected_fees[law]),"actual expected fee full law");
  for(const profile of ["mean","recursive_mean_variance","implicit_cubic_q8over9"]){
   const record=actual.profiles[profile];
   yes(record.available===true&&record.root_public_classes.length===8,"whole current8 root classes");
   const aggregate=[F(0),F(0)],seenContexts=new Set();
   for(const root of record.root_public_classes){
    yes(root.contexts.length===1,"verified current singleton root context");
    const c=root.contexts[0],d=derived[c];
    yes(c>=0&&c<8&&!seenContexts.has(c),"one current root per context");seenContexts.add(c);
    yes(root.root_public_sha256===d.tree.initial_public_sha256,"unchanged actual public root");
    eq(parse(root.prior),F(1,8),"actual cohort prior");
    const grouped=new Map();
    for(const branch of d.tree.first_branches){
     if(!grouped.has(branch.public_key))grouped.set(branch.public_key,[]);
     for(let i=branch.stop_leaf;i<branch.stop_leaf+9;i++)grouped.get(branch.public_key).push([c,i]);
    }
    yes(root.groups.length===grouped.size,"all complete current public continuation classes");
    const low=[d.leaves[0].phi],high=low.slice(),outer=[d.law[law][0]],covered=new Set([0]);terminalReferences++;
    for(const group of root.groups){
     yes(grouped.has(group.public_sha256)&&group.zero_reach===false,"one actual positive public group");
     const members=grouped.get(group.public_sha256);grouped.delete(group.public_sha256);
     yes(JSON.stringify(group.members)===JSON.stringify(members),"all public members and their order");
     const values=members.map(([context,i])=>{yes(context===c&&!covered.has(i),"one terminal occurrence in current class");covered.add(i);terminalReferences++;return d.leaves[i].phi;}),
       weights=members.map(([_c,i])=>d.law[law][i]),enclosure=localCheck(group.local,values,weights,profile);
     eq(parse(group.mass),sum(weights),"whole positive group reach");
     low.push(enclosure[0]);high.push(enclosure[1]);outer.push(sum(weights));
    }
    yes(grouped.size===0&&covered.size===73,"all584 terminal coordinates covered for this profile/law");
    const lo=localCheck(root.root_lower_evaluation,low,outer,profile),
     hi=localCheck(root.root_upper_evaluation,high,outer,profile);
    eq(parse(root.value_interval[0]),lo[0],"actual root lower");
    eq(parse(root.value_interval[1]),hi[1],"actual root upper");
    aggregate[0]=add(aggregate[0],div(lo[0],F(8)));aggregate[1]=add(aggregate[1],div(hi[1],F(8)));
   }
   eq(parse(record.interval[0]),aggregate[0],"whole nested actual objective lower");
   eq(parse(record.interval[1]),aggregate[1],"whole nested actual objective upper");
   if(law==="legacy_hamilton16"&&profile!=="recursive_mean_variance"){
    eq(parse(result.result.actual.summary.objectives[profile][0]),aggregate[0],"actual summary/full objective lower");
    eq(parse(result.result.actual.summary.objectives[profile][1]),aggregate[1],"actual summary/full objective upper");
   }
  }
 }
 for(let m=0;m<4;m++)eq(parse(assessment.uniform_canonical_quality[m]),div(sum(derived.flatMap(d=>d.leaves.map(l=>l.quality[m]))),F(584)),"actual uniform canonical quality");
 const atoms=assessment.legacy_entropic.input.atoms;
 yes(atoms.length===584,"whole positive legacy entropic input atoms");
 for(let c=0;c<8;c++)for(let i=0;i<73;i++){
  const atom=atoms[73*c+i],leaf=derived[c].leaves[i];
  yes(atom.count===seedTrees[c].leaves[i].count&&BigInt(atom.reward_q32_raw)===rn(mul(leaf.phi,F(1n<<32n)))&&atom.continuation_f64_bits==="0000000000000000","legacy exact atom input binding, not re-running enclosure");
 }
 yes(qualityRows===96&&leafMasses===1752&&terminalReferences===5256,"whole declared exact scope");
 return {schema:"N8.actual-N7-full-assessment-reconciliation.v1",all_checks_passed:true,
  exact_assertions:checks,actual_video_SSE_rows:128,actual_actor_nodes:72,
  complete_law_leaf_masses:leafMasses,original_quality_rows:qualityRows,
  distinct_actual_terminal_Q32:584,terminal_coordinate_references_in_nine_profile_law_pairs:terminalReferences,
  checked_local_certificate_references:localChecks,all_three_laws_and_three_profiles_reproduced:true,
  legacy_entropic_input_atoms_bound:584,legacy_entropic_transcendental_enclosure_recomputed:false,
  source_of_new_video_coordinates:"actual N7 warm RESULT complete128 integer SSE rows",
  source_of_other_outputs_and_public_graph:"eight original full thetaF TREE JSON plus actual unchanged-generator/state/law guard",
  actual_full_assessment_git_blob:"49520a8ef1aafd33d9cbbb77dcc064d007b6d1b7",
  actual_full_assessment_bytes:1238576,actual_full_assessment_sha256:"209c766d6319191f4168101390d9ff6cef47a77945c69edcec7102c140379a18",
  actual_warm_RESULT_git_blob:"af4e4449f19f503baf47426dabfe7cf7e4fff804",
  no_new_model_forward:true,no_new_solver_or_training:true,no_H_native_or_ref_changes:true,
  this_is_not_independent_full_raw_media_reception:true};
}
