function runMomentBankV8(cfg) {
'use strict';
const started=Date.now(),C={};
for(const k of [
'moment_policy_nodes_constructed','moment_continuation_backups',
'conditional_law_reference_calls_started','conditional_law_reference_calls_completed',
'reference_recursive_node_visits','reference_terminal_paths',
'initial_law_tree_distributions_constructed','exact_mean_comparisons_passed',
'exact_second_moment_comparisons_passed','integer_square_root_calls',
'exact_sqrt_enclosures_verified','distinct_moment_group_adjacent_separations_verified',
'f32_scalars_serialized','f32_memory_buffer_clones','f32_consumption_bytes',
'f32_scalars_decoded','f32_raw_word_reads','exact_f32_coefficient_error_checks',
'f32_dual_output_head_calls','f64_row_dots','f64_multiplications','f64_additions',
'binary64_objective_sqrt_calls','f32_selected_trees_qualified',
'file_reads','file_writes','original_checkpoint_reads','original_panel_rows',
'native_calls','model_training_steps','explicit_rng_api_calls','production_adoption_count'
])C[k]=0;
let stage='configuration',weightHex=null,lastClock=started,checkedElapsedMs=0;
const cases=[],rankings=[],summaries=[],trees=[];
function need(x,msg){if(!x)throw new Error(msg);}
function deadline(){
 const now=Date.now(),dt=now-started;
 need(now>=lastClock&&dt>=0&&dt<=cfg.cooperative_wall_deadline_ms,'Cooperative deadline or backwards clock');
 lastClock=now;checkedElapsedMs=dt;
}
function abs(x){return x<0n?-x:x;}
function gcd(a,b){a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;}
function rat(n,d){need(d!==0n,'Zero denominator');if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];}
function show(q){return{numerator:q[0].toString(),denominator:q[1].toString()};}
function err(a,b){return rat(abs(a[0]*b[1]-b[0]*a[1]),a[1]*b[1]);}
function maxQ(a,b){return a[0]*b[1]>b[0]*a[1]?a:b;}
function cmp(a,b){return a<b?-1:(a>b?1:0);}
const scratch=new DataView(new ArrayBuffer(8));
function bits64(x){scratch.setFloat64(0,x,false);return scratch.getBigUint64(0,false).toString(16).padStart(16,'0');}
function exact64(x){
 need(Number.isFinite(x),'Nonfinite binary64');scratch.setFloat64(0,x,false);
 const b=scratch.getBigUint64(0,false),s=(b>>63n)?-1n:1n,e=Number((b>>52n)&2047n);
 let n=b&((1n<<52n)-1n),p;
 if(e===0)p=-1074;else{n+=1n<<52n;p=e-1023-52;}n*=s;
 return p>=0?rat(n<<BigInt(p),1n):rat(n,1n<<BigInt(-p));
}
function exact32(b){
 const s=(b>>>31)?-1n:1n,e=(b>>>23)&255;let n=BigInt(b&8388607),p;
 need(e!==255,'Nonfinite binary32');
 if(e===0)p=-149;else{n+=8388608n;p=e-127-23;}n*=s;
 return p>=0?rat(n<<BigInt(p),1n):rat(n,1n<<BigInt(-p));
}
function isqrt(n){
 need(n>=0n,'Negative sqrt');if(n<2n)return n;
 let x=1n<<BigInt(Math.ceil(n.toString(2).length/2));
 for(let j=0;j<512;j++){const y=(x+n/x)/2n;if(y>=x)return x;x=y;}
 throw new Error('Integer sqrt iteration limit');
}
try{
 need(cfg.schema==='hepta.moment-bank-hmm.v8-memory-protocol.v1','Config schema');
 need(cfg.execution_id==='bd719729-v8-moment-bank-memory-v1-once','Execution identity');
 need(cfg.horizon===3&&cfg.cooperative_wall_deadline_ms===20000,'Fixed horizon/deadline');
 need(JSON.stringify(cfg.laws)===JSON.stringify([
 {id:'uniform_r0',p:[2,2],r:[0,0]},
 {id:'prior_plus_3_4_r_minus2',p:[1,3],r:[-200,-200]},
 {id:'uniform_r_minus1_minus3',p:[2,2],r:[-100,-300]},
 {id:'uniform_r_minus3_minus1',p:[2,2],r:[-300,-100]}]),'Fixed laws');
 need(cfg.initial_state_realization_observed===false&&cfg.initial_reward_realization_observed===false,'Initial information');
 const Ds=[1n,40n,1600n,64000n],Ns=[2,6,38,1446],moments=[];
 stage='integer_moment_bank';
 for(let h=0;h<=3;h++){
  const D=Ds[h],nodes=[[0,-1,-1],[1,-1,-1]];
  const ms=[{d:[0n,-100n*D],f:[0n,10000n*D]},{d:[-100n*D,0n],f:[10000n*D,0n]}];
  if(h>0){
   const prev=moments[h-1],Dp=Ds[h-1];
   for(let l=0;l<prev.length;l++)for(let r=0;r<prev.length;r++){
    const child=[prev[l],prev[r]],d=[],f=[];
    for(let z=0;z<2;z++){
     let dn=0n,fn=0n;
     for(let o=0;o<2;o++)for(let zp=0;zp<2;zp++){
      const w=BigInt((z===zp?7:1)*(o===zp?4:1));
      dn+=w*(child[o].d[zp]-Dp);
      fn+=w*(child[o].f[zp]-2n*child[o].d[zp]+Dp);
     }
     d.push(dn);f.push(fn);
    }
    nodes.push([2,l,r]);ms.push({d,f});C.moment_continuation_backups++;
   }
  }
  need(nodes.length===Ns[h],'Complete bank count');
  C.moment_policy_nodes_constructed+=nodes.length;trees.push(nodes);moments.push(ms);deadline();
 }
 stage='independent_full_path_laws';const conditional=[];
 function fullLaw(root,z0){
  C.conditional_law_reference_calls_started++;const masses=new Map();
  function visit(h,index,z,depth,cents,numerator){
   C.reference_recursive_node_visits++;const node=trees[h][index],action=node[0];
   if(action<2){
    const payoff=cents+(action===z?0:-100),mass=numerator*Ds[3-depth];
    masses.set(payoff,(masses.get(payoff)||0n)+mass);C.reference_terminal_paths++;return;
   }
   need(h>0&&depth<3,'Invalid continue path');
   for(let zp=0;zp<2;zp++)for(let o=0;o<2;o++){
    const trans=z===zp?7n:1n,obs=o===zp?4n:1n;
    visit(h-1,node[o+1],zp,depth+1,cents-1,numerator*trans*obs);
   }
  }
  visit(3,root,z0,0,0,1n);let mass=0n;
  for(const[y,n]of masses){need(y>=-103&&y<=0&&n>0n,'Conditional support');mass+=n;}
  need(mass===64000n,'Conditional normalization');C.conditional_law_reference_calls_completed++;return masses;
 }
 for(let i=0;i<1446;i++){conditional.push([fullLaw(i,0),fullLaw(i,1)]);if((i+1)%16===0)deadline();}
 stage='actual_f32_memory_materialization';const exactRows=[],rootMoments=moments[3],D=Ds[3];
 for(const m of rootMoments){
  exactRows.push([rat(m.d[0],100n*D),rat(m.d[1],100n*D),[1n,1n],[1n,1n],[0n,1n],[0n,1n]]);
  exactRows.push([rat(m.f[0],10000n*D),rat(m.f[1],10000n*D),
   rat(2n*m.d[0],100n*D),rat(2n*m.d[1],100n*D),[1n,1n],[1n,1n]]);
 }
 const raw=new Uint8Array(69408),wv=new DataView(raw.buffer);let offset=0;
 for(const row of exactRows)for(const q of row){
  wv.setFloat32(offset,Number(q[0])/Number(q[1]),true);offset+=4;C.f32_scalars_serialized++;
 }
 need(offset===69408,'Byte count');
 const consumed=new Uint8Array(raw);C.f32_memory_buffer_clones++;C.f32_consumption_bytes+=consumed.byteLength;
 const rv=new DataView(consumed.buffer),rows=[];let maxCoefficientError=[0n,1n];offset=0;
 for(const row of exactRows){
  const decoded=[];
  for(const q of row){
   const value=rv.getFloat32(offset,true),bits=rv.getUint32(offset,true);
   need(Number.isFinite(value),'Nonfinite coefficient');decoded.push(value);
   C.f32_scalars_decoded++;C.f32_raw_word_reads++;
   maxCoefficientError=maxQ(maxCoefficientError,err(exact32(bits),q));
   C.exact_f32_coefficient_error_checks++;offset+=4;
  }
  rows.push(decoded);
 }
 need(raw.every((v,i)=>v===consumed[i]),'Memory readback mismatch');
 weightHex=Array.from(consumed,x=>x.toString(16).padStart(2,'0')).join('');deadline();
 stage='full_laws_exact_moments_and_actual_heads';
 const massDen=256000n,meanDen=100n*massDen,secondDen=10000n*massDen;
 const varianceDen=10000n*massDen*massDen,S=10n**60n,Fden=10n*S;
 need(S%meanDen===0n,'Common objective integer scale');
 let maxMeanError=[0n,1n],maxSecondError=[0n,1n];
 for(let li=0;li<4;li++){
  const law=cfg.laws[li],p=law.p.map(BigInt),R=law.r.map(BigInt);
  const xf=[rat(p[0],4n),rat(p[1],4n),rat(p[0]*R[0],400n),rat(p[1]*R[1],400n),
   rat(p[0]*R[0]*R[0],40000n),rat(p[1]*R[1]*R[1],40000n)];
  const features=xf.map(q=>Number(q[0])/Number(q[1]));
  for(let j=0;j<6;j++)need(err(exact64(features[j]),xf[j])[0]===0n,'Feature not exactly binary64');
  const groups=new Map(),intervals=[],lawCases=[];let selected=-1,selectedF=-Infinity;
  for(let i=0;i<1446;i++){
   const dm=rootMoments[i],masses=new Map();
   for(let z=0;z<2;z++)for(const[y,n]of conditional[i][z]){
    const total=y+law.r[z];masses.set(total,(masses.get(total)||0n)+p[z]*n);
   }
   let norm=0n,mnum=0n,qnum=0n;
   for(const[y,n]of masses){
    need(y>=-403&&y<=0&&n>0n,'Complete support');const yn=BigInt(y);
    norm+=n;mnum+=yn*n;qnum+=yn*yn*n;
   }
   need(norm===massDen,'Initial law normalization');C.initial_law_tree_distributions_constructed++;
   let predictedM=0n,predictedQ=0n;
   for(let z=0;z<2;z++){
    predictedM+=p[z]*(R[z]*D+dm.d[z]);
    predictedQ+=p[z]*(R[z]*R[z]*D+2n*R[z]*dm.d[z]+dm.f[z]);
   }
   need(predictedM===mnum,'Full-law mean mismatch');C.exact_mean_comparisons_passed++;
   need(predictedQ===qnum,'Full-law second moment mismatch');C.exact_second_moment_comparisons_passed++;
   const vn=qnum*massDen-mnum*mnum;need(vn>=0n,'Negative exact variance');
   const radn=varianceDen+vn,scaled=radn*S*S,k=isqrt(scaled/varianceDen);
   C.integer_square_root_calls++;
   need(k*k*varianceDen<=scaled&&(k+1n)*(k+1n)*varianceDen>scaled,'Integer sqrt enclosure');
   C.exact_sqrt_enclosures_verified++;
   const exactSqrt=k*k*varianceDen===scaled;
   const hi=10n*mnum*(S/meanDen)+S-k,lo=hi-(exactSqrt?0n:1n);
   intervals.push([lo,hi]);const key=mnum.toString()+':'+vn.toString();
   if(groups.has(key))groups.get(key).indices.push(i);
   else groups.set(key,{m:mnum,v:vn,lo,hi,indices:[i]});
   const outputs=[];
   for(let ri=0;ri<2;ri++){
    let total=0;
    for(let j=0;j<6;j++){
     const product=rows[2*i+ri][j]*features[j];C.f64_multiplications++;
     total=total+product;C.f64_additions++;
    }
    outputs.push(total);C.f64_row_dots++;
   }
   C.f32_dual_output_head_calls++;
   const mh=outputs[0],qh=outputs[1],vh=qh-mh*mh;
   need(Number.isFinite(mh)&&Number.isFinite(qh)&&Number.isFinite(vh)&&vh>=0,'Invalid variance; clamping forbidden');
   const fh=mh-0.1*(Math.sqrt(1+vh)-1);C.binary64_objective_sqrt_calls++;
   need(Number.isFinite(fh),'Nonfinite objective');
   maxMeanError=maxQ(maxMeanError,err(exact64(mh),rat(mnum,meanDen)));
   maxSecondError=maxQ(maxSecondError,err(exact64(qh),rat(qnum,secondDen)));
   if(selected<0||fh>selectedF){selected=i;selectedF=fh;}
   lawCases.push({law_index:li,tree_index:i,mean_numerator:mnum.toString(),
    second_moment_numerator:qnum.toString(),variance_numerator:vn.toString(),
    complete_y_law_cents_mass:Array.from(masses).sort((a,b)=>a[0]-b[0]).map(([y,n])=>[y,n.toString()]),
    objective_lower_numerator:lo.toString(),objective_upper_numerator:hi.toString(),
    actual_binary64_bits_hex:outputs.concat([vh,fh]).map(bits64)});
   if((i+1)%64===0)deadline();
  }
  cases.push(lawCases);
  const ordered=Array.from(groups.values()).sort((a,b)=>cmp(a.lo,b.lo)||a.indices[0]-b.indices[0]);
  const ambiguous=[];
  for(let i=1;i<ordered.length;i++){
   if(ordered[i-1].hi<ordered[i].lo)C.distinct_moment_group_adjacent_separations_verified++;
   else ambiguous.push([ordered[i-1].indices[0],ordered[i].indices[0]]);
  }
  const orderPass=ambiguous.length===0,top=ordered[ordered.length-1];
  const best=orderPass?top.indices:[],qual=orderPass&&best.includes(selected);
  if(qual)C.f32_selected_trees_qualified++;
  let regret=null;
  if(orderPass)regret=qual?{lower_numerator:'0',upper_numerator:'0'}:{
   lower_numerator:(top.lo>intervals[selected][1]?top.lo-intervals[selected][1]:0n).toString(),
   upper_numerator:(top.hi-intervals[selected][0]).toString()};
  summaries.push({law_index:li,law_id:law.id,input_features:xf.map(show),
   distinct_mean_variance_groups:ordered.length,strict_full_order_pass:orderPass,
   unseparated_group_representatives:ambiguous,exact_global_best_tree_indices:best,
   selected_actual_f32_tree_index:selected,selected_objective_binary64_bits_hex:bits64(selectedF),
   selected_tree_is_true_global_optimum:qual,exact_regret_interval:regret});
  rankings.push(ordered.map(g=>({mean_numerator:g.m.toString(),variance_numerator:g.v.toString(),
   objective_lower_numerator:g.lo.toString(),objective_upper_numerator:g.hi.toString(),tree_indices:g.indices})));
  deadline();
 }
 stage='final_verification';
 const expected={moment_policy_nodes_constructed:1492,moment_continuation_backups:1484,
  conditional_law_reference_calls_started:2892,conditional_law_reference_calls_completed:2892,
  reference_recursive_node_visits:174956,reference_terminal_paths:131940,
  initial_law_tree_distributions_constructed:5784,exact_mean_comparisons_passed:5784,
  exact_second_moment_comparisons_passed:5784,integer_square_root_calls:5784,
  exact_sqrt_enclosures_verified:5784,f32_scalars_serialized:17352,
  f32_memory_buffer_clones:1,f32_consumption_bytes:69408,f32_scalars_decoded:17352,
  f32_raw_word_reads:17352,exact_f32_coefficient_error_checks:17352,
  f32_dual_output_head_calls:5784,f64_row_dots:11568,f64_multiplications:69408,
  f64_additions:69408,binary64_objective_sqrt_calls:5784};
 for(const[k,v]of Object.entries(expected))need(C[k]===v,'Actual count mismatch: '+k);
 need(raw.every((v,i)=>v===consumed[i]),'Consumed weights changed');deadline();
 return{schema:'hepta.moment-bank-hmm.v8-memory-result.v1',execution_id:cfg.execution_id,
  completed:true,scientific_qualification_pass:summaries.every(x=>x.strict_full_order_pass&&x.selected_tree_is_true_global_optimum),
  stage:'completed',wall_elapsed_ms:checkedElapsedMs,wall_elapsed_basis:'last_successful_cooperative_check',counters:C,expected_counters:expected,
  maximum_coefficient_error_exact:show(maxCoefficientError),
  maximum_actual_mean_error_exact:show(maxMeanError),maximum_actual_second_moment_error_exact:show(maxSecondError),
  shared_denominators:{law_mass:massDen.toString(),mean:meanDen.toString(),second_moment:secondDen.toString(),
   variance:varianceDen.toString(),objective_enclosure:Fden.toString()},
  law_summaries:summaries,tree_bank:trees,rankings,cases,f32_memory_bytes_hex:weightHex,
  limitations:{memory_bytes_only_no_files:true,python_draft_not_executed:true,native_hia_not_executed:true,
   not_real_checkpoint_edit:true,not_training_baseline_comparison:true,not_population_guarantee:true,
   process_cpu_memory_caps_not_available:true,cooperative_wall_checks_only:true}};
}catch(e){
 return{schema:'hepta.moment-bank-hmm.v8-memory-result.v1',execution_id:cfg.execution_id,
  completed:false,scientific_qualification_pass:false,stage,wall_elapsed_ms:checkedElapsedMs,wall_elapsed_basis:'last_successful_cooperative_check',
  error:String(e),counters:C,completed_law_summaries:summaries,tree_bank:trees,rankings,cases,
  f32_memory_bytes_hex:weightHex,automatic_retry_allowed:false};
}
}
