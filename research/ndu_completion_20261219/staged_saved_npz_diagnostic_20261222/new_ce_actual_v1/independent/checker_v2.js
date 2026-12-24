
return function check(trials,protocol) {
 const started=Date.now(),stats={checked_bigints:0,fraction_returns:0,gcd_iterations:0,comparisons:0,max_integer_bits:0,assertions:0};
 const results=[];
 function need(v,where){stats.assertions++;if(!v)throw Error(where);}
 function tick(){if(Date.now()-started>protocol.caps.wall_ms)throw Error("wall_cap");}
 function integer(v){if(typeof v!=="bigint")throw Error("integer_type");if(++stats.checked_bigints>protocol.caps.checked_bigints)throw Error("integer_count");const bits=(v<0n?-v:v).toString(2).length;stats.max_integer_bits=Math.max(stats.max_integer_bits,bits);if(bits>protocol.caps.integer_bits)throw Error("integer_bits");return v;}
 function add(a,b){return integer(a+b);}function sub(a,b){return integer(a-b);}function mul(a,b){return integer(a*b);}
 function gcd(a,b){a=a<0n?-a:a;if(a===0n)return b;if((b&(b-1n))===0n){const low=integer(a&(-a));stats.dyadic_gcd_shortcuts=(stats.dyadic_gcd_shortcuts||0)+1;return low<b?low:b;}while(b){stats.gcd_iterations++;const t=integer(a%b);a=b;b=t;}return a;}
 function frac(n,d=1n){integer(n);integer(d);need(d>0n,"positive_denominator");const g=gcd(n,d);if(++stats.fraction_returns>protocol.caps.fraction_returns)throw Error("fraction_count");return {n:integer(n/g),d:integer(d/g)};}
 function plus(a,b){return frac(add(mul(a.n,b.d),mul(b.n,a.d)),mul(a.d,b.d));}
 function scale(a,n,d=1n){return frac(mul(a.n,n),mul(a.d,d));}
 function minus(a,b){return plus(a,{n:-b.n,d:b.d});}
 function cmp(a,b){stats.comparisons++;const x=sub(mul(a.n,b.d),mul(b.n,a.d));return x<0n?-1:x>0n?1:0;}
 function hex(v){return v<0n?"-0x"+(-v).toString(16):"0x"+v.toString(16);}
 function rec(a){return {numerator_hex:hex(a.n),denominator_hex:hex(a.d)};}
 function parseHex(s){need(typeof s==="string"&&/^-?0x[0-9a-f]+$/.test(s),"hex_type");const v=integer(s.startsWith("-")?-BigInt(s.slice(1)):BigInt(s));need(hex(v)===s,"hex_canonical");return v;}
 function parse(r){need(r&&Object.keys(r).sort().join(",")==="denominator_hex,numerator_hex","fraction_keys");const v=frac(parseHex(r.numerator_hex),parseHex(r.denominator_hex));need(v.n===parseHex(r.numerator_hex)&&v.d===parseHex(r.denominator_hex),"fraction_canonical");return v;}
 function decimal(s){need(typeof s==="string"&&/^(0|-?[1-9][0-9]*)$/.test(s),"decimal_type");return integer(BigInt(s));}
 function eq(a,b,where){need(cmp(a,b)===0,where);}
 function identical(a,b){if(typeof a!==typeof b||a===null||b===null)return a===b;if(Array.isArray(a)||Array.isArray(b))return Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&a.every((x,i)=>identical(x,b[i]));if(typeof a==="object"){const ak=Object.keys(a).sort(),bk=Object.keys(b).sort();return ak.length===bk.length&&ak.every((k,i)=>k===bk[i]&&identical(a[k],b[k]));}return a===b;}
 function same(a,b,where){need(identical(a,b),where);}
 function interval(r){need(r&&Object.keys(r).sort().join(",")==="denominator_power,hi,lo"&&r.denominator_power===160,"interval_schema");const lo=decimal(r.lo),hi=decimal(r.hi);need(lo<=hi,"interval_order");return {lo,hi};}
 function pin(actual,ref,where){need(ref.bytes===actual.bytes&&ref.sha256===actual.sha256,where);}
 function approx(a){return Number(a.n)/Number(a.d);}
 const one=frac(1n),five=5n,den=262144n;
 need(trials.length===3,"trials");need(protocol.files.reduce((s,f)=>s+f.bytes,0)<=protocol.caps.total_input_bytes,"input_bytes");
 for(let index=0;index<trials.length;index++){
  tick();const {M,R,S}=trials[index],m=JSON.parse(M.raw),r=JSON.parse(R.raw),s=JSON.parse(S.raw),p=protocol.trials[index];
  need(m.seed===p.seed&&m.k===p.k&&r.seed===p.seed&&r.k===p.k&&s.seed===p.seed&&s.k===p.k,"seed_slot");
  need(m.schema==="hepta.new-NPZ.complete-moments.v1"&&r.schema==="hepta.new-NPZ.fixed-contamination-diagnostic.v1"&&s.schema==="hepta.new-saved-NPZ.CE-trial.v1","schemas");
  need(m.N===512&&r.N===512&&s.rows===512&&m.eta===5&&r.eta===5&&m.denominator_power===160&&r.moment_denominator_power===160,"dimensions");
  need(m.input_ids.length===512&&new Set(m.input_ids).size===512&&m.input_ids.every(Number.isSafeInteger),"ids");same(m.input_ids,r.input_ids,"robust_ids");same(m.input_ids,s.input_ids,"summary_ids");
  need(m.rows.length===512&&r.vertex_ratio_upper_bounds.length===512,"row_counts");
  same(r.epsilon,rec(frac(1n,512n)),"epsilon");need(r.context_set==="(511/512)*uniform_512+(1/512)*simplex_512"&&r.TV_ball_substitution===false&&r.contract_commit==="ab396d8e09be57bf529614f8ae3ae4ffc690695a","contract");
  pin(M,r.moment_source,"robust_moment_pin");pin(M,s.moment_source,"summary_moment_pin");pin(R,s.robust_source,"summary_robust_pin");same(m.prior_cheap_rows,r.prior_cheap_rows,"cheap_pin");
  const rows=[];let blo=0n,bhi=0n,clo=0n,chi=0n;const negative=[],positive=[],overlap=[];
  for(let i=0;i<512;i++){
   const row=m.rows[i];need(row.input_index===i&&row.identifier===m.input_ids[i],"row_alignment");const b=interval(row.baseline),c=interval(row.candidate);need(b.lo>0n&&c.lo>0n,"positive_moments");rows.push({b,c});blo=add(blo,b.lo);bhi=add(bhi,b.hi);clo=add(clo,c.lo);chi=add(chi,c.hi);
   if(c.lo>b.hi)negative.push({identifier:row.identifier,input_index:i});else if(c.hi<b.lo)positive.push({identifier:row.identifier,input_index:i});else overlap.push(i);
  }
  let maxRatio=null,maxIndices=[];
  for(let j=0;j<512;j++){
   const ratio=frac(add(mul(511n,chi),mul(512n,rows[j].c.hi)),add(mul(511n,blo),mul(512n,rows[j].b.lo)));
   eq(ratio,parse(r.vertex_ratio_upper_bounds[j]),"vertex_ratio:"+j);
   if(maxRatio===null||cmp(ratio,maxRatio)>0){maxRatio=ratio;maxIndices=[j];}else if(cmp(ratio,maxRatio)===0)maxIndices.push(j);
  }
  eq(maxRatio,parse(r.maximum_ratio_upper),"maximum_ratio");same(maxIndices,r.maximizing_root_input_indices,"maximum_indices");
  const lower=scale(minus(one,maxRatio),1n,five),rootGate=cmp(maxRatio,one)<0?true:null;
  eq(lower,parse(r.root_gain_lower_bound_without_new_log),"root_lower");
  need(r.root_strict_gate===rootGate&&r.root_envelope_status===(rootGate?"certified_strict":"not_certified_by_this_envelope"),"robust_root_gate");
  const supports={};let allHard=true;
  need(Object.keys(r.hard_supports).sort().join(",")==="MAC_delta,negative_quality_delta,pixel_delta","hard_keys");
  for(const name of ["negative_quality_delta","pixel_delta","MAC_delta"]){
   const h=r.hard_supports[name];need(h.all_signed_deltas.length===512,"hard_vector_length");let sum=frac(0n),max=null,ids=[];
   for(let j=0;j<512;j++){const x=parse(h.all_signed_deltas[j]);sum=plus(sum,x);if(max===null||cmp(x,max)>0){max=x;ids=[j];}else if(cmp(x,max)===0)ids.push(j);}
   const support=scale(plus(scale(sum,511n),scale(max,512n)),1n,den),mean=scale(sum,1n,512n),gate=support.n<=0n;
   eq(sum,parse(h.sum),"hard_sum:"+name);eq(max,parse(h.maximum),"hard_max:"+name);eq(support,parse(h.support),"hard_support:"+name);same(ids,h.maximizing_input_indices,"hard_indices:"+name);need(h.nonincrease_certified===gate,"hard_gate:"+name);
   allHard=allHard&&gate;supports[name]={sum:rec(sum),mean:rec(mean),maximum:rec(max),support:rec(support),maximizing_input_indices:ids,maximizing_input_ids:ids.map(j=>m.input_ids[j]),nonincrease:gate,display_only:{mean:approx(mean),maximum:approx(max),support:approx(support)}};
  }
  const allFour=rootGate===true&&allHard;need(r.all_four_robust_conditions_certified===allFour&&s.robust_all_four_certified===allFour&&s.robust_root_gate===rootGate,"all_robust_gates");
  eq(parse(s.robust_maximum_ratio_upper),maxRatio,"summary_ratio");eq(parse(s.robust_gain_lower),lower,"summary_lower");
  function roundedMean(lo,hi){return {lo:integer(lo/512n),hi:integer((hi+511n)/512n)};}
  const bm=roundedMean(blo,bhi),cm=roundedMean(clo,chi),sbm=interval(s.root_moment.baseline),scm=interval(s.root_moment.candidate);
  need(bm.lo===sbm.lo&&bm.hi===sbm.hi&&cm.lo===scm.lo&&cm.hi===scm.hi,"root_moment_rounding");
  const bce=interval(s.root_net_CE.baseline),cce=interval(s.root_net_CE.candidate),gain=interval(s.root_net_CE_gain),conditional=interval(s.mean_conditional_net_CE_gain);
  need(gain.lo===sub(cce.lo,bce.hi)&&gain.hi===sub(cce.hi,bce.lo),"root_gain_subtraction");
  need(s.new_root_CE_strict_increase===(gain.lo>0n)&&s.root_gain_classification===(gain.lo>0n?"strict_positive":gain.hi<=0n?"nonpositive":"unresolved"),"nominal_root_gate");
  for(const name of ["CE_upper_negative","CE_lower_nonpositive"]){const list=s.negative_rows[name];need(Array.isArray(list)&&s.negative_counts[name]===list.length,"negative_count");let prev=-1;for(const row of list){need(Number.isInteger(row.input_index)&&row.input_index>prev&&row.input_index<512&&row.identifier===m.input_ids[row.input_index],"negative_alignment");prev=row.input_index;}}
  if(overlap.length===0){same(negative,s.negative_rows.CE_upper_negative,"moment_negative_upper");same(negative,s.negative_rows.CE_lower_nonpositive,"moment_negative_lower");}
  need(m.original_trace_restored===false&&r.original_trace_restored===false&&s.original_trace_restored===false&&s.original_history_gate_released===false&&r.old_acceptance_or_selection_changed===false&&r.proposal_adopted===false&&s.proposal_adopted===false&&r.new_holdout_claimed===false,"historical_scope");
  need(r.additional_exp_log_calls===0&&r.new_Fraction_work===true&&s.new_reference_Armijo===null&&s.new_five_gate_acceptance===null,"no_new_armijo");
  results.push({seed:p.seed,k:p.k,rows:512,all_vertex_ratios_equal:512,hard_vectors_equal:3,root_ratio:rec(maxRatio),root_lower:rec(lower),root_vertex_indices:maxIndices,root_vertex_ids:maxIndices.map(j=>m.input_ids[j]),root_gate:rootGate,all_four:allFour,supports,conditional_signs_from_moment_order:{strict_negative:negative.length,strict_positive:positive.length,overlap:overlap.length,summary_negative_rows_equal:overlap.length===0},nominal_moment_rounding_equal:true,stored_root_gain_interval_subtraction_equal:true,nominal_gain:s.root_net_CE_gain,mean_conditional_gain_read_only:s.mean_conditional_net_CE_gain,display_only:{root_ratio:approx(maxRatio),root_lower:approx(lower),nominal_root_gain_lo:Number(gain.lo)/2**160,nominal_root_gain_hi:Number(gain.hi)/2**160},input_pins:[M,R,S].map(f=>({name:f.name,bytes:f.bytes,sha256:f.sha256}))});
 }
 tick();return {schema:"hepta.saved-CE-independent-rational-check.result.v1",passed:true,results,stats,wall_ms:Date.now()-started,executions:{H_start:0,model:0,AD:0,LP:0,new_exp:0,new_log:0,NPZ:0},scope_omissions:protocol.omissions};
}
