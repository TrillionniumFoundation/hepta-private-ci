"use strict";
// Fixed finite algebra only. No I/O, model, RNG, exp/log, solver, or host program.
function runEncoderStateBoundsChecks() {
  const cap = {rational_operations:20000, integer_checks:100000, integer_bits:4096};
  const work = {rational_operations:0, integer_checks:0, gcd_steps:0, max_integer_bits:0};
  const abs = n => n < 0n ? -n : n;
  const bits = n => abs(n).toString(2).length;
  function ck(n) {
    work.integer_checks++;
    if(work.integer_checks>cap.integer_checks || bits(n)>cap.integer_bits) throw Error("fixed_integer_cap");
    work.max_integer_bits=Math.max(work.max_integer_bits,bits(n)); return n;
  }
  function tick() { if(++work.rational_operations>cap.rational_operations) throw Error("fixed_operation_cap"); }
  function product(a,b) {
    if(bits(a)+bits(b)>cap.integer_bits) throw Error("product_reservation");
    return ck(a*b);
  }
  function plus(a,b) {
    if(Math.max(bits(a),bits(b))+1>cap.integer_bits) throw Error("addition_reservation");
    return ck(a+b);
  }
  function R(n,d=1n) {
    n=ck(BigInt(n)); d=ck(BigInt(d)); if(d===0n) throw Error("zero_denominator");
    if(d<0n){n=-n;d=-d;}
    let a=abs(n),b=d; while(b!==0n){if(++work.gcd_steps>100000) throw Error("gcd_cap");[a,b]=[b,a%b];}
    return [ck(n/a),ck(d/a)];
  }
  const add=(a,b)=>{tick();return R(plus(product(a[0],b[1]),product(b[0],a[1])),product(a[1],b[1]));};
  const mul=(a,b)=>{tick();return R(product(a[0],b[0]),product(a[1],b[1]));};
  const neg=a=>R(-a[0],a[1]);
  const sub=(a,b)=>add(a,neg(b));
  const div=(a,b)=>{tick();if(b[0]===0n)throw Error("zero_denominator");return R(product(a[0],b[1]),product(a[1],b[0]));};
  const sum=a=>a.reduce(add,R(0));
  const dot=(a,b)=>{if(a.length!==b.length)throw Error("shape");return sum(a.map((v,i)=>mul(v,b[i])));};
  const eq=(a,b)=>a[0]===b[0]&&a[1]===b[1];
  const text=a=>a[0].toString()+"/"+a[1].toString();
  function need(v,name){if(!v)throw Error(name);}
  const same=(a,n,d=1)=>need(eq(a,R(n,d)),"exact_oracle");
  const result=[];
  let phase="not_started",first_error=null;
  const extra={comparisons:0,vector_cells:0};
  function cmp(a,b){if(++extra.comparisons>256)throw Error("comparison_cap");const x=product(a[0],b[1]),y=product(b[0],a[1]);return x<y?-1:x>y?1:0;}
  function vec(xs){extra.vector_cells+=xs.length;if(extra.vector_cells>512)throw Error("vector_cell_cap");return xs.map(x=>Array.isArray(x)?R(x[0],x[1]):R(x));}
  function tv(p,q){need(p.length===q.length,"TV_shape");same(sum(p),1);same(sum(q),1);return mul(R(1,2),sum(p.map((v,i)=>{const d=sub(v,q[i]);return R(abs(d[0]),d[1]);})));}
  function ratio(a,b){return cmp(a,b)>=0?div(a,b):div(b,a);}
  function bound(k,d){return add(R(1),mul(d,sub(k,R(1))));}
  function tilt(p,w){const a=p.map((x,i)=>mul(x,w[i])),s=sum(a);need(cmp(s,R(0))>0,"positive_tilt");return a.map(x=>div(x,s));}
  function record(name,fields){result.push({name,passed:true,...fields});}
  try{
    phase="E01_sharp_TV_ratio";
    {const p=vec([0,1]),q=vec([[1,4],[3,4]]),f=vec([4,1]),d=tv(p,q),a=dot(p,f),b=dot(q,f),r=ratio(a,b),u=bound(R(4),d);
      same(d,1,4);same(a,1);same(b,7,4);same(r,7,4);need(eq(r,u),"sharp_ratio");
      record(phase,{TV:text(d),moments:[text(a),text(b)],ratio:text(r),bound:text(u)});}
    phase="E02_same_positive_support";
    {const p=vec([[1,4],[3,4]]),q=vec([[3,4],[1,4]]),f=vec([4,1]),d=tv(p,q),r=ratio(dot(p,f),dot(q,f)),u=bound(R(4),d);
      same(d,1,2);same(r,13,7);same(u,5,2);need(cmp(r,u)<0,"strict_bound");
      record(phase,{TV:text(d),ratio:text(r),bound:text(u)});}
    phase="E03_zero_span_zero_TV_and_unit_TV";
    {const p=vec([[1,4],[3,4]]),q=vec([[3,4],[1,4]]),f=vec([3,3]);
      same(tv(p,p),0);same(bound(R(4),R(0)),1);same(ratio(dot(p,f),dot(q,f)),1);same(bound(R(1),R(1,2)),1);
      const d=tv(vec([1,0]),vec([0,1]));same(d,1);same(bound(R(4),d),4);
      record(phase,{zero_TV_ratio_bound:"1/1",constant_payoff_ratio:"1/1",unit_TV_ratio_bound:"4/1"});}
    phase="E04_cash_translation_ratio";
    {const p=vec([[1,3],[2,3]]),f=vec([1,2]),g=vec([[9,8],[9,4]]),a=dot(p,f),b=dot(p,g);
      same(a,5,3);same(b,15,8);same(div(b,a),9,8);
      record(phase,{moments:[text(a),text(b)],exp_eta_supnorm_factor:"9/8",ratio:text(div(b,a))});}
    phase="E05_positive_tilt_amplification";
    {const p=vec([[1,100],[99,100]]),q=vec([[1,50],[49,50]]),w=vec([100,1]),d=tv(p,q),tp=tilt(p,w),tq=tilt(q,w),dt=tv(tp,tq);
      same(d,1,100);same(dt,5000,29651);need(cmp(dt,d)>0,"tilt_changes_TV");need(cmp(dt,mul(R(100),d))<=0,"tilt_TV_bound");
      same(sub(dot(q,w),dot(p,w)),99,100);
      record(phase,{original_TV:text(d),tilted_TV:text(dt),tilted_p:tp.map(text),tilted_q:tq.map(text),M_over_m:"100/1",bound:"1/1"});}
    phase="E06_same_pi_different_sigma";
    {const p=vec([[1,2],[1,2]]),s0=vec([[1,2],[1,8]]),s1=vec([[1,8],[1,2]]),f=vec([[1,2],1]);
      const d0=sum(s0),d1=sum(s1),r0=s0.map(x=>div(x,d0)),r1=s1.map(x=>div(x,d1));
      same(tv(p,p),0);same(d0,5,8);need(eq(d0,d1),"same_prefix_mean");same(tv(r0,r1),3,5);
      const good=dot(s0,f),bad=dot(s1,f),erased=mul(R(1,2),add(good,bad));same(good,3,8);same(bad,9,16);same(erased,15,32);same(sub(erased,good),3,32);
      record(phase,{physical_TV:"0/1",same_d:text(d0),tilted_TV:"3/5",full_history_moment:text(good),erased_moment:text(erased),gap:"3/32"});}
    phase="E07_wrong_phi_first_tilt";
    {const p=vec([[27,40],[13,40]]),y=vec([[1,4],2]),y2=y.map(x=>mul(x,x)),m1=dot(p,y),m2=dot(p,y2);
      same(m1,131,160);same(m2,859,640);
      const low=add(mul(R(1,2),sub(m1,R(1))),mul(R(1,4),sub(m2,R(1))));
      const high=add(mul(R(1,2),sub(m1,R(1))),mul(R(5,16),sub(m2,R(1))));
      same(low,-13,2560);same(high,167,10240);
      record(phase,{first_moment:text(m1),second_moment:text(m2),B_minus_A_low:text(low),B_minus_A_high:text(high)});}
    phase="E08_joint_correlation_not_marginals";
    {const p=vec([[1,2],[1,2]]),f=vec([1,[1,2]]);
      const sameAtom=dot(p,[mul(f[0],f[0]),mul(f[1],f[1])]);
      const opposite=dot(p,[mul(f[0],f[1]),mul(f[1],f[0])]);
      same(sameAtom,5,8);same(opposite,1,2);same(div(sameAtom,opposite),5,4);
      record(phase,{same_reward_marginal:true,same_continuation_marginal:true,correlated_moment:text(sameAtom),opposite_moment:text(opposite),ratio:"5/4"});}
    phase="E09_rare_observation";
    {const p=vec([[999,1000],[1,1000],0]),q=vec([[999,1000],0,[1,1000]]),d=tv(p,q);
      const pp=p.slice(1).map(x=>div(x,sum(p.slice(1)))),qq=q.slice(1).map(x=>div(x,sum(q.slice(1))));
      same(d,1,1000);same(tv(pp,qq),1);
      record(phase,{joint_TV:text(d),observation_probability:"1/1000",conditional_TV:"1/1"});}
    phase="E10_hard_path_budget";
    {const p=vec([1,0]),q=vec([[1023,1024],[1,1024]]),cost=vec([0,2]),mean=dot(q,cost);
      same(tv(p,q),1,1024);same(mean,1,512);need(cmp(mean,R(1))<0,"mean_budget");need(cmp(cost[1],R(1))>0,"path_violation");need(cmp(q[1],R(0))>0,"positive_violating_mass");
      record(phase,{TV:"1/1024",physical_expected_cost:text(mean),path_cap:"1/1",violating_path_cost:"2/1",violating_probability:"1/1024"});}
    phase="E11_horizon_bound_bookkeeping";
    {const factors=vec([[7,4],[5,2],[9,8]]),total=factors.reduce(mul,R(1)),regret=mul(total,total);
      same(total,315,64);same(regret,99225,4096);
      record(phase,{exp_eta_stage_error:factors.map(text),exp_eta_value_error:text(total),exp_eta_twoE_regret:text(regret),meaning:"bound algebra; not a new model solve"});}
    phase="E12_exact_quotient";
    {const kernels=[
        [vec([[1,2],0,[1,2],0]),vec([[1,4],0,[3,4],0])],
        [vec([0,[1,2],0,[1,2]]),vec([0,[1,4],0,[3,4]])]];
      const factors=vec([1,1,[1,4],[1,4]]),coarse=vec([1,[1,4]]),values=[];
      for(let h=0;h<2;h++){const row=[];for(let a=0;a<2;a++){const p=kernels[h][a],q=[add(p[0],p[1]),add(p[2],p[3])];same(sum(p),1);
          const v=dot(p,factors);need(eq(v,dot(q,coarse)),"exact_pushforward");row.push(v);
          same(q[0],1,a===0?2:4);same(q[1],a===0?1:3,a===0?2:4);}
        same(row[0],5,8);same(row[1],7,16);need(cmp(row[1],row[0])<0,"same_optimal_action");values.push(row.map(text));}
      record(phase,{complete_history_moments:values,abstract_moments:["5/8","7/16"],best_action:1,best_moment:"7/16"});}
    need(result.length===12,"fixed_case_count");
    phase="complete";
  }catch(error){first_error={phase,code:String(error&&error.message||error)};}
  return {schema:"hepta.encoder-state-bounds.fixed-hand-checks.v1",scope:"fixed exact ratios and counterexamples only",passed:first_error===null,phase,first_error,cases:result,
    work:{...work,...extra},caps:{...cap,gcd_steps:100000,comparisons:256,vector_cells:512,output_bytes:65536},
    actual_encoder_sufficiency:null,actual_conditional12_replay:false,actual_H:0,new_model:0,new_AD:0,new_exp:0,new_log:0,new_RNG:0,new_solver:0};
}
function encoderStateBoundsFiles(){const result=runEncoderStateBoundsChecks(),text=JSON.stringify(result)+"\n";if(text.length>65536)throw Error("output_cap");return {result,text};}
