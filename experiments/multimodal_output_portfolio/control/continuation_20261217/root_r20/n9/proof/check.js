function certify(m,target,original) {
 const claims=[];function need(ok,why){if(!ok)throw Error(why)}
 const abs=x=>x<0n?-x:x;function gcd(a,b){a=abs(a);b=abs(b);while(b){const c=a%b;a=b;b=c}return a}
 function Q(n,d=1n){n=BigInt(n);d=BigInt(d);need(d!==0n,"denominator");if(d<0n){n=-n;d=-d}const g=gcd(n,d);return[n/g,d/g]}
 const add=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),neg=a=>Q(-a[0],a[1]),mul=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),div=(a,b)=>Q(a[0]*b[1],a[1]*b[0]);
 const sub=(a,b)=>add(a,neg(b)),cmp=(a,b)=>{const d=a[0]*b[1]-b[0]*a[1];return d<0n?-1:d>0n?1:0},sq=a=>mul(a,a),pair=a=>a.map(String),parse=a=>Q(a[0],a[1]);
 const unit=Q(1),sum=a=>a.reduce(add,Q(0)),dot=(a,b)=>sum(a.map((x,i)=>mul(x,b[i]))),scale=10n**18n;
 function floor(a){const k=a[0]/a[1];return a[0]<0n&&a[0]%a[1]!==0n?k-1n:k}
 const roundLo=a=>Q(floor(mul(a,Q(scale))),scale),roundHi=a=>neg(roundLo(neg(a)));


 function expI(x){
  need(cmp(x,Q(-3))>=0&&cmp(x,Q(3))<=0,"fixed exp interval");
  if(x[0]<0n){const r=expI(neg(x));return[roundLo(div(unit,r[1])),roundHi(div(unit,r[0]))]}
  let term=unit,total=unit;const N=32;
  for(let k=1;k<=N;k++){term=div(mul(term,x),Q(k));total=add(total,term)}
  const next=div(mul(term,x),Q(N+1)),tail=div(next,sub(unit,div(x,Q(N+2))));
  const out=[roundLo(total),roundHi(add(total,tail))];
  claims.push({kind:"exp",x:pair(x),lower:pair(out[0]),upper:pair(out[1]),terms_through:N});return out;
 }
 function tanhI(x){const e=expI(mul(Q(2),x)),f=y=>div(sub(y,unit),add(y,unit));return[roundLo(f(e[0])),roundHi(f(e[1]))]}
 function f32(hex,n){
  need(typeof hex==="string"&&hex.length===8*n&&/^[0-9a-f]+$/.test(hex),"whole F32");
  const out=[];for(let i=0;i<n;i++){let w=0;for(let b=0;b<4;b++)w+=parseInt(hex.slice(8*i+2*b,8*i+2*b+2),16)*2**(8*b);const sign=w>=2**31?-1n:1n,e=(w>>>23)&255,f=w&0x7fffff;need(e!==255,"finite F32");const n0=sign*BigInt(e===0?f:f+2**23),power=e===0?-149:e-150;out.push(power>=0?Q(n0*2n**BigInt(power)):Q(n0,2n**BigInt(-power)))}return out;
 }


 const B=parse(m.remaining_policy_ball_squared),fixed=parse(m.fixed_generator_distance_squared),total=parse(m.actual_current_full_distance_squared),o=f32(m.origin_policy_f32_hex,115),c=f32(m.current_policy_f32_hex,115);
 const policy=sum(c.map((v,i)=>sq(sub(v,o[i]))));
 need(fixed[0]>=0n&&cmp(policy,parse(m.current_policy_distance_squared))===0&&cmp(parse(m.original_radius_squared),Q(1,64))===0&&B[0]>0n&&cmp(B,Q(1,64))<=0&&cmp(add(fixed,B),Q(1,64))===0&&cmp(add(fixed,policy),total)===0&&cmp(total,Q(1,64))<=0,"admitted original sphere decomposition");
 need(m.nodes.length===72&&target.cells.length===72&&original.cells.length===72,"whole fixed72");
 const rows=Array.from({length:5},(_,a)=>[...o.slice(22*a,22*a+22),o[110+a]]),r=Q(7,25),perNode=[],violations=[],aliases=new Map(),activeAliases=new Set();
 for(let i=0;i<72;i++){
  const n=m.nodes[i],cell=target.cells[i],old=original.cells[i],h=f32(n.state_f32_hex,16),t=Q(n.remaining,2),x=[...h,t,sub(unit,t),unit,unit,unit,unit,unit],S=dot(x,x),z=rows.map(row=>dot(row,x));
  need(n.context===Math.floor(i/9)&&n.node===i%9&&n.remaining===(i%9===0?2:1)&&cell.index===i,"ordered original nodes");
  need(cmp(mul(B,S),sq(r))<=0,"exact original sphere-to-logit bound");
  for(let a=0;a<4;a++)need(cmp(z[a],Q(-7,1000))>=0&&cmp(z[a],Q(-1,200))<=0,"origin nonstop logit box");
  need(cmp(z[4],Q(1023,1000))>=0&&cmp(z[4],Q(513,500))<=0,"origin stop logit box");
  const key=n.state_f32_hex+":"+n.remaining;if(!aliases.has(key))aliases.set(key,aliases.size);need(n.feature_group===aliases.get(key),"actual59 alias numbering");
  need(JSON.stringify(cell.floor)===JSON.stringify(old.floor)&&JSON.stringify(cell.counts)===JSON.stringify(old.counts)&&cell.award_mask===old.award_mask,"same full original target");
  for(let a=0;a<5;a++)need(cell.counts[a]===1+cell.floor[a]+((cell.award_mask>>a)&1),"fixed count law");
  for(let a=0;a<4;a++)if(cell.counts[a]===1){
   need(cell.floor[a]===0&&((cell.award_mask>>a)&1)===0,"count1 floor necessity");
   const v=old.inequalities[2*a+1];need(v.coefficients.every((p,j)=>cmp(parse(p),Q(j===a?-11:0))===0)&&cmp(parse(v.lower),Q(-4095,4096))===0,"exact guarded upper row");
   violations.push({node:i,context:n.context,stage_node:n.node,feature_group:n.feature_group,donor:a,local_row:2*a+1});activeAliases.add(n.feature_group+":"+a);
  }
  perNode.push({node:i,feature_group:n.feature_group,feature_norm_squared:pair(S),logit_radius_squared:pair(mul(B,S)),origin_preactivations:z.map(pair)});
 }
 need(aliases.size===59&&m.exact_feature_groups===59&&violations.length===56,"all72,59aliases,56count1 rows retained");


 const threeHalves=Q(3,2),nsLo=Q(-21,50),nsHi=Q(403,1000),stLo=Q(189,200),stHi=Q(162,125);
 const tanhInputs=[Q(-287,1000),Q(11,40),Q(743,1000),Q(653,500)],ti=tanhInputs.map(tanhI),logitIntervals=ti.map(a=>a.map(v=>mul(threeHalves,v)));
 need(cmp(logitIntervals[0][0],nsLo)>=0&&cmp(logitIntervals[1][1],nsHi)<=0&&cmp(logitIntervals[2][0],stLo)>=0&&cmp(logitIntervals[3][1],stHi)<=0,"whole sphere activation bounds");
 const stopDerivative=mul(threeHalves,sub(unit,sq(ti[2][0])));
 need(cmp(ti[2][0],Q(0))>0&&cmp(stopDerivative,Q(91,100))<=0,"sech-squared stop derivative upper");
 const al=expI(nsLo)[0],au=expI(nsHi)[1],sl=expI(stLo)[0],su=expI(stHi)[1];
 const weightBounds=[
  [div(al,add(add(al,mul(Q(2),au)),su)),div(au,add(add(au,mul(Q(2),al)),sl))],
  [div(sl,add(sl,mul(Q(3),au))),div(su,add(su,mul(Q(3),al)))]
 ];
 need(cmp(weightBounds[0][0],Q(89,1000))>=0&&cmp(weightBounds[0][1],Q(139,500))<=0&&cmp(weightBounds[1][0],Q(91,250))>=0&&cmp(weightBounds[1][1],Q(13,20))<=0,"conditional-softmax weight enclosure");
 const lower=[Q(89,1000),Q(89,1000),Q(89,1000),Q(91,250)],upper=[Q(139,500),Q(139,500),Q(139,500),Q(13,20)],d=[threeHalves,threeHalves,threeHalves,Q(91,100)];
 const vertices=[];let maximum=Q(0);
 for(let free=0;free<4;free++)for(let mask=0;mask<8;mask++){
  const w=Array(4);let b=0,subtotal=Q(0);for(let j=0;j<4;j++)if(j!==free){w[j]=(mask&(1<<b++))?upper[j]:lower[j];subtotal=add(subtotal,w[j])}w[free]=sub(unit,subtotal);
  if(cmp(w[free],lower[free])<0||cmp(w[free],upper[free])>0)continue;
  const value=sum(w.map((x,j)=>sq(mul(x,d[j]))));vertices.push({w:w.map(pair),value:pair(value)});if(cmp(value,maximum)>0)maximum=value;
 }
 const lipschitz=Q(33,20),gradientSquared=add(Q(9,4),maximum),drop=mul(lipschitz,r);
 need(vertices.length===12&&cmp(maximum,Q(580304297,1250000000))===0&&cmp(gradientSquared,sq(lipschitz))<0,"all box vertices and log-odds gradient norm");
 const originNonstopLow=mul(threeHalves,tanhI(Q(-7,1000))[0]),originNonstopHigh=mul(threeHalves,tanhI(Q(-1,200))[1]),originStopHigh=mul(threeHalves,tanhI(Q(513,500))[1]);
 need(cmp(originNonstopLow,Q(-21,2000))>=0&&cmp(originNonstopHigh,Q(-7,1000))<=0&&cmp(originStopHigh,Q(29,25))<=0,"origin logit enclosures");
 const originOddsUpper=add(mul(Q(3),expI(Q(7,2000))[1]),expI(Q(2341,2000))[1]),dropExpUpper=expI(drop)[1];
 need(cmp(originOddsUpper,Q(25,4))<=0&&cmp(dropExpUpper,Q(159,100))<0,"origin odds and integrated drop exponential");


 const constraints=original.cells.reduce((n,c)=>n+c.inequalities.length,0);
 need(constraints===1152&&target.whole_inequality_rows===1152,"fixed objective denominator");
 const probabilityLower=div(unit,add(unit,mul(Q(25,4),Q(159,100)))),countMargin=sub(probabilityLower,Q(1,11)),guardUpper=Q(4095,4096*11),guardGap=sub(mul(Q(11),probabilityLower),Q(4095,4096));
 need(cmp(probabilityLower,Q(16,175))===0&&countMargin[0]>0n&&guardGap[0]>0n,"count1 and guarded-row contradiction");
 const lossLower=mul(Q(violations.length,2*constraints),sq(add(guardGap,Q(1,2n**24n))));
 return{
  schema:"N9.fixed-frozen-real-J-necessary-bound-certificate.v1",
  status:"EXACT_RATIONAL_CERTIFICATE_FOR_FROZEN_REAL_CHART_ONLY",
  input_scope:{fixed_generator:true,original_theta0_policy_ball:true,nodes:72,feature_groups:aliases.size,node_indexed_count1_constraints:violations.length,distinct_alias_action_pairs:activeAliases.size,original_constraints:constraints},
  arithmetic:{all_gates:"BigInt rational comparisons only",floating_transcendentals_used:false,Taylor_order:32,positive_exp_tail:"term_(N+1)/(1-x/(N+2)) for0<=x<=3",negative_exp:"reciprocal positive enclosure",outward_interval_grid:"1/10^18"},
  uniform_bounds:{logit_displacement_norm:pair(r),sphere_tanh_logit_intervals:logitIntervals.map(a=>a.map(pair)),stop_derivative_upper:pair(stopDerivative),conditional_nonstop_weight:weightBounds[0].map(pair),conditional_stop_weight:weightBounds[1].map(pair),maximum_other_gradient_squared:pair(maximum),gradient_squared_upper:pair(gradientSquared),lipschitz:pair(lipschitz),maximum_logodds_drop:pair(drop),origin_odds_denominator_upper:pair(originOddsUpper),exp_drop_upper:pair(dropExpUpper)},
  conclusion:{each_nonstop_probability_at_least:pair(probabilityLower),count1_requires_probability_strictly_below:pair(Q(1,11)),probability_margin:pair(countMargin),guarded_probability_upper:pair(guardUpper),every_selected_guarded_row_residual_at_most:pair(neg(guardGap)),fixed_1152_row_hinge_loss_at_least:pair(lossLower),fixed_real_J_in_original_ball_excluded:true},
  first_necessary_row:violations[0],all_violated_necessary_rows:violations,
  per_node_exact_geometry:perNode,box_simplex_vertices:vertices,elementary_exp_intervals:claims,
  limits:{actual_F32_actor_acceptance_excluded:false,actual_F32_forward_roundoff_bound_proved:false,conditional_F32_bridge:"A separate uniform |normalized actual F32 p_d-real-chart p_d|<=1/1925 bound would transfer count1 exclusion; NOT established here.",other_targets_or_parameter_balls_excluded:false,generator_or_encoder_changes_excluded:false,global_framework_impossibility_claimed:false,new_optimizer_calls:0,native_actor_calls:0,Python_executions:0}
 };
}