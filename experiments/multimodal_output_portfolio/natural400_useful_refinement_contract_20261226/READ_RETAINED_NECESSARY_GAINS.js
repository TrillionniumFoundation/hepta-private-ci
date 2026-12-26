function readSavedNecessaryGains(saved) {
  const gcd=(a,b)=>{a=a<0n?-a:a;while(b){const t=a%b;a=b;b=t;}return a;};
  const Q=(n,d=1n)=>{if(d<=0n)throw Error("positive denominator required");const g=gcd(n,d);return [n/g,d/g];};
  const add=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
  const mul=(a,b)=>Q(a[0]*b[0],a[1]*b[1]);
  const gt=(a,b)=>a[0]*b[1]>b[0]*a[1];
  const out=a=>({numerator:a[0].toString(),denominator:a[1].toString()});
  if(saved.passed!==true||saved.rows.length!==8)throw Error("eight validated retained rows required");
  const P=Q(1n,2000n), extra=mul(Q(19n),P), rho=Q(1n,20n), kappa=Q(1n,50n);
  const threshold=e=>{const y=add(e,extra);return add(extra,add(mul(rho,y),mul(kappa,mul(mul(y,y),y))));};
  const common=threshold(Q(7n,10n));
  const rows=saved.rows.map(r=>{
    const m=r.root_emit_value_M,e=Q(BigInt(m.numerator),BigInt(m.denominator));
    if(!gt(e,Q(7n,10n)))throw Error("retained root does not exceed 7/10");
    return {row:r.row,bank_index:r.bank_index,root_emit:out(e),root_emit_above_7_over_10:true,
      necessary_gross_gain_strict_lower_bound:out(threshold(e)),greater_than_common_lower_bound:gt(threshold(e),common)};
  });
  return {schema:"retained-root-necessary-gain.v1",source_check_blob:"b0fd0b6b3a33ecd3e468d7759e63402c6f60e1b0",
    source_result_blob:saved.source_result_blob,source_result_sha256:saved.source_result_sha256,owner:saved.owner,
    rows,common_strict_lower_bound:out(common),rho_lower:out(rho),kappa_lower:out(kappa),
    scope:"Exact retained root words, ideal real tariff P=1/2000. Necessary for a future root-anchored refinement to beat matching static in a row; not applied to the new shared-text owner.",
    model_calls:0,C0_calls:0,exp_log_calls:0};
}
