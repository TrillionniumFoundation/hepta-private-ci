function auditGuardedUpdate(input) {
"use strict";
const {files:f,oldFiles,policy,weights,sha256,utf8}=input,Q=1n<<24n,Q2=Q*Q;
let checks=0,products=0,derivativeProducts=0,rneCount=0,gcdSteps=0;
function need(ok,why){if(++checks>3000000)throw Error("audit check cap");if(!ok)throw Error("guarded independent audit: "+why);}
function abs(x){return x<0n?-x:x;}
function gcd(a,b){a=abs(a);b=abs(b);while(b){if(++gcdSteps>1000000)throw Error("audit gcd cap");const c=a%b;a=b;b=c;}return a;}
function rat(n,d=1n){n=BigInt(n);d=BigInt(d);if(d<0n){n=-n;d=-d;}need(d>0n,"fraction denominator");need(abs(n).toString(2).length<=4097&&d.toString(2).length<=4097,"fraction bit bound");const g=gcd(n,d);return[n/g,d/g];}
function read(x){need(Array.isArray(x)&&x.length===2,"fraction shape");const r=rat(x[0],x[1]);need(r[0].toString()===x[0]&&r[1].toString()===x[1],"canonical fraction");return r;}
function cmp(a,b){const x=a[0]*b[1]-b[0]*a[1];return x<0n?-1:x>0n?1:0;}
function add(a,b){return rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);}
function sub(a,b){return rat(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);}
function mul(a,b){return rat(a[0]*b[0],a[1]*b[1]);}
function div(a,b){return rat(a[0]*b[1],a[1]*b[0]);}
function eq(a,b,why){need(cmp(a,b)===0,why);}
function min(a,b){return cmp(a,b)<=0?a:b;}
function wire(a){return a.map(String);}
function rne(n,d){rneCount++;const s=n<0n?-1n:1n,a=abs(n),q=a/d,r=a%d;return s*(q+(2n*r>d||(2n*r===d&&(q&1n))?1n:0n));}
function down32(a){for(let j=31;j>=0;j--){const d=1n<<BigInt(j),n=a[0]*d/a[1];if(n<=4294967295n)return rat(n,d);}throw Error("external fraction");}
for(const n of ["INPUT_JOIN.json","BEFORE_Q24.json","BEFORE_OBJECTIVE.json","BEFORE_GEOMETRY.json","COEFFICIENTS.json"])
 need(JSON.stringify(f[n])===JSON.stringify(oldFiles[n]),"retained original calculation "+n);
const before=f["BEFORE_OBJECTIVE.json"],after=f["AFTER_OBJECTIVE.json"],co=f["COEFFICIENTS.json"],
 guard=f["POLICY_MARGIN_GUARD.json"],profile=f["PROFILE.json"],round=f["ROUNDING.json"],reader=f["READOUT_240.json"];
const p0=f["BEFORE_Q24.json"].columns_q24.map(a=>a.map(BigInt)),p1=f["UPDATE_PRE_READER.json"].columns_q24.map(a=>a.map(BigInt)),
 gd=BigInt(before.common_gradient_denominator),gn=before.partial_gradient_integer_sums.map(a=>a.map(v=>128n*BigInt(v))),
 eta=read(profile.eta),den=eta[1]*gd,D=BigInt(before.D);
need(policy.rows.length===weights.rows.length&&policy.rows.length===240,"fixed 240");
let changedParameters=0,roundingTies=0,err2num=0n;
for(let a=0;a<4;a++)for(let j=0;j<801;j++){
 const n=p0[a][j]*den-Q*eta[0]*gn[a][j],got=rne(n,den),error=got*den-n;
 need(got===p1[a][j]&&n.toString()===round.ideal_parameter_numerators[a][j]&&error.toString()===round.rounding_error_numerators[a][j],"all actual parameter rounding words");
 need(2n*abs(error)<=den,"coordinate half tick");err2num+=error*error;
 changedParameters+=Number(p1[a][j]!==p0[a][j]);roundingTies+=Number(2n*(abs(n)%den)===den);
}
const rho=read(co.rho),radius2=rat(err2num,Q2*den*den);eq(radius2,read(round.actual_rounding_radius_squared),"actual vector rounding");
need(cmp(radius2,mul(rho,rho))<=0,"uniform rounding radius");
let pairIndex=0,cap=read(co.eta_max),massSum=0n,totalLoss=0n,nativeMatches=0,clips=0,ties=0,
 minSlack=null,minNative=null,positive=0,negative=0,flat=0;
const xRows=[],dots=[],pairWitnesses=[];
for(let s=0;s<240;s++){
 const pr=policy.rows[s],wr=weights.rows[s],rr=reader.rows[s],[x0,legal]=JSON.parse(pr.canonical_public_key),
 x=[...x0,Q.toString()].map(BigInt),target=pr.selected_slot,w=read(wr.training_target_weight);
 need(wr.index===s&&wr.canonical_public_key===pr.canonical_public_key&&wr.target_slot===target,"fixed public and weight join");
 need(JSON.stringify(wr.legal_mask)===JSON.stringify(legal)&&legal[target]&&legal[3],"original legal mask");
 need(D%w[1]===0n&&w[0]>=0n,"common weight denominator");const mass=w[0]*(D/w[1]);massSum+=mass;
 need(rr.index===s&&rr.public_key_sha256===sha256(utf8(pr.canonical_public_key))&&rr.target===target,"new Reader key");
 const affine=[],native=[],scores=[],featureL1=x.reduce((z,v)=>z+abs(v),0n),threshold=3n*Q+featureL1;
 for(let a=0;a<4;a++){
  const blocks=[0n,0n,0n];for(let j=0;j<801;j++){blocks[j<384?0:j<768?1:2]+=p1[a][j]*x[j];products++;}
  const dot=blocks.reduce((z,v)=>z+v,0n),proj=blocks.map(v=>rne(v,Q)),value=proj.reduce((z,v)=>z+v,0n);
  affine.push(dot);native.push(value);scores.push(value*16384n);
  need(dot.toString()===after.affine_numerators[s][a],"after affine");
  need(16n*abs(dot)+24n*Q<=Q2,"native three-round clip headroom");
  if(abs(value)>Q/16n)clips++;
  need(proj[0]===BigInt(rr.projection_q24[a][0])&&proj[1]===BigInt(rr.projection_q24[a][1]),"original side projection");
  need(scores[a]===BigInt(rr.scores_q32[a]),"all four original Reader scores");
  need(value*Q-dot===BigInt(rr.rounding[a].error_numerator)&&BigInt(rr.rounding[a].denominator)===Q,"three-RNE residual");
 }
 const best=legal.reduce((m,on,a)=>on&&(m===null||scores[a]>m)?scores[a]:m,null),top=legal.flatMap((on,a)=>on&&scores[a]===best?[a]:[]),selected=top.length===1?top[0]:3;
 need(rr.selected===selected&&JSON.stringify(rr.top_ties)===JSON.stringify(top),"native selector semantics");if(top.length>1)ties++;
 nativeMatches+=Number(selected===target);need(selected===target&&rr.matches===true,"all required native selections preserved");
 for(let b=0;b<4;b++)if(legal[b]&&b!==target){
  const pg=guard.pairs[pairIndex++],K=BigInt(before.affine_numerators[s][target])-BigInt(before.affine_numerators[s][b]),
    slack=K-threshold;let derivative=0n;
  for(let j=0;j<801;j++){derivative+=(gn[target][j]-gn[b][j])*x[j];derivativeProducts++;}
  need(slack>0n&&pg.row_index===s&&pg.target===target&&pg.competitor===b&&pg.complete&&pg.coordinate_returns===801,"complete fixed pair");
  need(BigInt(pg.margin_numerator)===K&&BigInt(pg.threshold_numerator)===threshold&&BigInt(pg.slack_numerator)===slack,"pair initial margin");
  need(BigInt(pg.directional_derivative_numerator)===derivative,"all derivative products");
  const nmargin=native[target]-native[b];if(minNative===null||nmargin<minNative)minNative=nmargin;
  need(nmargin>0n,"native strict pair");
  if(minSlack===null||slack<minSlack)minSlack=slack;
  if(derivative>0n){positive++;const pc=[slack*gd,2n*Q*derivative];cap=min(cap,pc);need(pg.half_slack_cap_unreduced.numerator===pc[0].toString()&&pg.half_slack_cap_unreduced.denominator===pc[1].toString(),"exact half-slack pair cap");}
  else {if(derivative<0n)negative++;else flat++;need(pg.half_slack_cap_unreduced===null,"no harmful direction cap");}
  const h0=Q2-64n*(affine[target]-affine[b])+192n*Q,hinge=h0>0n?h0:0n;totalLoss+=mass*hinge*hinge;
  pairWitnesses.push({s,b,slack,derivative});
 }
 xRows.push(x);dots.push(affine);
}
need(pairIndex===400&&derivativeProducts===320400&&massSum===D,"complete pairs and unit weight");
eq(rat(minSlack,Q2),read(guard.minimum_initial_robust_slack),"minimum robust initial margin");
eq(rat(cap[0],cap[1]),read(guard.cap_before_external_rounding),"selected all-pair cap");
const roundedCap=down32(cap);eq(roundedCap,read(guard.policy_cap),"fixed downward cap");
let remainingMin=null;const rd=Q2*roundedCap[1]*gd;
for(let i=0;i<pairWitnesses.length;i++){const w=pairWitnesses[i],n=w.slack*roundedCap[1]*gd-roundedCap[0]*w.derivative*Q;
 need(n>0n&&n.toString()===guard.pairs[i].remaining_margin_above_full_rounding_bound_numerator,"future rounding protected");
 if(remainingMin===null||n<remainingMin)remainingMin=n;}
eq(rat(remainingMin,rd),read(guard.minimum_remaining_margin),"minimum protected endpoint");
const L=read(co.L),mhi=read(co.m_upper),mlo=read(co.m_lower),B=read(co.B_bound),Rg=read(co.R_g),
 r=sub(mlo,mul(mul(L,B),rho)),C0=add(mul(Rg,rho),div(mul(L,mul(rho,rho)),[2n,1n]));
eq(r,read(profile.r),"same robust linear term");eq(C0,read(profile.C0),"same rounding penalty");
eq(eta,min(roundedCap,div(r,mul(L,mhi))),"scalar constrained optimum");
const Delta=sub(sub(mul(r,eta),div(mul(mul(L,mhi),mul(eta,eta)),[2n,1n])),C0);
eq(Delta,read(profile.robust_descent_bound),"guaranteed drop");need(Delta[0]>0n,"positive original guarantee");
const loss=rat(totalLoss,D*Q2*Q2),drop=sub(read(before.loss),loss);
eq(loss,read(after.loss),"independent new surrogate");eq(drop,read(after.actual_drop),"independent actual drop");
need(cmp(drop,Delta)>=0,"actual drop exceeds guaranteed drop");
const model=f["CRITIC_Q24.json"],modelColumns=model.heads_q24.map((v,a)=>[...v[0],...v[1],...model.control[a].weights_q24,model.control[a].bias_q24]);
need(JSON.stringify(modelColumns)===JSON.stringify(f["UPDATE_PRE_READER.json"].columns_q24),"new model exact rounded vector");
for(let a=0;a<4;a++){
 for(let side=0;side<2;side++){const v=p1[a].slice(side*384,(side+1)*384),sq=v.reduce((z,x)=>z+x*x,0n),l1=v.reduce((z,x)=>z+abs(x),0n);need(64n*sq<=Q2&&l1<=3n*Q,"original side geometry");}
 need(2n*p1[a].slice(768,800).reduce((z,x)=>z+abs(x),0n)<=Q&&8n*abs(p1[a][800])<=Q,"original control and bias geometry");
}
const st=f["SCIENCE_STATE.json"];
need(st.complete&&st.gradient_evaluations===1&&st.updates_completed===1&&st.rounded_candidates_returned===1&&st.new_exports===8&&st.new_reader_rows===240,"single actual update");
need(st.policy_guard_verified&&st.same_selected_full_table&&!st.production_adopted,"preservation scope");
need(nativeMatches===240&&clips===0&&ties===0&&reader.mismatches===0,"complete native outcome");
return {schema:"hepta.FIT240.native-margin-independent-numeric-audit.v1",passed:true,
 counts:{checks,affine_products:products,direction_products:derivativeProducts,RNE:rneCount,gcd_steps:gcdSteps},
 original_gradient_and_geometry_reused_by_entire_immutable_report_equality:true,
 legal_pairs:pairIndex,positive_derivative_pairs:positive,negative_derivative_pairs:negative,zero_derivative_pairs:flat,
 changed_parameters:changedParameters,parameter_rounding_ties:roundingTies,
 loss_before:before.loss,loss_after:wire(loss),actual_drop:wire(drop),guaranteed_drop:wire(Delta),eta:wire(eta),
 native_matches:nativeMatches,clips,ties,minimum_native_target_pair_margin_ticks:minNative.toString(),
 minimum_initial_robust_slack:wire(rat(minSlack,Q2)),minimum_remaining_ideal_slack:wire(rat(remainingMin,rd)),
 new_gradient_calls:0,new_candidate_updates:0,original_Reader_calls:0,owner_NDU_evaluations:0,
 scope:"Independent arithmetic over actual persisted candidate; original full-gradient/geometry report exactly matches prior independently accepted audit. Owner, risk, NDU and production adoption are separate."};
}
return {auditGuardedUpdate};
