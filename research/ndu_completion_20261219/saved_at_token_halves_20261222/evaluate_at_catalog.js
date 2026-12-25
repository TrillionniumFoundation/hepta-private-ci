function evaluateAtCatalog(originalLaws, rewardStudy) {
  "use strict";
  const Q=1n<<52n,D=1n<<208n,G=1n<<160n,S=1n<<1074n,F=5902958103587057n,FD=1n<<70n;
  const IDS=[1059,205],LABELS=[0,2],MODES=["Emit","original_at","continue_I"];
  const COST={STOP:6080,T:9568,TI:14496,I:11296,IT:14496};
  const PINS=[
    "1005a66f693a7f78918821bbc5ea1bea3d49d89a630ff6bf78f2983163a52400",
    "064a8be6dbb5ef3d2f10c1930605afd2f63d8c72ba51645cfb37923056dc510a",
    "035762e6d6c03b52392d9f96acbf61636e7913bac566241e9b5690b043379e40",
    "dcdd8c0f86038cea532205b93961588110cc09ac82ac4c72a9dbc6042c82dbc8"];
  const CAPS={node_records:282,original_leaf_rows:1280,word_decodes:41088,pixel_terms:40960,
    candidate_node_records:2538,candidate_leaf_rows:5760,comparisons:18,vertices:36,
    rational_operations:30000,gcd_steps:400000,integer_checks:300000};
  const work=Object.fromEntries(Object.keys(CAPS).map(k=>[k,0]));
  const out={schema:"hepta.saved-at-token-halves.catalog.v1",passed:false,completed:false,
    first_error:null,phase:"admission",contexts:[],catalog:[],comparisons:[],work,
    limits:{profile:"counterfactual_fixed_linear_MAC",eta:5,epsilon:{n:1,d:512},
      original_at_network_cost_retained:true,selector_inputs:["observed refined token j"],
      uses_label_or_ID_in_selector:false,new_model:0,new_exp:0,new_log:0,new_RNG:0,
      physical_selector_price:null,loading_residency_price:null,decoder_price:null,
      total_physical_cost:null,physical_execution_verified:false,full_P1078_C512:false},
    new_law_tables:[]};
  const need=(b,k)=>{if(!b)throw Error(k);};
  function hit(k,n=1){need(Number.isSafeInteger(n)&&n>=0&&work[k]+n<=CAPS[k],"work_cap:"+k);work[k]+=n;}
  function I(v){hit("integer_checks");need(typeof v==="bigint"&&(v<0n?-v:v).toString(2).length<=16384,"integer_bits");return v;}
  function H(s){need(typeof s==="string"&&s.length<=2100&&/^-?0x(?:0|[1-9a-f][0-9a-f]*)$/.test(s)&&s!=="-0x0","canonical_hex");return I(s[0]==="-"?-BigInt(s.slice(1)):BigInt(s));}
  function B(s){need(typeof s==="string"&&s.length<=64&&/^(0|[1-9][0-9]*)$/.test(s),"canonical_decimal");return I(BigInt(s));}
  const hex=v=>(v<0n?"-0x"+(-v).toString(16):"0x"+v.toString(16));
  const floor=(n,d)=>{need(d>0n,"positive_denominator");return n>=0n?n/d:-((-n+d-1n)/d);};
  const ceil=(n,d)=>-floor(-n,d);
  function R(n,d=1n){hit("rational_operations");I(n);I(d);need(d!==0n,"zero_denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){hit("gcd_steps");const z=a%b;a=b;b=z;}return [n/a,d/a];}
  const add=(a,b)=>R(I(a[0]*b[1]+b[0]*a[1]),I(a[1]*b[1]));
  const sub=(a,b)=>R(I(a[0]*b[1]-b[0]*a[1]),I(a[1]*b[1]));
  const mul=(a,b)=>R(I(a[0]*b[0]),I(a[1]*b[1]));
  const div=(a,b)=>{need(b[0]!==0n,"zero_divisor");return R(I(a[0]*b[1]),I(a[1]*b[0]));};
  const cmp=(a,b)=>{const x=I(a[0]*b[1]-b[0]*a[1]);return x<0n?-1:x>0n?1:0;};
  const same=(a,b)=>cmp(a,b)===0;
  function record(a){const abs=a[0]<0n?-a[0]:a[0],v=abs*10n**32n/a[1],t=v.toString().padStart(33,"0");return {n:a[0].toString(),d:a[1].toString(),decimal_truncated_32:(a[0]<0n?"-":"")+t.slice(0,-32)+"."+t.slice(-32)};}
  const readR=o=>{need(o&&typeof o==="object","ratio_record");return R(H(o.numerator_hex),H(o.denominator_hex));};
  function expBox(row){need(row&&row.denominator_power===160,"exp_grid");const lo=B(row.lo),hi=B(row.hi);need(0n<lo&&lo<=hi&&hi<(1n<<164n),"positive_exp_interval");return [lo,hi];}
  function unit(word){hit("word_decodes");need(typeof word==="string"&&word.length<=32,"unit_word");
    const m=/^0x([01])\.([0-9a-f]+)p([+-][0-9]+)$/.exec(word);need(m!==null,"unit_word_shape");
    const n=BigInt("0x"+m[1]+m[2]),e=Number(m[3])-4*m[2].length+1074;
    need(Number.isInteger(e)&&e>=0&&e<=1074,"unit_word_exponent");
    const v=I(n<<BigInt(e));need(v<=S,"unit_word_range");return v;
  }
  function spec(k){
    if(k<10)return {route:"STOP",token:k,i:k,j:null,choices:[k,0]};
    if(k<210){const b=k<110?10:110,n=k-b,i=Math.floor(n/10),j=n%10;return {route:k<110?"T":"TI",token:j,i,j,choices:[i,1,j,k<110?0:2]};}
    if(k<220){const i=k-210;return {route:"I",token:i,i,j:null,choices:[i,2,0]};}
    const i=Math.floor((k-220)/10),j=(k-220)%10;return {route:"IT",token:j,i,j,choices:[i,2,1,j]};
  }
  function nodeSpec(p){
    if(p.length===0)return ["p0",10,[0,1,2,3,4,5,6,7,8,9]];
    const i=p[0];need(Number.isInteger(i)&&i>=0&&i<10,"node_initial");
    if(p.length===1)return ["a0/"+i,3,[0,1,2]];
    if(p.length===2&&p[1]===1)return ["pt/"+i,10,[0,1,2,3,4,5,6,7,8,9]];
    if(p.length===2&&p[1]===2)return ["ai/"+i,3,[0,1]];
    if(p.length===3&&p[1]===1&&Number.isInteger(p[2])&&p[2]>=0&&p[2]<10)return ["at/"+i+"/"+p[2],3,[0,2]];
    if(p.length===3&&p[1]===2&&p[2]===1)return ["pit/"+i,10,[0,1,2,3,4,5,6,7,8,9]];
    throw Error("node_prefix");
  }
  const key=p=>p.join(",");
  function mass(choices,nodes){let n=1n;for(let k=0;k<choices.length;k++){const v=nodes.get(key(choices.slice(0,k)));need(v!==undefined,"missing_prefix");n=I(n*v[choices[k]]);}return I(n<<BigInt(52*(4-choices.length)));}
  function modeFor(table,j){need(Array.isArray(table)&&table.length===2&&table.every(v=>MODES.includes(v))&&Number.isInteger(j)&&j>=0&&j<10,"observed_token_selector");return table[j<5?0:1];}
  const sumsFor=(rows,ns)=>{const t=[0n,0n,0n,0n,0n,0n];for(let k=0;k<320;k++){const r=rows[k],n=ns[k];for(const [j,v]of [1n,r.p,r.q,r.cost,r.lo,r.hi].entries())t[j]=I(t[j]+n*v);}need(t[0]===D,"normalized_mass");return t;};
  function scores(t,pden){return {pixel:R(t[1],D*pden),quality:R(t[2],D*pden),negative_quality:R(-t[2],D*pden),
    raw_linear_mac:R(t[3],D),normalized_linear_mac:R(t[3],D*18000n),
    net_linear_reward:R(FD*t[2]-F*pden*t[3],FD*D*pden),moment:[R(floor(t[4],D),G),R(ceil(t[5],D),G)]};}
  function jsonScore(s){const o={};for(const k of ["pixel","quality","negative_quality","raw_linear_mac","normalized_linear_mac","net_linear_reward"])o[k]=record(s[k]);o.moment={lo:record(s.moment[0]),hi:record(s.moment[1])};return o;}
  function originalScore(score,pos){
    need(score&&score.schema==="hepta.canonical-reward.context.v1"&&score.profile==="hepta.canonical-reward.exact-dyadic-linear-mac-eta5.v1","reward_profile");
    const ctx=pos%2;need(score.policy===(pos<2?"initial_baseline":"mean600")&&score.index===ctx&&score.identity===IDS[ctx]&&score.label===LABELS[ctx],"score_identity");
    need(score.binding.law_sha256===PINS[pos]&&score.probability_normalized===true&&score.positive_leaves===320&&H(score.mass_denominator_hex)===D&&score.eta===5,"score_binding");
    need(score.fee.numerator===Number(F)&&score.fee.denominator===Number(FD)&&score.common_linear_mac===6080,"fee_common_MAC");
    need(Array.isArray(score.leaves)&&score.leaves.length===320,"score_leaves");
    const pden=H(score.pixel_denominator_hex),aden=H(score.argument_denominator_hex);
    need(pden>0n&&aden===FD*pden,"argument_denominator");
    const rows=score.leaves.map((r,k)=>{
      hit("original_leaf_rows");const s=spec(k),n=H(r.numerator_hex),p=H(r.pixel_numerator_hex),q=H(r.quality_numerator_hex),cost=BigInt(COST[s.route]),a=H(r.argument_numerator_hex),[lo,hi]=expBox(r.exponential160);
      need(r.leaf_index===k&&r.score_evaluated===true&&n>0n&&n<=D&&p>=0n&&p<=pden&&q===(s.token===LABELS[ctx]?pden-p:0n)&&r.correct===(s.token===LABELS[ctx]),"score_leaf_join");
      need(r.observed_linear_mac===Number(cost)&&r.common_linear_mac===6080&&r.branch_linear_mac===Number(cost)-6080,"retained_at_linear_cost");
      need(a===-5n*(FD*q-F*cost*pden)&&a>=-5n*aden&&a<=aden,"exact_reward_argument");
      return {n,p,q,cost,a,lo,hi};
    });
    const ns=rows.map(r=>r.n),t=sumsFor(rows,ns),s=scores(t,pden);
    for(const n of ["pixel","quality","negative_quality","raw_linear_mac","normalized_linear_mac","net_linear_reward"])need(same(s[n],readR(score.expectations[n])),"old_expectation:"+n);
    const saved=expBox(score.reward_moment160);
    need(same(s.moment[0],R(saved[0],G))&&same(s.moment[1],R(saved[1],G)),"old_moment_fold");
    need(score.known_linear_path_budget_pass===true&&score.known_linear_expected_budget_pass===true&&score.maximum_observed_path_linear_mac===14496,"original_linear_budget");
    return {rows,ns,pden,aden,s,score};
  }
  function admitLaw(group,sc,ctx,target){
    need(group&&group.schema==="hepta.canonical-single-path-law.group.v1"&&group.status==="law_complete"&&group.error===null&&group.policy==="mean600"&&group.index===ctx&&group.identity===IDS[ctx],"canonical_group");
    const law=group.law,old=group.work;
    need(law.policy==="mean600"&&H(law.denominator_hex)===D&&law.nodes.length===141&&law.leaves.length===320&&old.completed===true&&old.first_error===null,"canonical_shape");
    need(JSON.stringify(old.network_attempted)===JSON.stringify(old.network_returned)&&old.calls.length===320&&old.calls_started===320&&old.calls_returned===320,"complete_original_work");
    need(target.index===ctx&&target.identity===IDS[ctx]&&target.label===LABELS[ctx]&&target.target_hex.length===64,"target_identity");
    const clean=target.target_hex.map(unit),weights=clean.map(v=>S+3n*v),pden=I(S*S*weights.reduce((a,b)=>a+b,0n));
    need(pden===sc.pden,"target_pixel_denominator");
    const nodes=new Map();for(const r of law.nodes){
      hit("node_records");const [name,width,legal]=nodeSpec(r.prefix);
      need(r.name===name&&r.width===width&&JSON.stringify(r.legal)===JSON.stringify(legal)&&!nodes.has(key(r.prefix))&&r.counts.length===width,"node_layout");
      const cs=r.counts.map((c,j)=>{need(Number.isSafeInteger(c)&&c>=0&&c<=Number(Q)&&(!legal.includes(j)?c===0:c>0),"original_count");return BigInt(c);});
      need(cs.reduce((a,b)=>a+b,0n)===Q,"node_sum");nodes.set(key(r.prefix),cs);
    }
    const used=new Set();for(let k=0;k<320;k++){
      const leaf=law.leaves[k],s=spec(k),r=sc.rows[k];need(leaf.leaf_index===k&&leaf.route===s.route&&leaf.token===s.token&&leaf.initial_token===s.i&&leaf.refined_token===s.j&&JSON.stringify(leaf.choices)===JSON.stringify(s.choices),"original_leaf_layout");
      need(H(leaf.numerator_hex)===r.n&&mass(s.choices,nodes)===r.n&&leaf.output_evaluated===true,"leaf_mass_word");
      need(Number.isInteger(leaf.call_index)&&leaf.call_index>=0&&leaf.call_index<320&&!used.has(leaf.call_index),"call_unique");used.add(leaf.call_index);
      const c=old.calls[leaf.call_index];need(c.completed===true&&c.first_error===null&&c.rejected_operation===null&&c.leaf_index===k&&c.route===s.route&&c.returned.linear_mac===COST[s.route]&&JSON.stringify(c.attempted)===JSON.stringify(c.returned),"observed_call_cost");
      need(c.root.selected===1&&c.root.ticket===0&&JSON.stringify(c.root.counts)===JSON.stringify([0,4294967296,0]),"mean_root_identity");
      need(Array.isArray(leaf.image_hex)&&leaf.image_hex.length===64,"image_words");
      let pn=0n;for(let j=0;j<64;j++){hit("pixel_terms");const z=unit(leaf.image_hex[j])-clean[j];pn=I(pn+I(z*z*weights[j]));}need(pn===r.p,"saved_image_exact_pixel");
    }
    need(used.size===320,"complete_calls");return nodes;
  }
  function correlatedDelta(rows,ns){
    const groups=new Map();for(let k=0;k<320;k++){const r=rows[k],arg=r.a.toString(),c=ns[k]-r.n;let z=groups.get(arg);if(!z){z={c:0n,lo:r.lo,hi:r.hi};groups.set(arg,z);}z.c=I(z.c+c);if(r.lo>z.lo)z.lo=r.lo;if(r.hi<z.hi)z.hi=r.hi;need(z.lo<=z.hi,"same_argument_enclosure_intersection");}
    let lo=0n,hi=0n;for(const z of groups.values()){lo=I(lo+z.c*(z.c>=0n?z.lo:z.hi));hi=I(hi+z.c*(z.c>=0n?z.hi:z.lo));}
    return [R(lo,D*G),R(hi,D*G)];
  }
  function compare(oldRows,newRows,name,number,exactSelf){
    hit("comparisons");const names=["moment","negative_quality","pixel","normalized_linear_mac","raw_linear_mac"],diff=[];
    for(let i=0;i<2;i++){
      const a=oldRows[i].s,b=newRows[i].s,row={};
      row.moment=name==="mean600"?newRows[i].correlated: [sub(b.moment[0],a.moment[1]),sub(b.moment[1],a.moment[0])];
      for(const k of names.slice(1)){const z=sub(b[k],a[k]);row[k]=[z,z];}diff.push(row);
    }
    const weights=[[R(513n,1024n),R(511n,1024n)],[R(511n,1024n),R(513n,1024n)]];
    const fold=(v,w)=>add(mul(v[0],w[0]),mul(v[1],w[1]));
    const ratios=w=>{if(exactSelf)return [R(1n),R(1n)];return [
      div(fold(newRows.map(r=>r.s.moment[0]),w),fold(oldRows.map(r=>r.s.moment[1]),w)),
      div(fold(newRows.map(r=>r.s.moment[1]),w),fold(oldRows.map(r=>r.s.moment[0]),w))];};
    const gain=r=>({lo:record(div(sub(R(1n),r[1]),R(5n))),hi:record(div(sub(R(1n),r[0]),mul(R(5n),r[0]))),new_log:0});
    const supports={},vertices=[];let maxRL=null,maxRH=null;
    for(let v=0;v<2;v++){hit("vertices");const w=weights[v],dr={};for(const k of names){const lo=fold(diff.map(r=>r[k][0]),w),hi=fold(diff.map(r=>r[k][1]),w);
      dr[k]={lo:record(lo),hi:record(hi)};
      if(!supports[k])supports[k]={lo,hi,lo_id:IDS[v],hi_id:IDS[v]};else{if(cmp(lo,supports[k].lo)>0){supports[k].lo=lo;supports[k].lo_id=IDS[v];}if(cmp(hi,supports[k].hi)>0){supports[k].hi=hi;supports[k].hi_id=IDS[v];}}
    }
    const r=ratios(w);if(maxRL===null||cmp(r[0],maxRL)>0)maxRL=r[0];if(maxRH===null||cmp(r[1],maxRH)>0)maxRH=r[1];
    vertices.push({identity:IDS[v],weights:w.map(record),differences:dr,moment_ratio:{lo:record(r[0]),hi:record(r[1])}});
    }
    const serialized={};for(const k of names){const z=supports[k];serialized[k]={lo:record(z.lo),hi:record(z.hi),lower_vertex:z.lo_id,upper_vertex:z.hi_id,status:z.hi[0]<=0n?"certified_nonpositive":z.lo[0]>0n?"certified_positive":"unresolved"};}
    const ur=ratios([R(1n,2n),R(1n,2n)]);
    return {column:number,comparator:name,scope:"two fixed observed training contexts",epsilon:{n:1,d:512},
      all_four_hard_nonpositive:names.slice(0,4).every(k=>supports[k].hi[0]<=0n),
      raw_linear_MAC_nonpositive:supports.raw_linear_mac.hi[0]<=0n,
      strict_same_mu_NDU_gain:supports.moment.hi[0]<0n,correlated_moment_method:name==="mean600"?"signed shared exact-argument coefficients":"independent saved enclosures",
      supports:serialized,vertices,uniform_moment_ratio:{lo:record(ur[0]),hi:record(ur[1])},
      uniform_CE_gain:gain(ur),worst_same_mu_moment_ratio:{lo:record(maxRL),hi:record(maxRH)},worst_same_mu_CE_gain:gain([maxRL,maxRH])};
  }
  try {
    need(Array.isArray(originalLaws)&&originalLaws.length===2,"two_fixed_mean_laws");
    need(rewardStudy.schema==="hepta.canonical-reward.study.v1"&&rewardStudy.passed===true&&rewardStudy.completed===true&&rewardStudy.first_error===null&&rewardStudy.groups.length===6&&rewardStudy.targets.length===2,"accepted_reward_source");
    const originals=[];
    for(let pos=0;pos<4;pos++){const g=rewardStudy.groups[pos];need(g.status==="complete"&&g.error===null,"complete_reward_group");originals.push(originalScore(g.result,pos));}
    const mean=originals.slice(2),baseline=originals.slice(0,2),nodes=[];
    for(let i=0;i<2;i++){
      const a=baseline[i].score.binding,b=mean[i].score.binding;
      for(const k of ["canonical_freeze_sha256","input_archive_sha256","public_sha256","target_sha256","label_sha256","index","identity"])need(a[k]===b[k],"common_context_binding:"+k);
      nodes.push(admitLaw(originalLaws[i],mean[i],i,rewardStudy.targets[i]));
      out.contexts.push({index:i,identity:IDS[i],label:LABELS[i],node_count:141,positive_original_leaves:320,
        target_image_score_join:true,old_source_mass_and_cost_join:true,mean_score:jsonScore(mean[i].s),initial_baseline_score:jsonScore(baseline[i].s)});
    }
    for(let low=0;low<3;low++)for(let high=0;high<3;high++){
      const number=3*low+high,table=[MODES[low],MODES[high]],evaluated=[];
      out.phase="column/"+number;
      for(let ctx=0;ctx<2;ctx++){
        const copied=new Map(),atRows=[];
        for(const r of originalLaws[ctx].law.nodes){hit("candidate_node_records");let cs=nodes[ctx].get(key(r.prefix)).slice(),mode=null;
          if(r.prefix.length===3&&r.prefix[1]===1){mode=modeFor(table,r.prefix[2]);if(mode==="Emit")cs=[Q,0n,0n];if(mode==="continue_I")cs=[0n,0n,Q];}
          need(cs.reduce((a,b)=>a+b,0n)===Q&&cs.every(v=>v>=0n),"counterfactual_count_partition");
          copied.set(key(r.prefix),cs);if(mode!==null)atRows.push({name:r.name,prefix:r.prefix,mode,counts:cs.map(String),positive_actions:cs.flatMap((v,j)=>v>0n?[j]:[])});
        }
        const ns=[];for(let k=0;k<320;k++){hit("candidate_leaf_rows");const s=spec(k),n=mass(s.choices,copied);
          if(k<10||k>=210)need(n===mean[ctx].ns[k],"non_T_branches_unchanged");
          ns.push(n);
        }
        for(let k=10;k<110;k++)need(ns[k]+ns[k+100]===mean[ctx].ns[k]+mean[ctx].ns[k+100],"T_prefix_mass_preserved");
        const t=sumsFor(mean[ctx].rows,ns),s=scores(t,mean[ctx].pden),correlated=correlatedDelta(mean[ctx].rows,ns);
        const exactSelf=table.every(v=>v==="original_at");
        if(exactSelf){need(ns.every((n,k)=>n===mean[ctx].ns[k]),"original_control_all_mass_equal");for(const k of ["pixel","quality","negative_quality","raw_linear_mac","normalized_linear_mac","net_linear_reward"])need(same(s[k],mean[ctx].s[k]),"original_control_score_equal");need(correlated[0][0]===0n&&correlated[1][0]===0n,"original_control_correlated_zero");}
        evaluated.push({s,correlated});
        out.new_law_tables.push({column:number,index:ctx,identity:IDS[ctx],table,
          source_original_law_sha256:PINS[ctx+2],mass_denominator_hex:hex(D),
          unchanged_node_count:41,replacement_at_nodes:atRows,
          complete_leaf_mass_numerators_hex:ns.map(hex),zero_leaf_indices:ns.flatMap((n,k)=>n===0n?[k]:[]),
          positive_leaves:ns.filter(n=>n>0n).length,mass_sum_hex:hex(t[0]),
          original_at_network_still_evaluated_and_charged:true,
          new_selected_path_executed:false,all_output_values_inherited_from_original_mean_leaf_records:true,
          zero_mass_contribution_is_exact_zero:true,
          historical_zero_mass_output_records_retained:true});
      }
      out.catalog.push({column:number,table,contexts:evaluated.map((r,i)=>({identity:IDS[i],scores:jsonScore(r.s),correlated_delta_vs_mean:{lo:record(r.correlated[0]),hi:record(r.correlated[1])}})),
        uniform_root_moment:{lo:record(div(add(evaluated[0].s.moment[0],evaluated[1].s.moment[0]),R(2n))),hi:record(div(add(evaluated[0].s.moment[1],evaluated[1].s.moment[1]),R(2n)))},
        physical_cost:null,selector_cost:null,scope:"counterfactual_fixed_linear_MAC"});
      out.comparisons.push(compare(baseline,evaluated,"initial_baseline",number,false));
      out.comparisons.push(compare(mean,evaluated,"mean600",number,low===1&&high===1));
    }
    need(out.catalog.length===9&&out.comparisons.length===18&&out.new_law_tables.length===18,"complete_fixed_catalog");
    for(const k of ["node_records","original_leaf_rows","word_decodes","pixel_terms","candidate_node_records","candidate_leaf_rows","comparisons","vertices"])need(work[k]===CAPS[k],"complete_visits:"+k);
    out.phase="complete";out.completed=true;out.passed=true;
  } catch(error) {out.first_error={type:error.name,message:String(error.message)};}
  out.caps=CAPS;return out;
}
