export default function reviewLP(r) {
  const abs=x=>x<0n?-x:x,gcd=(a,b)=>{a=abs(a);while(b){const t=a%b;a=b;b=t;}return a;};
  const q=(n,d=1n)=>{if(d<=0n)throw Error("denominator");const g=gcd(n,d);return[n/g,d/g];};
  const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]),neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b)),cmp=(a,b)=>{const d=a[0]*b[1]-b[0]*a[1];return d<0n?-1:d>0n?1:0;},qa=a=>[abs(a[0]),a[1]],div=(a,b)=>b[0]>0n?q(a[0]*b[1],a[1]*b[0]):q(-a[0]*b[1],-a[1]*b[0]);
  const from=x=>q(BigInt(x.fraction_numerator_decimal??x.numerator),BigInt(x.fraction_denominator_decimal??x.denominator)),same=(a,b)=>cmp(a,b)===0,encode=a=>({numerator:String(a[0]),denominator:String(a[1])}),zero=q(0n),one=q(1n),four=q(4n);
  const hx=s=>{const m=/^(-?)0x([0-9a-f]+)(?:\.([0-9a-f]+))?p([+-][0-9]+)$/.exec(s);if(!m)throw Error("hex");let n=BigInt("0x"+m[2]+(m[3]??""));if(m[1])n=-n;const e=Number(m[4])-4*(m[3]?.length??0);return e>=0?q(n<<BigInt(e)):q(n,1n<<BigInt(-e));};
  const X=r.feature_binding.feature_words.map(a=>[...a.map(hx),one]),W=r.solver_inspection.proposal.edited_rows.map(a=>[...a.weight16_words.map(hx),hx(a.bias_word)]),labels=[97,105,105,101,116,97,110,112],used=[97,101,105,110,112,116];
  if(X.length!==8||W.length!==94||JSON.stringify(r.labels)!==JSON.stringify(labels))throw Error("geometry");
  if(W.some(a=>a.length!==17||a.some(x=>cmp(qa(x),four)>0)))throw Error("primal box");
  const gamma=q(17n,(1n<<53n)-17n),under=div(q(33n,1n<<1075n),sub(one,q(17n,1n<<53n)));let minimum=null,lower=null,radius=one;
  const norms=W.map(w=>w.slice(0,16).reduce((s,x)=>add(s,qa(x)),zero));let margins=0;
  for(let i=0;i<8;i++){
    const products=W.map(w=>w.map((x,k)=>mul(x,X[i][k]))),logs=products.map(a=>a.reduce(add,zero)),errors=products.map(a=>add(mul(gamma,a.reduce((s,x)=>add(s,qa(x)),zero)),under)),t=labels[i]-33;
    for(let c=0;c<94;c++)if(c!==t){
      const m=sub(logs[t],logs[c]),l=sub(m,add(errors[t],errors[c]));
      const dn=W[t].slice(0,16).reduce((s,x,k)=>add(s,qa(sub(x,W[c][k]))),zero),den=add(dn,mul(gamma,add(norms[t],norms[c])));
      if(minimum===null||cmp(m,minimum)<0)minimum=m;if(lower===null||cmp(l,lower)<0)lower=l;
      if(den[0]!==0n){const rr=div(l,den);if(cmp(rr,radius)<0)radius=rr;}margins++;
    }
  }
  if(cmp(lower,zero)<=0)throw Error("positive margin");
  if(!same(minimum,from(r.candidate_certificate.minimum_exact_margin))||!same(lower,from(r.candidate_certificate.certified_margin_lower))||!same(div(radius,q(2n)),from(r.candidate_certificate.closed_half_radius)))throw Error("primal arithmetic");
  const lam=r.dual_upper.lambda_exact.map(from);if(lam.length!==48||lam.some(x=>x[0]<0n)||!same(lam.reduce(add,zero),one))throw Error("dual simplex");
  const combo=Array.from({length:119},()=>zero);let at=0;
  for(let i=0;i<8;i++){const t=used.indexOf(labels[i]);for(let c=0;c<7;c++)if(c!==t){const l=lam[at++];for(let k=0;k<17;k++){combo[t*17+k]=add(combo[t*17+k],mul(l,X[i][k]));combo[c*17+k]=sub(combo[c*17+k],mul(l,X[i][k]));}}}
  if(combo.some((x,k)=>!same(x,from(r.dual_upper.combined119_exact[k]))))throw Error("dual coordinates");
  const upper=mul(four,combo.reduce((s,x)=>add(s,qa(x)),zero)),gap=sub(upper,minimum);
  if(gap[0]<0n||!same(upper,from(r.dual_upper.upper_bound))||!same(gap,from(r.decision.exact_candidate_to_upper_gap)))throw Error("weak duality");
  const words=["current_ce_word","current_ndu_word","candidate_ce_word","candidate_ndu_word"].map(k=>r[k].hex);if(new Set(words).size!==1)throw Error("CE");
  for(const row of r.decision.per_row)if(JSON.stringify(row.current_payloads)!==JSON.stringify(row.candidate_payloads))throw Error("payload");
  return{status:"PASSED_ROOT_EXACT_RECOMPUTATION",method:"Independent JavaScript BigInt rational arithmetic on complete original saved F64 words; no LP/model/codec replay",candidate_logits:752,candidate_margins:margins,dual_constraints:48,dual_coordinates:119,candidate_margin:encode(minimum),conditional_RN_margin_lower:encode(lower),conditional_closed_half_radius:encode(div(radius,q(2n))),dual_upper:encode(upper),exact_primal_dual_gap:encode(gap),primal_feasible:true,dual_simplex_exact:true,CE_NDU_identical_word:words[0],payload_pairs_full_json_equal:32,interpretation:"Exact primal lower and weak-duality upper bracket the frozen-feature box-constrained max-margin optimum. The conditional numerical radius is not a full physical-state, F32, arbitrary-BLAS or generalization result; quality gain remains zero."};
}
