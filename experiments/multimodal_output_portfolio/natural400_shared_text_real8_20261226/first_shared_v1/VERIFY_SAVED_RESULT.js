function verifyShared(result){
const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;};
const norm=(n,d)=>{if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
const add=(a,b)=>norm(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>add(a,[-b[0],b[1]]),mul=(a,b)=>norm(a[0]*b[0],a[1]*b[1]),div=(a,b)=>norm(a[0]*b[1],a[1]*b[0]),eq=(a,b)=>a[0]*b[1]===b[0]*a[1],le=(a,b)=>a[0]*b[1]<=b[0]*a[1],abs=a=>[a[0]<0n?-a[0]:a[0],a[1]],pub=a=>({numerator:a[0].toString(),denominator:a[1].toString()});
const bh=s=>s.startsWith("-")?-BigInt("0x"+s.slice(1)):BigInt("0x"+s);
const Q=v=>v.shared_text_exact_fraction_hex_v1?norm(...v.shared_text_exact_fraction_hex_v1.map(bh)):norm(BigInt(v.fraction_numerator_decimal),BigInt(v.fraction_denominator_decimal));
const py=s=>{const m=/^(-?)0x([0-9a-f]+)\.([0-9a-f]+)p([+-]?[0-9]+)$/.exec(s);if(!m)throw Error("noncanonical float");let n=BigInt("0x"+m[2]+m[3])*(m[1]?-1n:1n),e=Number(m[4])-4*m[3].length;return e>=0?norm(n<<BigInt(e),1n):norm(n,1n<<BigInt(-e));};
const f64=w=>{if(w.bytes!==8||w.hex.length!==16)throw Error("word size");let b=BigInt("0x"+w.hex.match(/../g).reverse().join("")),e=Number((b>>52n)&2047n),m=b&((1n<<52n)-1n);if(e===2047)throw Error("nonfinite");if(e)m|=1n<<52n;const z=e?e-1075:-1074;m=(b>>63n)?-m:m;return z>=0?norm(m<<BigInt(z),1n):norm(m,1n<<BigInt(-z));};
const dot=(a,b)=>a.reduce((s,x,i)=>add(s,mul(x,b[i])),[0n,1n]),checks={};const must=(k,v)=>{checks[k]=!!v;if(!v)throw Error("Verification failed: "+k);};
must("candidate_accepted",result.passed&&result.accepted&&result.branch==="candidate");
const exact=result.construction.calls[0].return.value,rounded=result.construction.calls[1].return.value,phi=result.feature_binding.feature_words.map(r=>[...r.map(py),[1n,1n]]);
must("eight_by_seventeen_features",phi.length===8&&phi.every(r=>r.length===17)&&JSON.stringify(exact.feature_words)===JSON.stringify(result.feature_binding.feature_words)&&JSON.stringify(rounded.source_feature_words)===JSON.stringify(exact.feature_words));
let a=phi.map(r=>r.slice()),rank=0;
for(let c=0;c<17&&rank<8;c++){let p=rank;while(p<8&&a[p][c][0]===0n)p++;if(p===8)continue;[a[p],a[rank]]=[a[rank],a[p]];let d=a[rank][c];for(let j=c;j<17;j++)a[rank][j]=div(a[rank][j],d);for(let i=rank+1;i<8;i++){let f=a[i][c];for(let j=c;j<17;j++)a[i][j]=sub(a[i][j],mul(f,a[rank][j]));}rank++;}
must("independent_exact_rank8",rank===8);
const alpha=Q(exact.alpha),W=exact.matrix17x94.map(r=>r.map(Q));
must("positive_scale_and_parameter_box",alpha[0]>0n&&le(alpha,[1n,1n])&&W.length===17&&W.every(r=>r.length===94&&r.every(x=>le(abs(x),[4n,1n]))));
let products=0;for(let i=0;i<8;i++)for(let c=0;c<94;c++){const z=dot(phi[i],W.map(r=>r[c]));if(!eq(z,Q(exact.exact_logits[i][c]))||!eq(z,result.labels.labels[i]===c+33?alpha:[0n,1n]))throw Error("exact interpolation mismatch");products++;}
must("all752_exact_interpolation_logits",products===752);
const rs=rounded.edited_rows;
must("rounded1598_box",rs.length===94&&rs.every((r,i)=>r.ascii===i+33&&r.flattened_output_row===290+i&&r.weight16_words.length===16&&[...r.weight16_words,r.bias_word].map(py).every(x=>le(abs(x),[4n,1n]))));
const rows=[];let strict=0,tied=0,minActual=null,minConverted=null;
for(let i=0;i<8;i++){const r=result.decision.per_row[i],label=result.labels.labels[i],win=label-33,real=rs.map(t=>dot(phi[i],[...t.weight16_words.map(py),py(t.bias_word)]));let rm=null;
for(let c=0;c<94;c++)if(c!==win){const d=sub(real[win],real[c]);if(rm===null||le(d,rm))rm=d;}
must("converted_margin_"+i,rm[0]>0n&&eq(rm,Q(rounded.exact_margin_of_converted_words[i])));if(minConverted===null||le(rm,minConverted))minConverted=rm;
const actual=r.actual_F64_logits_word_hex.map(py);let am=null;for(let c=0;c<94;c++)if(c!==win){const d=sub(actual[win],actual[c]);if(am===null||le(d,am))am=d;}
must("actual94_F64_margin_"+i,actual.length===94&&am[0]>0n&&eq(am,Q(r.actual_F64_logits_margin))&&r.desired_code===label);if(minActual===null||le(am,minActual))minActual=am;
const before=r.original_text.hex.match(/../g).map(x=>parseInt(x,16)),after=r.candidate_text.hex.match(/../g).map(x=>parseInt(x,16));
must("actual_hard_text_support_"+i,before.length===after.length&&after[1]===label&&before.every((x,j)=>j===1||x===after[j]));
for(const typ of ["original","candidate"]){const q=r[typ+"_quality"].per_modality.map(Q),sum=q.reduce(add,[0n,1n]),min=q.reduce((x,y)=>le(x,y)?x:y),joint=add(mul(sum,[1n,8n]),mul(min,[1n,2n]));must(typ+"_quality_formula_"+i,eq(joint,Q(r[typ+"_quality"].joint))&&eq(joint,Q(r[typ+"_gross"])));}
const fee=Q(r.candidate_fees.external_total_fee);must("unchanged_fee_and_net_"+i,eq(sub(Q(r.candidate_gross),fee),Q(r.candidate_net))&&eq(sub(Q(r.original_gross),fee),Q(r.original_net))&&eq(fee,Q(r.exact_prediction.fee))&&eq(Q(r.exact_prediction.net),Q(r.candidate_net)));
const delta=sub(Q(r.candidate_gross),Q(r.original_gross));must("nondecreasing_row_"+i,delta[0]>=0n&&eq(Q(r.candidate_quality.per_modality[0]),Q(r.exact_prediction.text_q))&&eq(Q(r.original_quality.per_modality[0]),Q(r.exact_prediction.old_text_q))&&r.candidate_quality.per_modality.slice(1).every((v,j)=>eq(Q(v),Q(r.original_quality.per_modality[j+1]))));
delta[0]>0n?strict++:tied++;rows.push({bank_index:r.bank_index,label,old_text_quality:pub(Q(r.original_quality.per_modality[0])),new_text_quality:pub(Q(r.candidate_quality.per_modality[0])),gross_gain:pub(delta),physical_margin:pub(am),converted_real_margin:pub(rm)});}
const g=result.decision.strict_interval_gate;
must("real_CE_three_original_enclosure_inequalities",le(mul(Q(g.new_moment_upper),Q(g.e_to_4delta_upper)),Q(g.old_moment_lower))&&le(Q(g.new_moment_upper),Q(g.historical_moment_lower))&&le(Q(g.new_moment_upper),Q(g.e_to_minus4baseline_lower)));
const gain=sub(f64(result.candidate_ce_word),f64(result.current_ce_word)),gainB=sub(f64(result.candidate_ce_word),f64(result.fixed_historical_B_word));
must("reported_CE_NDU_gain_and_B",gain[0]>0n&&gainB[0]>0n&&eq(f64(result.candidate_ce_word),f64(result.candidate_ndu_word)));
const blocks=Object.entries(result.owner_change.blocks);
must("seventeen_blocks_edit_scope",blocks.length===17&&blocks.reduce((s,[,v])=>s+v.changed_words,0)===190&&blocks.every(([n,v])=>v.unselected_changed_words===0&&(n==="head_w0"||n==="head_b0"||v.changed_words===0))&&Object.values(result.selected_parameters).reduce((s,v)=>s+v.words,0)===825327);
return{schema:"hepta.shared-text.real8.independent-saved-word-check.v1",checks,all_passed:Object.values(checks).every(Boolean),rank,checked_exact_logits:products,checked_physical_logits:752,edited_words:190,allowed_words:1598,parameter_words:825327,strict_rows:strict,tied_rows:tied,rows,scale:pub(alpha),minimum_actual_F64_margin:pub(minActual),minimum_exact_converted_margin:pub(minConverted),CE_gain:pub(gain),CE_gain_over_B:pub(gainB),scientific_kernel_calls:0,claim_scope:"Independent BigInt checks on saved exact/F64 words and original enclosure endpoints; no new model, C0, exp/log or BLAS evaluation. Does not infer generalization or native float32 stability."};
}
