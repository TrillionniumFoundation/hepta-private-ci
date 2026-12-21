/* Root independent rational LP reception; data only, no producer/solver/model import. */
function receiveSavedLP(I,H){
const begin=Date.now();let checks=0,products=0;
function ok(v,m){checks++;if(!v)throw Error(m);if(checks>500000||Date.now()-begin>60000)throw Error("independent metadata budget");}
const Z={n:0n,d:1n},O={n:1n,d:1n};
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){const r=a%b;a=b;b=r;}return a;}
function q(n,d=1n){n=BigInt(n);d=BigInt(d);ok(d!==0n,"denominator");if(!n)return Z;if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return{n:n/g,d:d/g};}
function add(a,b){return !a.n?b:!b.n?a:q(a.n*b.d+b.n*a.d,a.d*b.d);}
function neg(a){return a.n?{n:-a.n,d:a.d}:Z;}function sub(a,b){return add(a,neg(b));}
function mul(a,b){products++;return a.n&&b.n?q(a.n*b.n,a.d*b.d):Z;}
function div(a,b){ok(b.n!==0n,"division");return q(a.n*b.d,a.d*b.n);}
function cmp(a,b){const v=a.n*b.d-b.n*a.d;return v<0n?-1:v>0n?1:0;}
function eq(a,b){return a.n===b.n&&a.d===b.d;}function abs(a){return a.n<0n?neg(a):a;}
function sum(a){return a.reduce(add,Z);}function max(a){return a.reduce((x,y)=>cmp(x,y)>=0?x:y,Z);}
function pair(a){return[a.n.toString(),a.d.toString()];}
function frac(a){ok(Array.isArray(a)&&a.length===2&&a.every(x=>typeof x==="string"),"rational pair");return q(a[0],a[1]);}
function match(a,b,m){ok(eq(a,frac(b)),m);}function matchList(a,b,m){ok(a.length===b.length,m+" length");a.forEach((v,i)=>match(v,b[i],m+" "+i));}
function same(a,b){if(a===b)return true;if(a===null||b===null||typeof a!=="object"||typeof b!=="object"||Array.isArray(a)!==Array.isArray(b))return false;const ks=Object.keys(a);return ks.length===Object.keys(b).length&&ks.every(k=>Object.hasOwn(b,k)&&same(a[k],b[k]));}
function p2(e){return e>=0?q(1n<<BigInt(e)):q(1n,1n<<BigInt(-e));}
function exponent(a){ok(a.n>0n,"positive log");let e=a.n.toString(2).length-a.d.toString(2).length;if(cmp(a,p2(e))<0)e--;return e;}
function ceil2(a){if(!a.n)return{value:O,e:0};let e=exponent(a);if(cmp(a,p2(e))>0)e++;return{value:p2(e),e};}
function hex(b){let s="";for(let i=0;i<8;i++)s+=Number((b>>BigInt(8*i))&255n).toString(16).padStart(2,"0");return s;}
function bits(s){ok(/^[0-9a-f]{16}$/.test(s),"F64 word");let b=0n;for(let i=7;i>=0;i--)b=(b<<8n)|BigInt(parseInt(s.slice(2*i,2*i+2),16));return b;}
function from(b){const e=Number((b>>52n)&2047n),m=b&((1n<<52n)-1n);ok(e!==2047,"finite F64");if(!e&&!m)return Z;const sig=e?(1n<<52n)+m:m,p=e?e-1075:-1074,v=p>=0?q(sig<<BigInt(p)):q(sig,1n<<BigInt(-p));return b>>63n?neg(v):v;}
function words(s,n){ok(typeof s==="string"&&s.length===16*n,"full vector");const b=Array.from({length:n},(_,i)=>bits(s.slice(16*i,16*i+16)));return{bits:b,values:b.map(from)};}
function floorBits(a){ok(a.n>=0n,"nonnegative rounding");if(!a.n)return 0n;const e=exponent(a);ok(e<=1023,"finite rounding");const k=e>=-1022?52-e:1074,sig=k>=0?(a.n<<BigInt(k))/a.d:a.n/(a.d<<BigInt(-k));return e< -1022?sig:(BigInt(e+1023)<<52n)+sig-(1n<<52n);}
function nearBits(a){if(!a.n)return 0n;const v=abs(a),lo=floorBits(v),hi=lo+1n,c=cmp(sub(v,from(lo)),sub(from(hi),v));let b=c<0?lo:c>0?hi:lo&1n?hi:lo;if(a.n<0n)b|=1n<<63n;return b;}
function exactHex(a){const b=nearBits(a);ok(eq(from(b),a),"exactly representable");return hex(b);}
function down(b){return(b&((1n<<63n)-1n))===0n?(1n<<63n)+1n:b>>63n?b+1n:b-1n;}
function dot(a,b){ok(a.length===b.length,"dot shape");let s=Z;for(let i=0;i<a.length;i++)s=add(s,mul(a[i],b[i]));return s;}
ok(eq(from(bits("000000000000f03f")),O)&&eq(from(1n),p2(-1074)),"normal/subnormal identity");
ok(hex(nearBits(q(1n,10n)))==="9a9999999999b93f"&&hex(floorBits(q(1n,10n)))==="999999999999b93f","ordinary nearest/directed conversion");
ok(eq(add(q(1n,3n),q(1n,6n)),q(1n,2n)),"ordinary rational addition");

ok(I.files.length===8,"eight actual files");const fm=new Map();let byteTotal=0;
for(const f of I.files){ok(!fm.has(f.name),"unique file");fm.set(f.name,f);byteTotal+=f.bytes;
 if(f.name==="COEFFICIENTS.f64le"){ok(/^[0-9a-f]{768}$/.test(f.hex)&&f.bytes===384,"full binary");const b=Uint8Array.from(f.hex.match(/../g).map(x=>parseInt(x,16))),head=H.utf8("blob 384\0"),all=new Uint8Array(head.length+b.length);all.set(head);all.set(b,head.length);ok(H.sha256(b)===f.sha256&&H.sha1(all)===f.git_blob,"binary full identity");}
 else{const p=H.pinText(f.text);["bytes","sha256","git_blob"].forEach(k=>ok(p[k]===f[k],"actual text pin "+k));}}
ok(byteTotal===590555,"all actual bytes");
for(const [key,pin] of Object.entries(I.original_pins)){const p=H.pinText(I[key]);["bytes","sha256","git_blob"].forEach(k=>ok(p[k]===pin[k],"original input identity"));}
const get=n=>JSON.parse(fm.get(n).text),P=JSON.parse(I.proposal_text),M=JSON.parse(I.previous_model_text);
const S=get("LP_SYSTEM.json"),N=get("NUMERICAL.json"),C=get("CERTIFICATE.json"),R=get("RESULT.json"),T=get("RUNTIME.json"),ADM=get("ADMISSION.json"),MAN=get("ARTIFACT_MANIFEST.json");
for(const f of MAN.files){ok(fm.has(f.name),"manifest path");["bytes","sha256","git_blob"].forEach(k=>ok(fm.get(f.name)[k]===f[k],"manifest full pin"));}
ok(MAN.files.length===7&&MAN.payload_bytes===589114&&MAN.publication_complete===true,"complete original manifest");
ok(I.terminal.state==="succeeded"&&I.terminal.exit_code===0&&!I.terminal.cancelled&&!I.terminal.timed_out&&I.terminal.output_complete===true,"actual terminal");
ok(R.data_task_normal&&R.fixed_menu_completed&&R.numerical_candidate_available&&N.status===0&&N.success&&N.solver_calls===1&&N.method==="highs-ds"&&N.scipy_version==="1.17.0"&&N.numpy_version==="1.26.4","normal fixed LP");
ok(N.only_expected_option_forwarding_warning&&N.eligible_finite_numerical_primal&&N.warnings.length===1,"eligible options");
ok(N.warnings[0].category==="OptimizeWarning"&&N.warnings[0].message==="Unrecognized options detected: {'threads': 1, 'parallel': False, 'small_matrix_value': 1e-12}. These will be passed to HiGHS verbatim.","exact warning");
ok(same(N.options,{disp:false,dual_feasibility_tolerance:1e-10,maxiter:10000,parallel:false,presolve:true,primal_feasibility_tolerance:1e-10,simplex_dual_edge_weight_strategy:"steepest-devex",small_matrix_value:1e-12,threads:1,time_limit:4}),"fixed solver options");
ok(N.official_python_wrapper_identities.length===2&&N.official_python_wrapper_identities[0].sha256==="e3dd49b7bf9809018a3346109d681d32961854a67cb4100f0c509d5fdfb5bc63"&&N.official_python_wrapper_identities[1].sha256==="c15a943a0985bf716d84b93719d0b2f572e698373655ab0258614b4b2ab67303","actual wrapper identities");
ok(ADM.normal&&ADM.input_sha256==="777d786718e6afb7d5a2f70f547d30af21d24356347c3ff178b5c73a6b2ca9f9"&&ADM.source.git_blob==="31ede930ab32a1a48a7f4a9824b8bf76efbf4330","admitted source/input");
ok(same(ADM.runtime.affinity,[0])&&ADM.runtime.nice===15&&same(ADM.runtime.cgroup_values,{"cpu.max":"100000 100000","memory.max":"1073741824","memory.swap.max":"0"}),"native resource values");
ok(R.thetaF===null&&!R.actual_candidate_accepted&&R.model_VJP_codec_calls===0&&R.heldout_reads===0&&R.objective_arms===0,"scope");
const unique=words(P.basis.unique_coefficient_matrix_f64_hex,2304).values;ok(S.unique_A_f64_hex===P.basis.unique_coefficient_matrix_f64_hex,"same original A");
const rows=P.model.scientific_quality_rows;ok(rows.length===96&&P.basis.basis.length===48,"original domain");
const laws=[rows[0].law,rows[32].law,rows[64].law];ok(new Set(laws).size===3,"three original laws");
const A=[],D=[],DB=[],red=[],labels=[],floors=new Map();
for(let i=0;i<96;i++){
 const r=rows[i],ctx=Math.floor((i%32)/4),m=i%4,law=laws[Math.floor(i/32)],ix=m===0?null:6*ctx+2*(m-1)+(i>=64?1:0);
 ok(r.ordinal===i&&r.context===ctx&&r.modality===m&&r.law===law&&r.unique_gradient_row===ix&&r.original_scientific_row_retained,"same row map");
 const quality=frac(r.baseline_quality),kappa=frac(r.kappa),d=sub(kappa,quality),k=ctx+":"+m;
 ok(cmp(quality,Z)>=0&&cmp(quality,O)<=0&&cmp(kappa,Z)>=0&&cmp(kappa,O)<=0,"quality domain");
 if(floors.has(k))ok(eq(floors.get(k),kappa),"same kappa");else floors.set(k,kappa);match(d,r.signed_exact_target_deficit,"signed deficit");
 const b=words(r.represented_deficit_f64_hex,1),db=b.values[0];ok(cmp(db,d)>=0&&cmp(from(down(b.bits[0])),d)<0,"least upward F64");
 const a=ix===null?Array(48).fill(Z):unique.slice(48*ix,48*(ix+1)),mag=max(a.map(abs)),zero=cmp(db,neg(mag))<=0;
 ok(zero===r.solver_zero_replacement&&zero===r.redundant_on_L1_ball_and_nonnegative_t,"exact redundant criterion");match(mag,r.row_coefficient_linf_exact,"row norm");match(sub(db,d),r.upward_representation_error,"upward error");
 ok(r.fine_uses_continuous_proposal_only===(i>=32&&i<64),"fine proposal law");if(m===0)ok(eq(quality,O)&&eq(kappa,O)&&zero,"text equality");
 A.push(a);D.push(d);DB.push(db);red.push(zero);labels.push({ordinal:i,law,context:ctx,modality:m,unique_gradient_row:ix,zero_solver_replacement:zero,kappa:pair(kappa),original_quality:pair(quality)});
}
ok(same(labels,S.scientific_quality_positions)&&same(labels,C.quality_positions),"quality labels");
const t0=max(D),tb0=max(DB),ce=ceil2(tb0),gamma=ce.value,tau0=div(tb0,gamma);
match(gamma,S.gamma_original_units,"gamma");ok(S.gamma_f64_hex===exactHex(gamma)&&S.gamma_pow2_exponent===ce.e,"gamma words");ok(S.tau0_f64_hex===exactHex(tau0)&&cmp(tau0,q(1n,2n))>0&&cmp(tau0,O)<=0,"scaled anchor");
match(t0,S.original_t0_exact,"t0");match(tb0,S.original_t0_upper_F64,"tbar0");matchList(D,S.exact_signed_d,"signed RHS");matchList(DB,S.upper_F64_d,"upper RHS");
ok(S.scaled_unique_A_f64_hex===unique.map(x=>exactHex(div(x,gamma))).join(""),"scaled A words");
const G=[],rhs=[],scales=[],small=[],savedG=words(S.G_f64_hex,195*97),savedH=words(S.h_f64_hex,195),threshold=from(bits(S.small_matrix_value_f64_hex));
ok(eq(threshold,from(nearBits(q(1n,1000000000000n)))),"small threshold");
for(let i=0;i<195;i++){
 let raw=Array(97).fill(Z),b=Z,label;
 if(i<96){label=["signed_quality",i];if(!red[i]){const a=A[i].map(v=>div(v,gamma));raw=a.concat(a.map(neg),[O]);b=div(DB[i],gamma);}}
 else if(i<192){raw[i-96]=O;label=["nonnegative_part",i-96];}
 else if(i===192){raw=Array(96).fill(neg(O)).concat([Z]);b=neg(O);label=["coefficient_l1",0];}
 else if(i===193){raw[96]=O;label=["tau_nonnegative",0];}
 else{raw[96]=neg(O);b=neg(tau0);label=["tau_upper",0];}
 const peak=max(raw.map(abs)),ceiling=ceil2(peak),scale=ceiling.value,row=raw.map(x=>div(x,scale)),v=div(b,scale),d=S.row_descriptions[i];
 ok(d.ordinal===i&&same(d.label,label)&&d.pow2_exponent===ceiling.e,"row description");match(scale,d.divisor,"row divisor");
 ok(d.divisor_f64_hex===exactHex(scale)&&d.unscaled_infinity_norm_f64_hex===exactHex(peak),"scale bits");
 for(let j=0;j<97;j++){ok(hex(savedG.bits[97*i+j])===exactHex(row[j]),"all G bytes");if(row[j].n&&cmp(abs(row[j]),threshold)<=0)small.push([i,j]);}
 ok(hex(savedH.bits[i])===exactHex(v),"all RHS bytes");ok(cmp(mul(row[96],tau0),v)>=0,"anchor per row");G.push(row);rhs.push(v);scales.push(scale);
}
ok(S.rows===195&&S.variables===97&&S.objective_f64_hex===Array(96).fill(exactHex(Z)).concat([exactHex(O)]).join(""),"objective/dimensions");
ok(S.scipy_bounds==="97 copies of (None,None)"&&S.inequality==="G*x >= h; scipy receives -G*x <= -h","same solver representation");
ok(same(small,S.nonzero_scaled_entries_at_or_below_small_matrix_value)&&S.small_entries_removed_by_this_producer===0,"all small entries");ok(same(red.flatMap((v,i)=>v?[i]:[]),S.zero_replaced_quality_rows),"all redundant row positions");

const x=words(N.x.f64_hex,97);ok(N.x.available&&N.x.finite,"full finite raw candidate");
const residual=G.map((row,i)=>sub(dot(row,x.values),rhs[i])),rawMin=residual.reduce((a,b)=>cmp(a,b)<=0?a:b);
matchList(residual,C.raw_scaled_primal.scaled_195_residuals_exact,"195 raw exact residuals");match(rawMin,C.raw_scaled_primal.minimum_residual_exact,"minimum raw residual");ok(C.raw_scaled_primal.all_195_full_represented_rows_pass===(cmp(rawMin,Z)>=0),"raw flag");
const positive=x.values.slice(0,96).map(v=>v.n>0n?v:Z),positiveSum=sum(positive),norm=cmp(positiveSum,O)>0?positiveSum:O,targets=positive.map(v=>div(v,norm)),partBits=targets.map(floorBits),parts=partBits.map(from);
ok(C.cleanup.raw_parts_f64_hex===N.x.f64_hex.slice(0,1536)&&C.cleanup.clipped_parts_f64_hex===positive.map(exactHex).join(""),"raw/clipped bytes");match(positiveSum,C.cleanup.raw_positive_sum,"raw positive sum");match(norm,C.cleanup.normalizer,"cleanup normalizer");
ok(C.cleanup.downward_parts_f64_hex===partBits.map(hex).join("")&&C.cleanup.directed_conversion_proofs.length===96,"directed complete vector");
for(let i=0;i<96;i++){const p=C.cleanup.directed_conversion_proofs[i];ok(p.index===i,"proof index");match(targets[i],p.exact_target,"cleanup target");match(parts[i],p.represented,"cleanup represented");match(from(partBits[i]+1n),p.next_up,"next float");ok(cmp(parts[i],targets[i])<=0&&cmp(targets[i],from(partBits[i]+1n))<0,"greatest directed binary64");}
const partSum=sum(parts);ok(cmp(partSum,O)<=0,"part simplex");match(partSum,C.cleanup.exact_part_sum,"part sum");
const cb=Array.from({length:48},(_,j)=>nearBits(sub(parts[j],parts[j+48]))),c=cb.map(from),cHex=cb.map(hex).join(""),l1=sum(c.map(abs));
ok(cHex===C.cleanup.coefficients_f64_hex&&cHex===fm.get("COEFFICIENTS.f64le").hex,"exact384 coefficient bytes");ok(cmp(l1,O)<=0,"actual coefficient L1");match(l1,C.cleanup.exact_coefficient_l1,"coefficient L1 report");
const old=words(P.coefficient_cleanup.coefficients_f64_hex,48).values,oldChanges=A.map(r=>dot(r,old)),changes=A.map(r=>dot(r,c));
ok(cmp(sum(old.map(abs)),O)<=0,"old coefficient domain");matchList(oldChanges,M.exact_model_check.quality_changes_exact,"prior independently received primal");matchList(oldChanges,C.previous_quality_changes_exact,"old primal witness");matchList(changes,C.candidate.quality_changes_exact,"all96 new changes");
const ot=max(D.map((v,i)=>sub(v,oldChanges[i]))),otb=max(DB.map((v,i)=>sub(v,oldChanges[i]))),nt=max(D.map((v,i)=>sub(v,changes[i]))),ntb=max(DB.map((v,i)=>sub(v,changes[i])));
match(nt,C.candidate.t_required_exact_rhs,"new exact elasticity");match(ntb,C.candidate.t_required_upper_F64_rhs,"new upper elasticity");match(div(nt,gamma),C.candidate.tau_required_exact_rhs,"exact tau");match(div(ntb,gamma),C.candidate.tau_required_upper_F64_rhs,"upper tau");
matchList(changes.map((v,i)=>sub(add(v,nt),D[i])),C.candidate.quality_row_residuals_at_required_exact_t,"all exact t residuals");matchList(changes.map((v,i)=>sub(add(v,ntb),DB[i])),C.candidate.quality_row_residuals_at_required_upper_F64_t,"all upper t residuals");
ok(C.candidate.exact_required_zero===(nt.n===0n)&&C.candidate.upper_F64_required_zero===(ntb.n===0n),"zero is not rounded");
const flags={exact_rhs_original_t_bound_pass:cmp(nt,t0)<=0,upper_F64_rhs_original_t_bound_pass:cmp(ntb,tb0)<=0};ok(same(flags,R.candidate_proxy_flags),"proxy flags");

const margSection=N.sections.ineqlin.marginals;ok(margSection.available&&margSection.finite&&C.weak_dual_marginals_available,"full weak dual marginal availability");
const marg=words(margSection.f64_hex,195).values,rw=Array.from({length:96},(_,i)=>red[i]?Z:div(marg[i].n<0n?neg(marg[i]):Z,scales[i])),rws=sum(rw),dn=cmp(rws,O)>0?rws:O,w=rw.map(v=>div(v,dn)),ws=sum(w);
matchList(rw,C.raw_quality_dual_weights,"raw dual weights");match(dn,C.weak_dual_normalizer,"dual normalizer");matchList(w,C.weak_dual_weights,"dual weights");match(ws,C.weak_dual_weights_sum,"dual simplex");ok(w.every(v=>v.n>=0n)&&cmp(ws,O)<=0,"weak dual feasible");
const atw=Array.from({length:48},(_,j)=>dot(w,A.map(row=>row[j]))),z=max(atw.map(abs)),wd=dot(w,D),wdb=dot(w,DB),lo=max([sub(wd,z)]),lob=max([sub(wdb,z)]);
matchList(atw,C.weak_dual_A_transpose_weights,"all48 transpose weights");match(z,C.weak_dual_z,"dual infinity norm");match(wd,C.weak_dual_weighted_exact_d,"weighted exact deficit");match(wdb,C.weak_dual_weighted_upper_F64_d,"weighted upper deficit");
const up=[["zero_anchor",t0],["previous_cleaned_coefficient",ot],["new_cleaned_coefficient",nt]],upb=[["zero_anchor",tb0],["previous_cleaned_coefficient",otb],["new_cleaned_coefficient",ntb]];
function best(a){return a.reduce((x,y)=>cmp(x[1],y[1])<=0?x:y);}
for(const [a,b] of [[up,C.all_exact_primal_upper_witnesses],[upb,C.all_upper_F64_primal_upper_witnesses]]){ok(a.length===b.length,"all upper witnesses");a.forEach(([label,v],i)=>{ok(label===b[i][0],"upper witness label");match(v,b[i][1],"upper witness exact value");});}
const [label,hi]=best(up),[labelb,hib]=best(upb);ok(cmp(lo,hi)<=0&&cmp(lob,hib)<=0,"nonempty independent intervals");
matchList([lo,hi],C.original_exact_model_optimum_interval,"exact model interval");matchList([lob,hib],C.upper_F64_model_optimum_interval,"upper model interval");
matchList([lo,hi],R.original_model_gap,"result exact interval");matchList([lob,hib],R.upper_F64_model_gap,"result upper interval");
match(sub(hi,lo),C.original_exact_model_gap_upper,"exact gap");match(sub(hib,lob),C.upper_F64_model_gap_upper,"upper gap");
ok(label===C.original_exact_upper_witness&&labelb===C.upper_F64_upper_witness,"best witnesses");
const errors=DB.map((v,i)=>sub(v,D[i]));ok(errors.every(v=>v.n>=0n),"all upper errors nonnegative");matchList(errors,C.rhs_upward_errors,"all96 upward errors");match(max(errors),C.maximum_rhs_upward_error,"maximum upward error");
ok(C.exact_zero_gap_is_the_only_exact_optimality_claim_for_this_represented_model===eq(lo,hi),"exact optimality flag not rounded");ok(!C.infeasible_neural_or_true_quality_claimed&&!C.real_neural_quality_gates_or_thetaF_evaluated&&!C.VJP_norm_Gram_and_full_direction_origin_reproved&&C.actual_endpoints_are_a_separate_frozen_followup_not_performed_here,"honest original scope");
ok(C.old_reference_coefficients_f64_hex===P.coefficient_cleanup.coefficients_f64_hex,"original old coefficient bytes");
ok(R.work.unique_A_words===2304&&R.work.scientific_quality_rows===96&&R.work.scaled_matrix_entries_scanned===18915&&R.work.raw_primal_products===18915&&R.work.previous_primal_products===4608&&R.work.new_primal_products===4608&&R.work.weak_dual_products===4800&&R.work.cleanup_part_words===96&&R.work.rational_multiply_terms===32931&&R.work.solver_calls===1,"producer work counts");
ok(same(T.work,R.work)&&T.cpu_seconds>0&&T.cpu_seconds<12&&T.wall_seconds>0&&T.wall_seconds<20&&T.peak_rss_bytes<=1073741824,"measured original resources");
return{schema:"root-independent-saved-lp-rational-reception.v1",normal:true,checks,exact_multiplications:products,wall_ms:Date.now()-begin,input_bytes:byteTotal,full_original_96_row_mapping_verified:true,all_195_by_97_matrix_words_and_rhs_verified:true,all_96_directed_parts_and_48_coefficient_bytes_verified:true,coefficient_l1:pair(l1),old_model_upper:pair(ot),new_model_elasticity:pair(nt),original_model_optimum_interval:[pair(lo),pair(hi)],upper_F64_model_optimum_interval:[pair(lob),pair(hib)],exact_optimality_proved:eq(lo,hi),raw_solver_all195_exact_feasible:cmp(rawMin,Z)>=0,raw_solver_minimum_residual:pair(rawMin),new_coefficients_rows_passing_at_t_zero:changes.filter((v,i)=>cmp(v,D[i])>=0).length,small_matrix_entries:small.length,dual_weight_sum:pair(ws),accepted_for_fixed_three_endpoint_followup:flags.exact_rhs_original_t_bound_pass&&flags.upper_F64_rhs_original_t_bound_pass,actual_neural_quality_proved:false,thetaF:null,new_model_or_solver_calls:0,source_direction_VJP_norm_Gram_reproved:false,producer_cpu_seconds:T.cpu_seconds,producer_wall_seconds:T.wall_seconds,producer_peak_rss_bytes:T.peak_rss_bytes};
}
