function checkSavedRecords(pack,H){
const{need,rat,error,larger,show,qeq,exact64Hex,number64}=H;
const R=pack.result,cfg=pack.config,massDen=256000n,meanDen=25600000n,secondDen=2560000000n,varDen=655360000000000n,S=10n**60n,Fden=10n*S;
need(JSON.stringify(R.shared_denominators)===JSON.stringify({law_mass:massDen.toString(),mean:meanDen.toString(),second_moment:secondDen.toString(),variance:varDen.toString(),objective_enclosure:Fden.toString()}),'shared denominators');
const out={records:0,saved_mass_entries:0,saved_law_integer_mean_checks:0,saved_law_integer_second_moment_checks:0,saved_variance_identity_checks:0,saved_objective_enclosure_certificates:0,saved_binary64_words_checked:0,ranking_covered_trees:0,ranking_groups:0,strict_adjacent_separations:0,law_summaries:[]};
let maxMean=[0n,1n],maxSecond=[0n,1n];
for(let li=0;li<4;li++){
const cases=pack.cases[li],ranking=pack.rankings[li],summary=R.law_summaries[li],law=cfg.laws[li];
need(cases.length===1446,'case coverage '+li);
need(summary.law_index===li&&summary.law_id===law.id,'law identity');
need(JSON.stringify(ranking.summary)===JSON.stringify(summary),'summary exact equality');
need(JSON.stringify(ranking.shared_denominators)===JSON.stringify(R.shared_denominators),'ranking denominators');
const p=law.p.map(BigInt),r=law.r.map(BigInt);
const xf=[rat(p[0],4n),rat(p[1],4n),rat(p[0]*r[0],400n),rat(p[1]*r[1],400n),rat(p[0]*r[0]*r[0],40000n),rat(p[1]*r[1]*r[1],40000n)];
need(summary.input_features.length===6,'features length');
for(let j=0;j<6;j++)need(qeq(xf[j],[BigInt(summary.input_features[j].numerator),BigInt(summary.input_features[j].denominator)]),'feature law binding');
let selected=-1,selectedF=-Infinity;
const momentKeys=new Set();
for(let i=0;i<cases.length;i++){
const c=cases[i];need(c.law_index===li&&c.tree_index===i,'unique sequential record identity');
let norm=0n,mn=0n,qn=0n,lastY=-Infinity;
need(Array.isArray(c.complete_y_law_cents_mass)&&c.complete_y_law_cents_mass.length>0,'saved law nonempty');
for(const[y,ns]of c.complete_y_law_cents_mass){
need(Number.isInteger(y)&&y>=-403&&y<=0&&y>lastY,'support sorted unique range');lastY=y;
need(/^[1-9][0-9]*$/.test(ns),'positive integer mass');const n=BigInt(ns),yn=BigInt(y);
norm+=n;mn+=yn*n;qn+=yn*yn*n;out.saved_mass_entries++;
}
need(norm===massDen,'saved normalization');
need(mn===BigInt(c.mean_numerator),'saved mean');out.saved_law_integer_mean_checks++;
need(qn===BigInt(c.second_moment_numerator),'saved second moment');out.saved_law_integer_second_moment_checks++;
const vn=qn*massDen-mn*mn;need(vn>=0n&&vn===BigInt(c.variance_numerator),'saved variance');out.saved_variance_identity_checks++;
const lo=BigInt(c.objective_lower_numerator),hi=BigInt(c.objective_upper_numerator);
const k=10n*mn*(S/meanDen)+S-hi,scaled=(varDen+vn)*S*S;
need(k>=0n&&k*k*varDen<=scaled&&(k+1n)*(k+1n)*varDen>scaled,'saved sqrt enclosure certificate');
need(lo===hi-(k*k*varDen===scaled?0n:1n),'saved objective interval width');out.saved_objective_enclosure_certificates++;
need(c.actual_binary64_bits_hex.length===4,'actual output word count');
const bits=c.actual_binary64_bits_hex,nums=bits.map(number64);for(const b of bits)exact64Hex(b);
need(nums.every(Number.isFinite)&&nums[2]>=0,'actual outputs finite and nonnegative variance');out.saved_binary64_words_checked+=4;
maxMean=larger(maxMean,error(exact64Hex(bits[0]),rat(mn,meanDen)));maxSecond=larger(maxSecond,error(exact64Hex(bits[1]),rat(qn,secondDen)));
if(selected<0||nums[3]>selectedF){selected=i;selectedF=nums[3];}
momentKeys.add(c.mean_numerator+':'+c.variance_numerator);out.records++;
}
const covered=new Set(),seenMoments=new Set();
for(let gi=0;gi<ranking.groups.length;gi++){
const g=ranking.groups[gi],key=g.mean_numerator+':'+g.variance_numerator;
need(!seenMoments.has(key)&&momentKeys.has(key),'unique ranking moment group');seenMoments.add(key);
need(g.tree_indices.length>0,'empty group');let previous=-1;
for(const idx of g.tree_indices){need(Number.isInteger(idx)&&idx>=0&&idx<1446&&idx>previous&&!covered.has(idx),'ranking unique ordered indices');previous=idx;covered.add(idx);const c=cases[idx];
need(c.mean_numerator===g.mean_numerator&&c.variance_numerator===g.variance_numerator&&c.objective_lower_numerator===g.objective_lower_numerator&&c.objective_upper_numerator===g.objective_upper_numerator,'ranking binds exact case');out.ranking_covered_trees++;}
if(gi){need(BigInt(ranking.groups[gi-1].objective_upper_numerator)<BigInt(g.objective_lower_numerator),'strict adjacent separation');out.strict_adjacent_separations++;}
out.ranking_groups++;
}
need(covered.size===1446&&seenMoments.size===momentKeys.size&&summary.distinct_mean_variance_groups===ranking.groups.length,'full ranking coverage');
const top=ranking.groups[ranking.groups.length-1].tree_indices;
need(JSON.stringify(top)===JSON.stringify(summary.exact_global_best_tree_indices),'exact optimum set');
need(summary.strict_full_order_pass===true&&summary.unseparated_group_representatives.length===0,'order pass');
need(summary.selected_actual_f32_tree_index===selected&&summary.selected_objective_binary64_bits_hex===cases[selected].actual_binary64_bits_hex[3],'saved actual argmax');
need(top.includes(selected)&&summary.selected_tree_is_true_global_optimum===true,'selected optimum membership');
need(summary.exact_regret_interval.lower_numerator==='0'&&summary.exact_regret_interval.upper_numerator==='0','exact zero regret');
out.law_summaries.push({law_index:li,law_id:law.id,case_count:cases.length,group_count:ranking.groups.length,selected_tree_index:selected,exact_best_tree_indices:top,top_interval:{lower:ranking.groups.at(-1).objective_lower_numerator,upper:ranking.groups.at(-1).objective_upper_numerator},selected_saved_output_bits:cases[selected].actual_binary64_bits_hex});
}
need(JSON.stringify(show(maxMean))===JSON.stringify(R.maximum_actual_mean_error_exact),'maximum saved mean error');
need(JSON.stringify(show(maxSecond))===JSON.stringify(R.maximum_actual_second_moment_error_exact),'maximum saved second moment error');
need(out.strict_adjacent_separations===R.counters.distinct_moment_group_adjacent_separations_verified,'separation total');
out.maximum_saved_mean_error_exact=show(maxMean);out.maximum_saved_second_moment_error_exact=show(maxSecond);
out.pass=true;out.new_head_calls=0;out.new_environment_references=0;out.integer_square_root_solver_calls=0;out.new_policy_execution=0;
return out;
}
