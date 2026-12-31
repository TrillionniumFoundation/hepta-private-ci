'use strict';
const ok=require('node:assert/strict').ok;
function analyse(r){
  const m=r.results.theta,s=m.scores,n=s.mixture.n;
  const keys=['pooled','cold','frozen','warm'],x=keys.map(k=>n*s[k].nll),lo=Math.min(...x);
  const w=x.map(t=>Math.exp(lo-t)),z=w.reduce((a,b)=>a+b),ideal=lo-Math.log(z/4);
  const posterior=Object.fromEntries(keys.map((k,i)=>[k,w[i]/z]));
  const addresses=m.audit.addresses;
  const q=addresses.map(v=>v/n);
  const bits=q.reduce((h,p)=>p?h-p*Math.log2(p):h,0);
  const margins=(b)=>({excess_total_nll:n*(s.mixture.nll-b.nll),
    excess_brier:s.mixture.brier-b.brier,correct_difference:s.mixture.correct-b.correct});
  const comparisons={cold_mix:s.cold_mix,lag:r.results.lag.scores.mixture,order_mix:r.order_mix,
    erased:r.results.erase.scores.mixture,pooled:s.pooled,shift:r.results.shift.scores.mixture};
  const latest=Object.fromEntries(Object.entries(comparisons).map(([k,b])=>[k,margins(b)]));
  const pass=b=>b.excess_total_nll<0&&b.excess_brier<=0;
  ok(r.primary===(pass(latest.cold_mix)&&pass(latest.lag)));
  ok(Math.abs(n*s.mixture.nll-ideal)<=n*1e-6);
  ok(Object.values(r.results).every(a=>a.audit.maxNorm<=12&&a.audit.maxPrefixRegret<=Math.log(4)+n*1e-6));
  return {source_only_log_disadvantage_vs_pooled:x[2]-x[0],ideal_total_nll:ideal,
    materialized_minus_ideal:n*s.mixture.nll-ideal,posterior,primary:r.primary,comparisons:latest,
    address_entropy_bits:bits,theta_positive_positions:addresses[1]+addresses[3],
    theta_negative_or_tied_positions:addresses[0]+addresses[2],
    source_probability:m.frozen.map(t=>.01+.98/(1+Math.exp(-8*t))),
    last_forecast_probability:m.final.map(t=>.01+.98/(1+Math.exp(-8*t)))};
}

console.log(JSON.stringify(analyse(require('./rain_route_result.json')),null,2));
