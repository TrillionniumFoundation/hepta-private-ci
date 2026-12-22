function rationalTools(){
 const abs=x=>x<0n?-x:x;
 function gcd(a,b){a=abs(a);b=abs(b);while(b){let z=a%b;a=b;b=z;}return a;}
 function F(a,b=1n){a=BigInt(a);b=BigInt(b);if(b<0n){a=-a;b=-b;}if(!b)throw Error("zero denominator");let g=gcd(a,b);return[a/g,b/g];}
 const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
 const mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
 const div=(a,b)=>F(a[0]*b[1],a[1]*b[0]);
 const square=a=>mul(a,a);
 const eq=(a,b)=>a[0]*b[1]===b[0]*a[1];
 const le=(a,b)=>a[0]*b[1]<=b[0]*a[1];
 const sum=xs=>xs.reduce(add,F(0));
 const pair=x=>x.map(String),value=x=>Number(x[0])/Number(x[1]);
 function words(hex){
  if(typeof hex!=="string"||hex.length%8||!/^[0-9a-f]+$/.test(hex))throw Error("whole F32 hex");
  const bytes=Uint8Array.from(hex.match(/../g).map(x=>parseInt(x,16))),dv=new DataView(bytes.buffer);
  const vals=[],exact=[];
  for(let i=0;i<bytes.length;i+=4){
   const word=dv.getUint32(i,true),v=dv.getFloat32(i,true),exponent=(word>>>23)&255;
   if(!Number.isFinite(v))throw Error("nonfinite F32");
   let m=BigInt(word&8388607),power=exponent===0?-149:exponent-127-23;
   if(exponent!==0)m+=1n<<23n;if(word>>>31)m=-m;
   exact.push(power<0?F(m,1n<<BigInt(-power)):F(m<<BigInt(power)));vals.push(v);
  }
  return{vals,exact};
 }
 return{F,add,sub,mul,div,square,eq,le,sum,pair,value,words};
}

function verifyN11ActualCatalogue(enumerate,material,seedTrees,assessment,old,screened){
 const {F,add,sub,mul,div,eq,le,sum,pair,value}=rationalTools(),f=x=>F(...x);let checks=0;
 const check=(v,m)=>{checks++;if(!v)throw Error(m);},same=(a,b,m)=>check(eq(a,b),m),cmp=(a,b)=>eq(a,b)?0:le(a,b)?-1:1;
 const floors=Array.from({length:8},(_,c)=>Array.from({length:4},(_,m)=>assessment.laws.legacy_hamilton16.quality.find(x=>x.context===c&&x.modality===m).floor));
 const derived=material.contexts.map((c,i)=>({tree:seedTrees[i],leaves:c.leaves}));
 const replay=enumerate(derived,floors);check(replay.rows.length===441,"all original441 count tables");
 const oldMap=new Map(old.rows.map(x=>[x.id,x]));
 for(const row of replay.rows){
  const prior=oldMap.get(row.id);check(!!prior,"original catalogue identity");
  same(f(row.mean),f(prior.mean),"full actual N7 mean reweighting");
  same(f(row.fee),f(prior.fee),"full original fee reweighting");
  same(f(row.NDU[0]),f(prior.NDU[0]),"full actual NDU lower");
  same(f(row.NDU[1]),f(prior.NDU[1]),"full actual NDU upper");
  check(row.quality_failure_count===prior.quality_failure_count&&JSON.stringify(row.first_quality_failures)===JSON.stringify(prior.first_quality_failures),"original quality rows");
  check(row.original_legacy32_pass===prior.original_legacy32_pass&&row.cost_at_most_anchor===prior.cost_at_most_anchor,"original eligibility");
 }
 same(f(replay.baseline.mean),f(material.physical_mean),"replayed baseline equals independently reconstructed actual N7");
 const keep=new Set(screened.original_rows_for_all117.map(x=>x.id));
 const eligible=replay.rows.filter(x=>keep.has(x.id)&&x.original_legacy32_pass&&x.cost_at_most_anchor);
 check(keep.size===117&&eligible.length===38,"original necessary screen and original legacy32/fee");
 const ordered=eligible.slice().sort((a,b)=>-cmp(f(a.mean),f(b.mean))||a.id.localeCompare(b.id));let pairs=0;const adjacent=[];
 for(let i=0;i<38;i++)for(let j=i+1;j<38;j++){
  const a=ordered[i],b=ordered[j],mg=sub(f(a.mean),f(b.mean)),ng=sub(f(a.NDU[0]),f(b.NDU[1]));
  check(cmp(mg,F(0))>0&&cmp(ng,F(0))>0,"every eligible pair has same strict preference");pairs++;
  if(j===i+1)adjacent.push({above:a.id,below:b.id,mean_gap:pair(mg),NDU_gap_lower:pair(ng)});
 }
 check(JSON.stringify(ordered.map(x=>x.id))===JSON.stringify(screened.original_legacy32_fee_qualified_rankings.mean_ids),"unchanged complete38 order");
 const min=xs=>xs.reduce((a,b)=>le(a,b)?a:b),max=xs=>xs.reduce((a,b)=>le(a,b)?b:a);
 function range(xs){const a=min(xs),b=max(xs);return{exact:[pair(a),pair(b)],width:pair(sub(b,a)),approximate:[value(a),value(b)],width_approximate:value(sub(b,a))};}

 const stop=e=>e?Number(e[1]===4)-Number(e[0]===4):0,groups=new Map();
 for(const row of eligible){const k=stop(row.root_event)+","+stop(row.child_event);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(row);}
 const strata=[...groups.entries()].map(([key,rs])=>{
  check(new Set(rs.map(x=>x.fee.join("/"))).size===1,"STOP signature determines original fee");
  return{root_child_STOP_increment:key.split(",").map(Number),count:rs.length,fee:rs[0].fee,ids:rs.map(x=>x.id),
   mean:range(rs.map(x=>f(x.mean))),NDU:range(rs.flatMap(x=>x.NDU.map(f))),mean_plus_fee:range(rs.map(x=>add(f(x.mean),f(x.fee))))};
 }).sort((a,b)=>cmp(f(a.fee),f(b.fee)));
 const stratumGaps=[];for(let i=0;i<strata.length-1;i++){const a=strata[i],b=strata[i+1],fg=sub(f(b.fee),f(a.fee)),mg=sub(f(a.mean.exact[0]),f(b.mean.exact[1])),ng=sub(f(a.NDU.exact[0]),f(b.NDU.exact[1]));
  check(cmp(mg,F(0))>0&&cmp(ng,F(0))>0,"complete original objective ranges strictly separate STOP/fee strata");
  stratumGaps.push({better:a.root_child_STOP_increment,worse:b.root_child_STOP_increment,fee_gap:pair(fg),mean_gap_lower:pair(mg),NDU_gap_lower:pair(ng)});
 }
 const gross=range(eligible.map(x=>add(f(x.mean),f(x.fee)))),minFee=min(stratumGaps.map(x=>f(x.fee_gap)));
 check(cmp(minFee,f(gross.width))>0,"fee steps dominate observed gross-quality diagnostic");
 same(minFee,F(9,4096),"minimum unchanged fee gap");
 same(f(gross.width),F(276081,549755813888),"whole38 gross diagnostic span");
 const A=replay.rows.find(x=>x.id==="root_16_child_4"),B=replay.rows.find(x=>x.id==="root_4_child_8"),meanLoss=sub(f(B.mean),f(A.mean)),nduGain=sub(f(B.NDU[0]),f(A.NDU[1]));
 check(cmp(meanLoss,F(0))<0&&cmp(nduGain,F(0))>0&&eq(f(A.fee),f(B.fee)),"old mathematical reversal preserved");
 check(!keep.has(A.id)&&!keep.has(B.id),"original real-chart necessary bound excludes both old reversal endpoints");
 return {schema:"hepta-n11-actual-reweighted-preference-order-v1",checks,
  all441_count_tables_reproduced_from_full_actual_N7_material:true,
  retained_by_original_necessary_screen:117,original_legacy32_fee_qualified:38,
  exact_same_order_pair_comparisons:pairs,complete_order:ordered.map(x=>x.id),adjacent,strata,stratum_gaps:stratumGaps,
  mean_plus_original_fee_diagnostic:gross,minimum_fee_gap:pair(minFee),
  fee_gap_over_gross_span:pair(div(minFee,f(gross.width))),
  original_mean_and_NDU_common_winner:ordered[0].id,
  excluded_old_reversal:{mean_preferred:A.id,NDU_preferred:B.id,same_original_fee:A.fee,mean_loss:pair(meanLoss),NDU_gain_lower:pair(nduGain),both_excluded_by_original_real_necessary_bound:true,actual_F32_exclusion_claimed:false},
  exact_monotonicity_derivation:"For local C=h^-1(mu-var/4), dC/dx_i=p_i[1-(x_i-mu)/2]/h'(C)>0 on[0,1]. Moving mass epsilon from x_L to x_H has d(rhs)/d(epsilon)=(x_H-x_L)[1-(x_H+x_L-2mu)/4]>0. Thus verified stop-utility dominance improves both original objectives when an individual same-stage STOP transfer is legal. Comparing opposing two-stage transfers and within-fee modality transfers still uses the complete exact catalogue.",
  scope:["No advantage of NDU over the strongest mean member exists inside these exact38 qualified count tables.","Eligibility here is only original legacy32/fee plus the necessary real-chart count screen. It does not establish a shared-policy realization or the full96/F32/media/cold gates.","Mean plus fee is an explanatory diagnostic, not a replacement training objective or changed unit.","Within-fee common ordering is an actual finite-catalogue fact, not a theorem that NDU equals mean.","This replay uses the previously pinned exact catalogue enumerator on independently reconstructed whole actual N7 data; no new model run or optimizer trajectory."],
  new_actual_target_optimizer_trajectories:0,new_model_calls:0,new_native_runs:0,new_cloud_runs:0};
}
return verifyN11ActualCatalogue;
