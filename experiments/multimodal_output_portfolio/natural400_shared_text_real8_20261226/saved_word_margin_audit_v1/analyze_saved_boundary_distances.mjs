export function savedBoundaryDistances(r) {
  "use strict";
  const absn=x=>x<0n?-x:x,gcd=(a,b)=>{a=absn(a);while(b){let t=a%b;a=b;b=t;}return a;};
  const q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d<=0n)throw Error("Positive denominator");let g=gcd(n,d);return {n:n/g,d:d/g};};
  const add=(a,b)=>q(a.n*b.d+b.n*a.d,a.d*b.d),sub=(a,b)=>q(a.n*b.d-b.n*a.d,a.d*b.d);
  const div=(a,b)=>{if(b.n<=0n)throw Error("Positive norm");return q(a.n*b.d,a.d*b.n);};
  const cmp=(a,b)=>{let t=a.n*b.d-b.n*a.d;return t<0n?-1:t>0n?1:0;},abs=x=>q(absn(x.n),x.d);
  const H=s=>s.startsWith("-")?-BigInt("0x"+s.slice(1)):BigInt("0x"+s);
  const exact=v=>q(...v.shared_text_exact_fraction_hex_v1.map(H));
  const word=s=>{let m=/^(-?)0x([01])\.([0-9a-f]+)p([+-][0-9]+)$/.exec(s);if(!m)throw Error("F64 word");
    let n=BigInt("0x"+m[2]+m[3])*(m[1]?-1n:1n),e=Number(m[4])-4*m[3].length;
    return e>=0?q(n<<BigInt(e)):q(n,1n<<BigInt(-e));};
  const min=a=>a.reduce((x,y)=>cmp(x,y)<=0?x:y),max=a=>a.reduce((x,y)=>cmp(x,y)>=0?x:y);
  const out=x=>({numerator_hex:x.n.toString(16),denominator_hex:x.d.toString(16),
    approximate_decimal_not_used_in_checks:(Number(x.n)/Number(x.d)).toExponential(16)});
  const rv=r.construction.calls[1].return.value,W=rv.edited_rows.map(v=>v.weight16_words.map(word));
  const rows=rv.labels.map((label,i)=>{
    const t=label-33,norms=W.map((w,c)=>({c,dist:w.reduce((s,v,k)=>add(s,abs(sub(W[t][k],v))),q(0))})).filter(v=>v.c!==t);
    if(norms.some(v=>v.dist.n<=0n))throw Error("Zero feature normal requires separate treatment");
    const m=exact(rv.exact_margin_of_converted_words[i]),lower=div(m,max(norms.map(v=>v.dist))),upper=div(m,min(norms.map(v=>v.dist)));
    return {row:i,desired_ascii:label,min_competitor_weight_difference_L1:out(min(norms.map(v=>v.dist))),
      max_competitor_weight_difference_L1:out(max(norms.map(v=>v.dist))),
      exact_affine_decision_distance_Linf_lower:out(lower),exact_affine_decision_distance_Linf_upper:out(upper)};
  });
  return {schema:"shared_text.saved_exact_affine_distance_bounds.v1",
    definition:"Distance in unrestricted real16 feature coordinates to at least one target/competitor equality hyperplane; weights fixed, bias included in saved margin.",
    bound:"For m_i=min_c margin_ic>0 and all L_ic>0: m_i/max_c L_ic <= min_c margin_ic/L_ic <= m_i/min_c L_ic.",
    scope:"No new affine logits or perturbation evaluation, no claim that a full400 physical readout can realize these independent feature perturbations; exact feature-space geometry only.",
    model_calls:0,LP_calls:0,rows};
}
