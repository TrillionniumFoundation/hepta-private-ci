export default function analyzeMisrouting(r) {
 const abs=n=>n<0n?-n:n,gcd=(a,b)=>{a=abs(a);while(b){const t=a%b;a=b;b=t;}return a;},Q=(n,d=1n)=>{if(d<=0n)throw Error("den");const g=gcd(n,d);return[n/g,d/g];};
 const A=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),M=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),N=a=>[-a[0],a[1]],S=(a,b)=>A(a,N(b)),C=(a,b)=>a[0]*b[1]-b[0]*a[1],D=(a,b)=>{if(b[0]<=0n)throw Error("nonpositive divisor");return Q(a[0]*b[1],a[1]*b[0]);},F=x=>Q(BigInt(x.fraction_numerator_decimal),BigInt(x.fraction_denominator_decimal)),E=x=>({numerator:String(x[0]),denominator:String(x[1])});
 const one=Q(1n),two=Q(2n),eta=Q(4n);
 function exp(q){if(C(q,Q(8n))>0||C(q,Q(-8n))<0)throw Error("exp range");if(q[0]<0n){const y=exp(N(q));return[D(one,y[1]),D(one,y[0])];}
 let term=one,sum=one;for(let k=1;k<=64;k++){term=D(M(term,q),Q(BigInt(k)));sum=A(sum,term);}
 const next=D(M(term,q),Q(65n)),tail=D(next,S(one,D(q,Q(66n))));return[sum,A(sum,tail)];}
 const addI=(x,y)=>[A(x[0],y[0]),A(x[1],y[1])],subI=(x,y)=>[S(x[0],y[1]),S(x[1],y[0])],divI=(x,y)=>[D(x[0],y[1]),D(x[1],y[0])],mix=(x,y,p)=>[A(M(S(one,p),x[0]),M(p,y[0])),A(M(S(one,p),x[1]),M(p,y[1]))],encI=x=>({lower:E(x[0]),upper:E(x[1])});
 const moments=nets=>nets.map(n=>exp(N(M(eta,n)))).reduce(addI,[Q(0n),Q(0n)]).map(x=>D(x,two));
 const optimal=r.finite_paid_policy_table.find(x=>JSON.stringify(x.actions)==='["image","video"]'),swapped=r.finite_paid_policy_table.find(x=>JSON.stringify(x.actions)==='["video","image"]');
 if(!optimal||!swapped||r.finite_optimal_policy_id!==optimal.policy_id)throw Error("policies");
 const on=optimal.rows.map(x=>F(x.net)),sn=swapped.rows.map(x=>F(x.net)),bn=r.five_actual_arm_summaries.video.net.map(F);
 const loss=on.map((x,i)=>S(x,sn[i]));if(C(loss[0],Q(2507n,16000n))!==0n||C(loss[1],Q(4993n,16000n))!==0n)throw Error("loss");
 const zo=moments(on),zs=moments(sn),zb=moments(bn),delta=subI(zb,zo),regret=subI(zs,zo),threshold=divI(delta,regret);
 const aa=subI(exp(N(M(eta,sn[0]))),exp(N(M(eta,on[0])))),bb=subI(exp(N(M(eta,sn[1]))),exp(N(M(eta,on[1])))),half=Q(1n,2n);
 const rhs=delta,ka=aa.map(x=>M(x,half)),kb=bb.map(x=>M(x,half)),atol=divI(rhs,ka),btol=divI(rhs,kb);
 const checks=[];for(const p of [Q(1n,4n),Q(27n,100n)]){const zm=mix(zo,zs,p);checks.push({equal_conditional_error:E(p),candidate_moment:encI(zm),strictly_better_than_fixed_video:C(zm[1],zb[0])<0n,strictly_worse_than_fixed_video:C(zm[0],zb[1])>0n});}
 return{schema:"ndu.exact-misrouting-frontier.v1",scope:"Read-only post-hoc analysis of original finite paid action table; no new generation, codec, model or observed error-rate experiment",risk_eta:E(eta),original_owner:r.owner_identity,optimal_policy_id:optimal.policy_id,swapped_policy_id:swapped.policy_id,loss_A:E(loss[0]),loss_B:E(loss[1]),exponential_method:"Positive rational Taylor sum through order 64, geometric upper tail t65/(1-x/66), negative arguments by interval reciprocal; |x|<=8",moment_optimal:encI(zo),moment_swapped:encI(zs),moment_fixed_video:encI(zb),equal_conditional_error_threshold:encI(threshold),A_only_error_threshold:encI(atol),B_only_error_threshold:encI(btol),linear_frontier:{coefficient_A:encI(ka),coefficient_B:encI(kb),right_hand_side:encI(rhs)},checks,rate_observed_or_learned:false,notes:"All paid policy nets already include one router unit. The fixed-video comparator bypasses that router fee. The equal-error threshold is a conditional counterfactual tolerance, not measured classifier accuracy."};
}
