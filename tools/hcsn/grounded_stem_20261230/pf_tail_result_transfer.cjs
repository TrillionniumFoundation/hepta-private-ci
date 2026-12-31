'use strict';
// Derived conditional consequence, not a second candidate-selection rule.
// Check a common radius via the already archived integer evidence bounds.
const ok=require('node:assert/strict').ok;
const orig=require('./pf_saturation_result_verify.json');
const extra=require('./pf_tail_result.json');
const clock=require('./pf_saturation_check.json');
ok(extra.namespace==='1552ebc0922fba3a1cc6492f425748f126f16d64');
ok(extra.primary&&extra.N===65536&&orig.reports.length===6);
const W=1n<<32n;
const znum=W+200000n,zden=W*200000n;   // 1/200000 + 2^-32
const reports=orig.reports.map(({scene,evidence},i)=>{
  const [name,n,p,h]=clock.scenes[i];
  ok(scene===name&&[.6,.65,.8].includes(p)&&[0,.125,.25].includes(h));
  // Effective discrete probabilities of the 32-bit generator in the ideal model.
  const digits=BigInt(Math.ceil(p*2**32)),switchDigits=BigInt(h*2**32);
  ok(10n*W*W<=63n*digits*(W-digits));
  if(h)ok(10n*W*W<=92n*switchDigits*(W-switchDigits));
  const t=i===0||i===3?5:-2,N=8192+(i===3?extra.N:0);
  const e=i===3?BigInt(extra.combined.lowerNano):BigInt(evidence.floorMillionths);
  const unit=i===3?1000000000n:1000000n;
  // E(tau+1/6000) >= E(tau) * [1-1024/(6000*(1-tau))]^(N/1024).
  const d=BigInt(60*(100-t)),k=BigInt(N/1024);
  const a=e*(d-1024n)**k,b=unit*d**k;
  ok(a>120n*b);
  // Chi^2 <= w/(1-w) for w=sum (p-q)^2/[p(1-p)]<1.
  const L=BigInt(63*n+(h?92*(n-1):0));
  const A=L*znum*znum,B=10n*zden*zden;
  ok(A<B&&6000n**2n*A<B-A);
  return {scene,observations:n,independentUnits:N,
          baseThresholdPP:t,emissionNumerator:String(digits),hazardNumerator:String(switchDigits),
          evidenceFloorMillionths:String(a*1000000n/b),
          variationUpperApprox:Math.sqrt(Number(A)/Number(B-A)),strict:true};
});
console.log(JSON.stringify({extraMean:1/6000,nominalRateRadius:1/200000,
                            probabilityDenominator:String(W),reports},null,2));
