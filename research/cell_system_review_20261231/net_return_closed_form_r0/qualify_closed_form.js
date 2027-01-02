"use strict";
const started=Date.now();
const Q=65536n, B=10000n, MIN=1024n, MAX=130048n;
let checks=0, interval_checks=0;
function need(v,message){if(!v) throw new Error(message); checks++;}
function net(K,b){const a=K>=Q?K-Q:Q-K;return [B*K-b*a,B*(2n*Q-K)-b*a];}
function bounds(parent,fee,d){
  const [positive,negative]=net(parent,fee);
  const tp=positive-positive/d, tm=negative-negative/d, bq=fee*Q;
  let numerator,denominator;
  if(tp<=B*Q){numerator=tp+bq;denominator=B+fee;}
  else{numerator=tp-bq;denominator=B-fee;}
  const rawLower=(numerator+denominator-1n)/denominator;
  const rawUpper=tm>=B*Q?((2n*B-fee)*Q-tm)/(B-fee):((2n*B+fee)*Q-tm)/(B+fee);
  return [rawLower<MIN?MIN:rawLower,rawUpper>MAX?MAX:rawUpper];
}
function audit(parent,fee,d,L,U){
  const [p,m]=net(parent,fee), [lp]=net(L,fee), [,um]=net(U,fee);
  need(L>=MIN && L<=parent && U>=parent && U<=MAX,"feasible parent");
  need(d*lp>=(d-1n)*p && d*um>=(d-1n)*m,"original endpoint inequalities");
  if(L>MIN) need(d*net(L-1n,fee)[0]<(d-1n)*p,"tight lower");
  if(U<MAX) need(d*net(U+1n,fee)[1]<(d-1n)*m,"tight upper");
  interval_checks++;
}
need(expected.length===225,"all original exact-reference intervals");
const recorded=[];
for(const row of expected){
  const p=BigInt(row.parent), b=BigInt(row.fee), d=BigInt(row.denominator);
  const [L,U]=bounds(p,b,d);
  need(L===BigInt(row.lower) && U===BigInt(row.upper),"original exact interval bytes");
  audit(p,b,d,L,U);
  recorded.push({parent:row.parent,fee:row.fee,denominator:row.denominator,lower:Number(L),upper:Number(U)});
}
const totals=[];
for(const fee of protocol.fees){
  const b=BigInt(fee);
  let pairs=0,edge_nontrivial=0,edge_frozen=0;
  for(let K=1024;K<=130048;K++){
    if((K&4095)===0 && Date.now()-started>protocol.wall_budget_ms) throw new Error("whole scan wall budget");
    const p=BigInt(K),[nplus,nminus]=net(p,b);
    const left=K>1024?nplus/(B+(K<=65536?b:-b)):0n;
    const right=K<130048?nminus/(B+(K>=65536?b:-b)):0n;
    const D=left>right?left:right;
    const [L,U]=bounds(p,b,D);
    audit(p,b,D,L,U);
    need(L<U,"largest nontrivial denominator");
    const [Lf,Uf]=bounds(p,b,D+1n);
    audit(p,b,D+1n,Lf,Uf);
    need(Lf===p && Uf===p,"first parent-specific frozen denominator");
    pairs++;edge_nontrivial++;edge_frozen++;
  }
  totals.push({fee,pairs,edge_nontrivial,edge_frozen});
}
need(interval_checks===1290475,"original225 plus two critical intervals for every parent-fee pair");
return {schema:"hepta.net-return.closed-form-reference.r0",status:"passed",
  checks,interval_checks,original_exact_intervals:recorded,full_domain:totals,
  formula_integer_divisions_per_interval:4,loop_iterations_per_interval:0,
  wall_ms:Date.now()-started,native_calls:0,HIA_calls:0,model_calls:0,owner_calls:0,
  new_statistical_samples:0,automatic_retries:0,
  scope:"New exact BigInt endpoint implementation against frozen original intervals and every critical grid boundary; not native performance."};
