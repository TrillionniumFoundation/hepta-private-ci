"use strict";
function runEntropicMomentStepV1() {
  const caps={bits:64,arithmetic:2048,gcd_remainders:1024,assertions:40};
  const work={arithmetic:0,gcd_remainders:0,assertions:0,max_bits:0};
  const out={schema:"hepta.ndu.entropic-moment-step.exact.v1",complete:false,
    scope:"one exact two-outcome mathematical update; no random sampling or model training",
    intended_invocations:1,values:{},branches:[],checks:[],first_error:null};
  let phase="initialize";
  function need(ok,msg){if(!ok)throw Error(msg);}
  function bits(a){const s=(a<0n?-a:a).toString(2);return a===0n?0:s.length;}
  function note(a){need(typeof a==="bigint","BigInt");const b=bits(a);need(b<=caps.bits,"bits");work.max_bits=Math.max(work.max_bits,b);return a;}
  function calc(op,a,b){
    note(a);note(b);need(work.arithmetic<caps.arithmetic,"arithmetic cap");
    if(op==="mul")need(a===0n||b===0n||bits(a)+bits(b)<=caps.bits,"mul preflight");
    if(op==="add"||op==="sub")need(Math.max(bits(a),bits(b))+1<=caps.bits,"add preflight");
    if(op==="div"||op==="mod")need(b!==0n,"zero divisor");
    work.arithmetic++;
    return note(op==="mul"?a*b:op==="add"?a+b:op==="sub"?a-b:op==="div"?a/b:a%b);
  }
  function q(n,d=1n){
    note(n);note(d);need(d!==0n,"zero rational denominator");
    if(d<0n){n=-n;d=-d;}
    let a=n<0n?-n:n,b=d;
    while(b!==0n){need(work.gcd_remainders<caps.gcd_remainders,"gcd cap");work.gcd_remainders++;const r=calc("mod",a,b);a=b;b=r;}
    return {n:calc("div",n,a),d:calc("div",d,a)};
  }
  const add=(a,b)=>q(calc("add",calc("mul",a.n,b.d),calc("mul",b.n,a.d)),calc("mul",a.d,b.d));
  const sub=(a,b)=>q(calc("sub",calc("mul",a.n,b.d),calc("mul",b.n,a.d)),calc("mul",a.d,b.d));
  const mul=(a,b)=>q(calc("mul",a.n,b.n),calc("mul",a.d,b.d));
  const div=(a,b)=>q(calc("mul",a.n,b.d),calc("mul",a.d,b.n));
  const show=a=>a.n.toString()+"/"+a.d.toString();
  const eq=(a,b)=>a.n===b.n&&a.d===b.d;
  const lt=(a,b)=>calc("mul",a.n,b.d)<calc("mul",b.n,a.d);
  const le=(a,b)=>!lt(b,a);
  const val=(k,a)=>(out.values[k]=show(a),a);
  function test(id,ok,detail){need(work.assertions<caps.assertions,"assertion cap");work.assertions++;out.checks.push({id,passed:!!ok,detail:detail??null});need(!!ok,id);}
  const exact=(id,a,b)=>test(id,eq(a,b),{actual:show(a),expected:show(b)});
  try{
    need(arguments.length===0,"fixed zero-argument fixture");
    const zero=q(0n),one=q(1n),half=q(1n,2n),four=q(4n);
    const avg=(a,b)=>mul(half,add(a,b));
    phase="moment_and_ratio_gradients";
    const badProb=half,goodProb=half;
    const badScore=q(2n),goodScore=q(-2n);
    const badWeight=one,goodWeight=q(1n,4n);
    const L=val("L_zero",add(mul(badProb,badWeight),mul(goodProb,goodWeight)));
    const gb=val("moment_gradient_bad_sample",mul(badWeight,badScore));
    const gg=val("moment_gradient_good_sample",mul(goodWeight,goodScore));
    const meanGrad=val("mean_moment_gradient",avg(gb,gg));
    const trueGrad=val("analytic_moment_gradient",q(3n,4n));
    const ratioMean=val("mean_self_normalized_CE_gradient",avg(mul(q(-1n),badScore),mul(q(-1n),goodScore)));
    const trueCE=val("true_CE_gradient",q(-6n,5n));
    const secondMoment=val("gradient_second_moment",avg(mul(gb,gb),mul(gg,gg)));
    const variance=val("gradient_variance",sub(secondMoment,mul(meanGrad,meanGrad)));
    exact("A01_mass",add(badProb,goodProb),one);
    exact("A02_score_mean",avg(badScore,goodScore),zero);
    exact("A03_normalized_moment",L,q(5n,8n));
    exact("A04_analytic_moment_gradient",trueGrad,q(3n,4n));
    exact("A05_ratio_gradient_mean",ratioMean,zero);
    exact("A06_true_CE_gradient",trueCE,q(-6n,5n));
    exact("A07_exact_gradient_scaling",div(mul(q(-1n),meanGrad),L),trueCE);
    exact("A08_bad_sample_gradient",gb,q(2n));
    exact("A09_good_sample_gradient",gg,q(-1n,2n));
    exact("A10_moment_estimator_unbiased",meanGrad,trueGrad);
    exact("A11_gradient_second_moment",secondMoment,q(17n,8n));
    exact("A12_gradient_variance",variance,q(25n,16n));
    phase="one_sample_update_law";
    const alpha=val("alpha",q(1n,32n));
    const thetaB=val("theta_if_bad_training_sample",mul(q(-1n),mul(alpha,gb)));
    const thetaG=val("theta_if_good_training_sample",mul(q(-1n),mul(alpha,gg)));
    function branch(label,theta){
      const p=add(half,theta);
      const M=add(one,mul(q(3n),p));
      const Lnext=div(M,four);
      const row={label,theta:show(theta),bad_probability:show(p),moment:show(M),normalized_moment:show(Lnext)};
      out.branches.push(row);
      return {p,M,L:Lnext};
    }
    const b=branch("bad_training_sample",thetaB),g=branch("good_training_sample",thetaG);
    const expectedL=val("expected_new_L",avg(b.L,g.L));
    const drop=val("expected_L_drop",sub(L,expectedL));
    const M0=val("M_zero",mul(four,L));
    const expectedM=val("expected_new_M",avg(b.M,g.M));
    const product=val("product_of_two_new_moments",mul(b.M,g.M));
    const jensen=val("arithmetic_mean_square_minus_product",sub(mul(expectedM,expectedM),product));
    exact("B01_step",alpha,q(1n,32n));
    exact("B02_bad_branch_theta",thetaB,q(-1n,16n));
    exact("B03_good_branch_theta",thetaG,q(1n,64n));
    test("B04_both_steps_in_legal_domain",le(q(-1n,8n),thetaB)&&le(thetaB,q(1n,8n))&&le(q(-1n,8n),thetaG)&&le(thetaG,q(1n,8n)));
    exact("B05_bad_branch_probability",b.p,q(7n,16n));
    exact("B06_good_branch_probability",g.p,q(33n,64n));
    exact("B07_bad_branch_moment",b.M,q(37n,16n));
    exact("B08_good_branch_moment",g.M,q(163n,64n));
    exact("B09_expected_new_L",expectedL,q(311n,512n));
    exact("B10_expected_moment_drop",drop,q(9n,512n));
    exact("B11_drop_matches_affine_objective",drop,mul(alpha,mul(trueGrad,trueGrad)));
    test("B12_one_branch_improves_CE",lt(b.M,M0));
    test("B13_one_branch_worsens_CE",lt(M0,g.M));
    exact("B14_expected_new_M",expectedM,q(311n,128n));
    test("B15_expected_moment_decreases",lt(expectedM,M0));
    exact("B16_new_moment_product",product,q(6031n,1024n));
    test("B17_expected_conditional_CE_improves",lt(product,mul(M0,M0)));
    exact("B18_Jensen_gap_identity",jensen,q(225n,16384n));
    test("B19_good_sample_step_violates_half_risk_budget",lt(half,g.p));
    test("B20_bad_sample_step_respects_half_risk_budget",le(b.p,half));
    need(out.branches.length===2&&out.checks.length===32&&work.assertions===32,"fixed work shape");
    out.complete=true;phase="finished";
  }catch(e){out.first_error={phase,name:String(e?.name??"Error"),message:String(e?.message??e)};}
  out.work={...work};out.caps=caps;out.passed_assertions=out.checks.filter(x=>x.passed).length;
  return out;
}
return Object.freeze({runEntropicMomentStepV1});
