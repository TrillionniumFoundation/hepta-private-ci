"use strict";
/* Deterministic finite-grid retention scan. No model or native execution. */
const started = Date.now();
const {action_min, action_max, Q, B, fees, denominators, wall_budget_ms} = protocol;
if (action_min !== 1024 || action_max !== 130048 || Q !== 65536 || B !== 10000)
  throw new Error("frozen action contract");
const summary = [];
let checks = 0, parent_fee_pairs = 0, directed_neighbours = 0;
let global_cap = 0n, global_witness = null;
const bigQ = BigInt(Q), bigB = BigInt(B);
for (const fee of fees) {
  const b = BigInt(fee);
  const row = {fee, parent_count:0, minimum_nontrivial_d:null,
    maximum_nontrivial_d:null, min_witness:null, max_witness:null,
    denominators:denominators.map(d=>({d, left_admissible:0, right_admissible:0, frozen_parents:0}))};
  for (let k=action_min; k<=action_max; k++) {
    if ((parent_fee_pairs & 4095) === 0 && Date.now()-started > wall_budget_ms)
      throw new Error("finite scan wall budget");
    const K=BigInt(k), a=K>=bigQ?K-bigQ:bigQ-K;
    const plus=bigB*K-b*a, minus=bigB*(2n*bigQ-K)-b*a;
    if (plus<=0n || minus<=0n) throw new Error("positive net returns");
    const leftLoss=bigB+(k<=Q?b:-b);
    const rightLoss=bigB+(k>=Q?b:-b);
    const left=k>action_min?plus/leftLoss:null;
    const right=k<action_max?minus/rightLoss:null;
    const cap=left===null?right:right===null?left:left>right?left:right;
    if (cap===null || cap<2n) throw new Error("valid nontrivial cap");
    for (const [direction,limit,loss,total] of [["left",left,leftLoss,plus],["right",right,rightLoss,minus]]) {
      if (limit===null) continue;
      if (!(limit*loss<=total && (limit+1n)*loss>total)) throw new Error("tight integer threshold");
      const neighbour=direction==="left"?K-1n:K+1n;
      const abs=neighbour>=bigQ?neighbour-bigQ:bigQ-neighbour;
      const nextPlus=bigB*neighbour-b*abs, nextMinus=bigB*(2n*bigQ-neighbour)-b*abs;
      const nextBad=direction==="left"?nextPlus:nextMinus;
      const nextGood=direction==="left"?nextMinus:nextPlus;
      const oldGood=direction==="left"?minus:plus;
      if (!(total-nextBad===loss && nextGood>oldGood)) throw new Error("independent neighbour net formula");
      if (!(limit*nextBad>=(limit-1n)*total && (limit+1n)*nextBad<limit*total))
        throw new Error("original retention inequalities at both threshold sides");
      directed_neighbours++;
      checks+=3;
    }
    const c=Number(cap);
    if(row.minimum_nontrivial_d===null || c<row.minimum_nontrivial_d) {
      row.minimum_nontrivial_d=c; row.min_witness={K:k,left:left===null?null:Number(left),right:right===null?null:Number(right)};
    }
    if(row.maximum_nontrivial_d===null || c>row.maximum_nontrivial_d) {
      row.maximum_nontrivial_d=c; row.max_witness={K:k,left:left===null?null:Number(left),right:right===null?null:Number(right)};
    }
    if(cap>global_cap) {global_cap=cap;global_witness={fee,K:k,left:left===null?null:Number(left),right:right===null?null:Number(right)};}
    for(const r of row.denominators) {
      const d=BigInt(r.d), l=left!==null && d<=left, q=right!==null && d<=right;
      r.left_admissible+=Number(l); r.right_admissible+=Number(q); r.frozen_parents+=Number(!l&&!q);
    }
    row.parent_count++; parent_fee_pairs++; checks++;
  }
  summary.push(row);
}
if(parent_fee_pairs!==645125 || directed_neighbours!==1290240) throw new Error("complete finite domain");
if(global_cap!==130377n) throw new Error("derived global threshold");
return {schema:"hepta.net-return.finite-grid-scan.r0",status:"passed",
  parent_fee_pairs,directed_neighbours,checks,global_maximum_nontrivial_d:Number(global_cap),
  global_witness,first_all_parent_freeze_d:Number(global_cap+1n),per_fee:summary,
  wall_ms:Date.now()-started,native_calls:0,HIA_calls:0,model_calls:0,owner_calls:0,
  new_statistical_samples:0,scope:"Exact BigInt finite verification in the tool JavaScript runtime; no native timing or isolated CPU claim."};
