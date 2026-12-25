"use strict";
// Pure fixed-rational replay. Caller verifies the original Root-review blob pin.
// Source only: no model, file, exp/log, random, LP, H or qualification execution.
function stabilityMarginReplay(review) {
  const need = (ok, why) => { if (!ok) throw new Error(why); };
  const gcd = (a,b) => { a=a<0n?-a:a; b=b<0n?-b:b; while (b) [a,b]=[b,a%b]; return a; };
  const rat = (n,d) => { need(d>0n,"positive denominator"); const g=gcd(n,d); return [n/g,d/g]; };
  const sub = (a,b) => rat(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
  const mul = (a,b) => rat(a[0]*b[0],a[1]*b[1]);
  const out = a => ({numerator:a[0].toString(),denominator:a[1].toString()});
  const N="13312691511326170770421377013403954898276410958139514862897117710518561604152375463";
  const D="66749594872528440074844428317798503581334516323645399060845050244444366430645017188217565216768";
  need(review.schema==="hepta.root.saved-internal-law.actual-review.v2","fixed review schema");
  const rows=review.conditional_Q52_worst_exact.filter(r=>r.metric==="pixel");
  need(rows.length===1&&rows[0].id===446&&rows[0].index===346&&
       rows[0].delta.numerator==="-"+N&&rows[0].delta.denominator===D,"exact prior pixel fraction");
  const L=1n<<52n, gamma=rat(BigInt(N),BigInt(D)), W=rat(2500000000001n,2500000000000n);
  const qo=rat(63n,2n*L), qs=rat(49n,2n*L);
  const allowance=mul(rat(98n,L),W), remaining=sub(gamma,allowance);
  need(remaining[0]>0n,"gamma exceeds quantization-only allowance");
  const R=L-2n, pn=L+1n, pd=(1n<<54n)+1n;
  const ceilPositive=(n,d)=>{need(n>=0n&&d>0n,"positive ceil");return(n+d-1n)/d;};
  const oldFirst=L/4n, newFirst=1n+ceilPositive(2n*R*pn-pd,2n*pd);
  need(newFirst===oldFirst+1n&&5000000000000n<(1n<<54n),"one ULP boundary and total guard");
  return {
    schema:"hepta.canonical-law.stability-margin-hand-replay.v1",
    original_review_blob:"fd55c42bb2e750860fbcf0fa47f730ec73597a36",
    original_pixel_id:446,original_pixel_index:346,gamma:out(gamma),
    old_tree_quantization_bound:out(qo),sharp_tree_quantization_bound:out(qs),
    saved_pixel_range_upper:out(W),
    two_Q52_profiles_and_two_policies_quantization_only:out(allowance),
    remaining_required_budget_for_all_other_terms:out(remaining),
    one_ULP_counterexample:{
      old_words:["0x1.0000000000000p-2","0x1.8000000000000p-1","0x0.0p+0"],
      new_words:["0x1.0000000000001p-2","0x1.8000000000000p-1","0x0.0p+0"],
      old_counts:[oldFirst.toString(),(L-oldFirst).toString(),"0"],
      new_counts:[newFirst.toString(),(L-newFirst).toString(),"0"],TV:out(rat(1n,L))},
    unknown_terms:{batch_to_single_all_P_C_nodes:null,all_P_C_output_difference:null,
      saved_scorer_residual:null,extra_root_and_sampler_cost:null,decoder_and_delivery_cost:null},
    gamma_transferred_to_new_physical_model:false,
    scope:"Exact saved-fraction arithmetic only; no new model result or accuracy qualification."
  };
}
