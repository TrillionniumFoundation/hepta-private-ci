export default function exactAudit(input){
 const abs=x=>x<0n?-x:x;
 function gcd(a,b){a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;}
 function frac(n,d=1n){n=BigInt(n);d=BigInt(d);if(d<=0n)throw Error("Nonpositive denominator");const g=gcd(n,d);return{n:n/g,d:d/g};}
 const add=(a,b)=>frac(a.n*b.d+b.n*a.d,a.d*b.d),sub=(a,b)=>add(a,frac(-b.n,b.d)),mul=(a,b)=>frac(a.n*b.n,a.d*b.d),cmp=(a,b)=>a.n*b.d<b.n*a.d?-1:a.n*b.d>b.n*a.d?1:0;
 const out=x=>({numerator:String(x.n),denominator:String(x.d)});
 const parse=x=>frac(x.numerator,x.denominator);
 const eq=(x,y)=>cmp(x,parse(y))===0;
 const rows=input.rows,n=rows.length;
 if(n!==200||input.atoms.length!==2)throw Error("Frozen size");
 const scale=1n<<160n;
 const atoms=[[frac(1),frac(1)],...input.atoms.map(a=>{if(a.interval.denominator_power!==160)throw Error("Atom denominator");return[frac(a.interval.lo,scale),frac(a.interval.hi,scale)];})];
 if(JSON.stringify(input.atoms.map(a=>a.argument))!=="[[-5,2],[-5,1]]")throw Error("Frozen atom arguments");
 const bas=[0,0],cand=[0,0],fix=[0,0],harm=[0,0],ties=[0,0],baseHist=[0,0,0],candHist=[0,0,0],delta=rows.map((r,i)=>{
  if(r.pair!==i||r.labels.length!==2||r.baseline.length!==2||r.candidate.length!==2)throw Error("Native row identity");
  const b=r.baseline.map((v,j)=>Number(v!==r.labels[j])),s=r.candidate.map((v,j)=>Number(v!==r.labels[j]));
  if(JSON.stringify(b)!==JSON.stringify(r.baseline_errors)||JSON.stringify(s)!==JSON.stringify(r.candidate_errors))throw Error("Error bits");
  for(let j=0;j<2;j++){bas[j]+=b[j];cand[j]+=s[j];fix[j]+=Number(b[j]>s[j]);harm[j]+=Number(b[j]<s[j]);ties[j]+=Number(b[j]===s[j]);}
  const bi=2-b[0]-b[1],si=2-s[0]-s[1];baseHist[bi]++;candHist[si]++;
  return[0,1,2].map(j=>Number(si===j)-Number(bi===j));
 });
 const sums=[0,1,2].map(j=>delta.reduce((s,d)=>s+d[j],0));
 function interval(coeff,den){
  let lo=frac(0),hi=frac(0);
  for(let j=0;j<3;j++){const w=frac(coeff[j],den);lo=add(lo,mul(w,atoms[j][coeff[j]<0?1:0]));hi=add(hi,mul(w,atoms[j][coeff[j]<0?0:1]));}
  return[lo,hi];
 }
 const vertices=rows.map((r,k)=>interval(sums.map((v,j)=>BigInt(511*v+200*delta[k][j])),102400n));
 const claimed=input.claimed;
 if(claimed.moment_vertices.length!==200||claimed.root_vertices!==200||claimed.vertex_denominator!==102400)throw Error("Root vertex structure");
 for(let k=0;k<200;k++)for(let j=0;j<2;j++)if(!eq(vertices[k][j],claimed.moment_vertices[k][j]))throw Error("Directed common-mu vertex mismatch "+k+" "+j);
 const worst=vertices.reduce((w,v)=>[cmp(w[0],v[0])>=0?w[0]:v[0],cmp(w[1],v[1])>=0?w[1]:v[1]],vertices[0]);
 if(!eq(worst[0],claimed.worst_moment_delta_lower)||!eq(worst[1],claimed.worst_moment_delta_upper))throw Error("Worst interval mismatch");
 const support=[0,1].map(j=>rows.reduce((w,r)=>{const d=r.candidate_errors[j]-r.baseline_errors[j];const x=frac(511*(cand[j]-bas[j])+200*d,102400);return cmp(w,x)>0?w:x;},frac(-1000)));
 for(let j=0;j<2;j++)if(!eq(support[j],claimed.per_output_error_support[j]))throw Error("Output support mismatch");
 const bm=interval(baseHist.map(BigInt),200n),cm=interval(candHist.map(BigInt),200n);
 for(let j=0;j<2;j++)if(!eq(bm[j],claimed.baseline_moment[j])||!eq(cm[j],claimed.candidate_moment[j]))throw Error("Uniform moment mismatch");
 const gain=frac(-worst[1].n,5n*worst[1].d);
 if(!eq(gain,claimed.same_mu_CE_gain_lower))throw Error("Common-mu CE bound mismatch");
 if(worst[1].n>=0n||support.some(x=>x.n>0n)||!claimed.quality_passed||!claimed.strict_moment_improvement||!claimed.errors_nonincrease)throw Error("Frozen gate mismatch");
 return{schema:"hepta.uji200.independent-bigint-common-mu-audit.v1",rows:n,atoms_reused:2,new_exp_calls:0,new_log_calls:0,model_calls:0,baseline_errors:bas,candidate_errors:cand,improvements:fix,harms:harm,ties,baseline_correct_count_histogram:baseHist,candidate_correct_count_histogram:candHist,common_mu_vertices_compared:200,exact_directed_bounds_compared:400,worst_moment_delta_lower:out(worst[0]),worst_moment_delta_upper:out(worst[1]),same_mu_CE_gain_lower:out(gain),per_output_error_support:support.map(out),uniform_baseline_moment:bm.map(out),uniform_candidate_moment:cm.map(out),quality_passed:true,physical_cost_in_reward:false,independent_generalization_passed:null,full_physical_cost_passed:null,mode_A_cost_dominance:null,source_role:"Independent BigInt rational re-score of actual decoded delivered classes; no policy, threshold, model or label selection change"};
}
