"use strict";
// Fixed finite algebra only. No I/O, model, RNG, exp/log, solver, or host program.
function runDynamicInformationChecks() {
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
  function record(name,fields){result.push({name,passed:true,...fields});}

  const half=R(1,2), pi=[half,half], sigma0=[half,R(1,8)], sigma1=[R(1,8),half];
  const payoff=[ [half,R(1)], [R(1),half] ];
  // Direct four physical atoms: (public O, hidden X), each probability 1/4.
  const policies=[[0,0],[0,1],[1,0],[1,1]];
  const direct=policies.map(actions=>{
    let v=R(0);
    for(let o=0;o<2;o++)for(let x=0;x<2;x++){
      const D=R(1,o===x?1:4);
      v=add(v,mul(R(1,4),mul(D,payoff[actions[o]][x])));
    }
    return v;
  });
  [R(15,32),R(3,8),R(9,16),R(15,32)].forEach((v,i)=>need(eq(v,direct[i]),"four_policy_oracle"));
  same(sub(direct[0],direct[1]),3,32);
  record("H01_complete_public_history_vs_erased_encoder",{policies:direct.map(text),best:"3/8",best_erased:"15/32",gap:"3/32"});

  const m00=dot(sigma0,payoff[0]),m01=dot(sigma0,payoff[1]);
  same(m00,3,8);same(m01,9,16);same(dot(pi,payoff[0]),3,4);same(dot(pi,payoff[1]),3,4);
  same(sum(sigma0),5,8);same(sum(sigma1),5,8);
  record("H02_same_physical_belief_and_mean_prefix_different_tilt",{same_pi:pi.map(text),same_d:text(sum(sigma0)),conditional_moments:[text(m00),text(m01)],rho0:sigma0.map(v=>text(div(v,sum(sigma0))))});

  const P=[[R(3,4),R(1,4)],[R(1,4),R(3,4)]];
  const q=[R(2),R(1,2)], d=sum(sigma0),rho=sigma0.map(v=>div(v,d));
  const branches=P.map(prob=>{
    const ell=dot(pi,prob), weighted=prob.map((v,i)=>mul(v,q[i]));
    const sig=sigma0.map((v,i)=>div(mul(v,weighted[i]),ell));
    const phys=pi.map((v,i)=>div(mul(v,prob[i]),ell));
    const risk=dot(rho,weighted),ds=sum(sig),rh=sig.map(v=>div(v,ds));
    return {ell,weighted,sig,phys,risk,ds,rh};
  });
  same(branches[0].ell,1,2);same(branches[0].sig[0],3,2);same(branches[0].sig[1],1,32);
  same(branches[1].sig[0],1,2);same(branches[1].sig[1],3,32);
  same(sum(branches.map(b=>b.risk)),17,10);
  record("H03_joint_filter_q_can_exceed_one",{physical_mass:text(sum(branches.map(b=>b.ell))),risk_mass:text(sum(branches.map(b=>b.risk))),sigma_after:branches.map(b=>b.sig.map(text)),physical_after:branches.map(b=>b.phys.map(text))});

  const lambda=R(1,4),xi=div(lambda,d), immediate=[R(2),R(4)], terminal=[R(1),R(3)],g=[half,R(1)];
  const values=branches.map(b=>add(dot(b.sig,g),mul(lambda,dot(b.phys,terminal))));
  const unnormalized=add(mul(lambda,dot(pi,immediate)),sum(branches.map((b,i)=>mul(b.ell,values[i]))));
  const normalized=add(mul(xi,dot(pi,immediate)),sum(branches.map((b,i)=>mul(b.risk,div(values[i],b.ds)))));
  same(xi,2,5);same(div(mul(xi,branches[0].ell),branches[0].risk),8,49);
  same(div(mul(xi,branches[1].ell),branches[1].risk),8,19);
  same(unnormalized,29,16);same(normalized,29,10);need(eq(unnormalized,mul(d,normalized)),"normalization_identity");
  record("H04_normalized_physical_cost_Bellman",{xi:text(xi),xi_after:branches.map(b=>text(div(mul(xi,b.ell),b.risk))),W:text(unnormalized),w:text(normalized),d:text(d)});

  same(dot(pi,immediate),3);same(dot(sigma0,immediate),3,2);
  same(mul(lambda,dot(pi,immediate)),3,4);same(mul(lambda,dot(sigma0,immediate)),3,8);
  record("H05_physical_cost_not_risk_weighted",{physical_cost:"3/1",wrong_tilted_cost:"3/2",priced_cost:"3/4",wrong_priced_cost:"3/8"});

  const publicD=R(3,2),publicQ=R(2),ell=R(1,4),publicXi=div(lambda,publicD);
  const riskMass=mul(publicQ,ell),nextXi=div(mul(publicXi,ell),riskMass);
  need(eq(nextXi,div(publicXi,publicQ)),"observed_q_reduction");
  record("H06_observed_prefix_reduces_to_original_xi_over_q",{xi:text(publicXi),next_xi:text(nextXi)});

  const shared=dot([half,half],[R(1),R(4)]),mean=dot([half,half],[R(1),R(2)]),independent=mul(mean,mean);
  same(shared,5,2);same(independent,9,4);same(sub(shared,independent),1,4);
  same(sub(shared,mean),1);
  record("H07_shared_atom_and_reset_do_not_erase_prefix",{same_atom_product:text(shared),wrong_independent_product:text(independent),wrong_reset_to_one:text(mean)});

  const zero=dot([R(1),R(0)],[R(0),R(1)]);
  const riskZero=dot([half,R(0)],[R(0),R(2)]);
  same(zero,0);same(riskZero,0);
  let zeroRejected=false;try{div(R(1),zero);}catch(e){need(e.message==="zero_denominator","wrong_rejection");zeroRejected=true;}
  need(zeroRejected,"zero_branch_rejected");
  record("H08_zero_probability_branch_has_no_fabricated_posterior",{physical_probability:"0/1",risk_probability:"0/1",division_rejected:zeroRejected});

  const m1=add(mul(R(27,40),R(1,4)),mul(R(13,40),R(2)));
  const m2=add(mul(R(27,40),R(1,16)),mul(R(13,40),R(4)));
  same(m1,131,160);same(m2,859,640);
  const Dmean=half,D2lo=R(1,4),D2hi=R(5,16);
  const deltaLo=add(mul(Dmean,sub(m1,R(1))),mul(D2lo,sub(m2,R(1))));
  const deltaHi=add(mul(Dmean,sub(m1,R(1))),mul(D2hi,sub(m2,R(1))));
  same(deltaLo,-13,2560);same(deltaHi,167,10240);
  record("H09_same_first_tilt_not_sufficient_for_two_exponentials",{E_Y:text(m1),E_Y2:text(m2),difference_low_D2:text(deltaLo),difference_high_D2:text(deltaHi)});

  const lowA=add(Dmean,D2lo),highA=add(Dmean,D2hi);
  const lowB=add(mul(Dmean,m1),mul(D2lo,m2)),highB=add(mul(Dmean,m1),mul(D2hi,m2));
  const historyOptimal=mul(half,add(lowB,highA)),erasedA=mul(half,add(lowA,highA)),erasedB=mul(half,add(lowB,highB));
  same(historyOptimal,3987,5120);same(erasedA,25,32);same(erasedB,16115,20480);
  same(sub(erasedA,historyOptimal),13,5120);
  record("H10_general_phi_history_vs_compressed",{history_optimal:text(historyOptimal),constant_A:text(erasedA),constant_B:text(erasedB),best_erased_gap:"13/5120"});
  need(result.length===10,"case_count");
  return {schema:"hepta.dynamic-information.fixed-hand-checks.v1",scope:"finite rational identities and counterexamples only",cases:result,work,cap,new_model:0,new_ad:0,new_exp:0,new_log:0,new_h:0};
}
