function recheckSelected(summaries,search){
 let assertions=0;const results=[];
 function ck(ok,m){assertions++;if(!ok)throw Error(m)}
 function bi(x){return typeof x==="string"&&x.startsWith("-0x")?-BigInt(x.slice(1)):BigInt(x)}
 function gcd(a,b){a=a<0n?-a:a;while(b){const r=a%b;a=b;b=r}return a}
 function rat(n,d){if(d<0n){n=-n;d=-d}if(d===0n)throw Error("zero denominator");const g=gcd(n,d);return[n/g,d/g]}
 function f(x){return rat(bi(x.numerator_hex),bi(x.denominator_hex))}
 function a(x,y){return rat(x[0]*y[1]+y[0]*x[1],x[1]*y[1])}
 function neg(x){return[-x[0],x[1]]}
 function sub(x,y){return a(x,neg(y))}
 function mul(x,y){return rat(x[0]*y[0],x[1]*y[1])}
 function cmp(x,y){const z=x[0]*y[1]-y[0]*x[1];return z<0n?-1:z>0n?1:0}
 function eq(x,y){return cmp(x,y)===0}
 function val(x){return(Number(x[0])/Number(x[1])).toExponential(12)}
 const N=512n,E=[1n,N],B=[N-1n,N],ONE=[1n,1n],ZERO=[0n,1n];
 for(let si=0;si<summaries.length;si++){
  const s=summaries[si],seed=String(s.seed),ss=search.seeds[seed],slot=ss.slots.find(x=>x.k===ss.selected_k),g=s.root_net_CE_gain,r=s.robust_fixed_epsilon;
  ck([7103,8207,9301].includes(s.seed),"seed");
  ck(ss.selected_k===({7103:4,8207:6,9301:4})[seed],"selected k");
  ck(s.rows===512&&s.CE_rows_completed===512&&s.input_ids.length===512&&new Set(s.input_ids).size===512,"full 512");
  ck(s.accepted_for_retained_training_domain===true&&s.production_adopted===false&&s.real_holdout_qualified===false,"scope");
  ck(r.context_count===512&&r.eta===5&&r.epsilon[0]===1&&r.epsilon[1]===512&&r.all_four_conditions===true,"fixed law");
  for(const metric of ["correct","macs","pixel_error","quality","reward"])ck(eq(sub(f(s.mean_after[metric]),f(s.mean_before[metric])),f(s.mean_delta[metric])),"mean delta "+metric);
  ck(cmp(f(s.mean_delta.quality),ZERO)>=0&&cmp(f(s.mean_delta.pixel_error),ZERO)<=0&&cmp(f(s.mean_delta.macs),ZERO)<=0,"three mean gates");
  const hard={};
  for(const [k,mean]of [["MAC_delta",f(s.mean_delta.macs)],["negative_quality_delta",neg(f(s.mean_delta.quality))],["pixel_delta",f(s.mean_delta.pixel_error)]]){
   const h=r.hard[k],sum=f(h.sum),maximum=f(h.maximum),support=f(h.support);
   ck(eq(mul(mean,[N,1n]),sum),"sum mean "+k);
   ck(eq(a(mul(B,mean),mul(E,maximum)),support),"common epsilon support "+k);
   ck(h.nonincrease===true&&cmp(support,ZERO)<=0,"hard sign "+k);
   ck(h.maximizing_input_indices.length>0&&h.maximizing_input_indices.every(i=>Number.isInteger(i)&&i>=0&&i<512),"hard index domain");
   hard[k]={support:val(support),maximizing_input_indices:h.maximizing_input_indices};
  }
  const base=s.root_net_CE.baseline,cand=s.root_net_CE.candidate;
  ck(g.denominator_power===160&&base.denominator_power===160&&cand.denominator_power===160,"root grids");
  ck(bi(g.lo)===bi(cand.lo)-bi(base.hi)&&bi(g.hi)===bi(cand.hi)-bi(base.lo),"root interval subtraction");
  const gainLo=[bi(g.lo),1n<<160n],pred=f(slot.decision.reference_prediction),armijo=f(slot.decision.armijo_rhs);
  ck(bi(g.lo)>0n&&bi(g.hi)>=bi(g.lo),"root strict");
  ck(cmp(pred,ZERO)>0&&eq(armijo,mul(pred,[1n,4n]))&&cmp(gainLo,armijo)>=0,"actual reference Armijo");
  ck(Object.keys(slot.decision.checks).length===5&&Object.values(slot.decision.checks).every(v=>v===true),"original five");
  ck(Object.keys(slot.robust_decision.robust_checks).length===4&&Object.values(slot.robust_decision.robust_checks).every(v=>v===true),"robust four");
  ck(slot.robust_decision.accepted===true&&ss.selection_provisional===false,"accepted and parent closed");
  ck(slot.robust_decision.robust_Armijo_claimed===false,"no stronger Armijo claim");
  const z=r.root,ls=z.vertex_ratio_lower.map(f),us=z.vertex_ratio_upper.map(f);
  ck(ls.length===512&&us.length===512,"all ratio vertices");
  for(let i=0;i<512;i++)ck(cmp(ls[i],ZERO)>0&&cmp(ls[i],us[i])<=0,"positive ordered ratio");
  let ml=ls[0],mu=us[0];for(let i=1;i<512;i++){if(cmp(ls[i],ml)>0)ml=ls[i];if(cmp(us[i],mu)>0)mu=us[i]}
  ck(eq(ml,f(z.maximum_ratio_lower))&&eq(mu,f(z.maximum_ratio_upper)),"ratio maxima");
  const il=ls.flatMap((v,i)=>eq(v,ml)?[i]:[]),iu=us.flatMap((v,i)=>eq(v,mu)?[i]:[]);
  ck(JSON.stringify(il)===JSON.stringify(z.maximizing_lower_input_indices)&&JSON.stringify(iu)===JSON.stringify(z.maximizing_upper_input_indices),"all max ties");
  const lower=mul(sub(ONE,mu),[1n,5n]),upper=mul(sub([ml[1],ml[0]],ONE),[1n,5n]);
  ck(eq(lower,f(z.gain_lower_without_new_log))&&eq(upper,f(z.gain_upper_without_new_log)),"no-log bounds");
  ck(z.strict===true&&cmp(mu,ONE)<0&&cmp(lower,ZERO)>0&&cmp(lower,upper)<=0,"robust root strict");
  ck(ss.slots.filter(x=>x.k<ss.selected_k).every(x=>x.robust_decision&&x.robust_decision.accepted===false),"all prior slots reject");
  ck(ss.slots.filter(x=>x.k>ss.selected_k).every(x=>x.decision===null&&x.physical_attempted===false),"later slots unevaluated");
  results.push({seed:s.seed,k:ss.selected_k,uniform_root_gain_lower:val(gainLo),p_over_four:val(armijo),robust_root_gain_lower:val(lower),hard,root_maximizing_positions:iu,saved_negative_counts:s.negative_counts,nine_gates:true,scope:"Fixed retained 512-context epsilon contamination set; saved aggregate and ratio interval recheck, not raw trace or NPZ reconstruction."});
 }
 return {schema:"hepta.root.robust-selected-exact-recheck.v1",assertions,selected:results,no_new_model_AD_LP_exp_log:true};
}
