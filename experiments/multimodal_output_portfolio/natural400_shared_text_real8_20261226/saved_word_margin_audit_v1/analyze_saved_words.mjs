export function auditSavedResult(r) {
  "use strict";
  const fail=m=>{throw Error(m);};
  const need=(b,m)=>{if(!b)fail(m);};
  const counts={rational_add:0,rational_subtract:0,rational_multiply:0,rational_divide:0,
    comparisons:0,f32_word_quantizations:0,saved_logit_margin_subtractions:0,
    new_affine_predictions:0,new_matrix_inverses:0,new_gram_constructions:0,new_LP_solves:0,
    model_calls:0,codec_calls:0,new_target_reads:0};
  const absI=n=>n<0n?-n:n;
  const gcd=(a,b)=>{a=absI(a);b=absI(b);while(b){let t=a%b;a=b;b=t;}return a;};
  const Q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);need(d!==0n,"Zero denominator");
    if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return {n:n/g,d:d/g};};
  const Z=Q(0),O=Q(1);
  const add=(a,b)=>{counts.rational_add++;return Q(a.n*b.d+b.n*a.d,a.d*b.d);};
  const sub=(a,b)=>{counts.rational_subtract++;return Q(a.n*b.d-b.n*a.d,a.d*b.d);};
  const mul=(a,b)=>{counts.rational_multiply++;return Q(a.n*b.n,a.d*b.d);};
  const div=(a,b)=>{counts.rational_divide++;return Q(a.n*b.d,a.d*b.n);};
  const abs=a=>({n:absI(a.n),d:a.d});
  const cmp=(a,b)=>{counts.comparisons++;let x=a.n*b.d-b.n*a.d;return x<0n?-1:x>0n?1:0;};
  const eq=(a,b)=>cmp(a,b)===0;
  const sum=a=>a.reduce(add,Z);
  const max=a=>a.reduce((x,y)=>cmp(x,y)>=0?x:y);
  const min=a=>a.reduce((x,y)=>cmp(x,y)<=0?x:y);
  const pow2=k=>k>=0?Q(1n<<BigInt(k)):Q(1n,1n<<BigInt(-k));
  const hexInt=s=>{need(typeof s==="string"&&/^-?(0|[1-9a-f][0-9a-f]*)$/.test(s),"Hex integer");
    return s[0]==="-"?-BigInt("0x"+s.slice(1)):BigInt("0x"+s);};
  function exact(v) {
    need(v&&typeof v==="object","Exact record");
    if(Object.keys(v).length===1&&v.shared_text_exact_fraction_hex_v1) {
      const a=v.shared_text_exact_fraction_hex_v1;need(a.length===2,"Exact pair");
      const n=hexInt(a[0]),d=hexInt(a[1]);need(d>0n&&gcd(n,d)===1n,"Canonical reduced fraction");
      return Q(n,d);
    }
    need(Object.keys(v).length===2&&/^-?(0|[1-9][0-9]*)$/.test(v.fraction_numerator_decimal)
      &&/^[1-9][0-9]*$/.test(v.fraction_denominator_decimal),"Decimal fraction");
    const n=BigInt(v.fraction_numerator_decimal),d=BigInt(v.fraction_denominator_decimal);
    need(gcd(n,d)===1n,"Reduced decimal fraction");return Q(n,d);
  }
  function word(s) {
    need(typeof s==="string"&&s.length<=32,"F64 hex word");
    const m=/^(-?)0x([01])\.([0-9a-f]+)p([+-][0-9]+)$/.exec(s);
    need(m!==null,"Finite canonical-shaped F64 word");
    const k=Number(m[4])-4*m[3].length;
    const n=BigInt("0x"+m[2]+m[3])*(m[1]? -1n:1n);
    return mul(Q(n),pow2(k));
  }
  function littleWord(s) {
    need(/^[0-9a-f]{16}$/.test(s),"F64 little endian word");
    let bits=0n;for(let k=0;k<8;k++)bits|=BigInt("0x"+s.slice(2*k,2*k+2))<<BigInt(8*k);
    const sign=bits>>63n,ex=Number((bits>>52n)&2047n),f=bits&((1n<<52n)-1n);
    need(ex<2047,"Finite binary word");
    const significand=ex===0?f:f+(1n<<52n),e=ex===0?-1074:ex-1075;
    return mul(Q(sign?-significand:significand),pow2(e));
  }
  function roundedEven(n,d) {
    need(n>=0n&&d>0n,"RNE nonnegative inputs");
    const a=n/d,rem=n%d,two=2n*rem;
    return a+(two>d||(two===d&&(a&1n)===1n)?1n:0n);
  }
  function binary32(q) {
    counts.f32_word_quantizations++;
    if(q.n===0n)return {value:Z,bits:"00000000",normal_or_zero:true};
    const negative=q.n<0n,a=abs(q);
    let e=a.n.toString(2).length-a.d.toString(2).length;
    if(cmp(a,pow2(e))<0)e--;
    need(e<=127,"No F32 overflow in word conversion");
    let exponent,fraction,significand;
    if(e>=-126) {
      const scaled=div(a,pow2(e-23));
      significand=roundedEven(scaled.n,scaled.d);
      if(significand===(1n<<24n)){significand>>=1n;e++;}
      need(e<=127,"RNE F32 overflow");
      exponent=e+127;fraction=significand-(1n<<23n);
    } else {
      const scaled=div(a,pow2(-149));significand=roundedEven(scaled.n,scaled.d);
      if(significand>=(1n<<23n)){exponent=1;fraction=0n;}else{exponent=0;fraction=significand;}
    }
    const bits=(negative?1n<<31n:0n)|(BigInt(exponent)<<23n)|fraction;
    const magnitude=mul(Q(exponent===0?fraction:fraction+(1n<<23n)),
      pow2(exponent===0?-149:exponent-150));
    return {value:negative?Q(-magnitude.n,magnitude.d):magnitude,
      bits:bits.toString(16).padStart(8,"0"),normal_or_zero:exponent!==0||fraction===0n};
  }
  function approximate(q) {
    if(q.n===0n)return "0";
    const an=absI(q.n),ad=q.d,bn=an.toString(2).length,bd=ad.toString(2).length;
    const sn=Math.max(0,bn-52),sd=Math.max(0,bd-52);
    return ((q.n<0n?-1:1)*Number(an>>BigInt(sn))/Number(ad>>BigInt(sd))*2**(sn-sd)).toExponential(16);
  }
  const pack=q=>({numerator_hex:q.n.toString(16),denominator_hex:q.d.toString(16),
    approximate_decimal_not_used_in_checks:approximate(q)});
  need(r.schema==="natural400.shared-text.real8.interpolation.static.v1.result","Original result profile");
  need(r.passed===true&&r.accepted===true,"Original successful result");
  need(r.source_manifest==="d0bda490f45aed5f0bc38c5ef0c75a45e7d8a78c7b7dbcfd0e0f0f448e25f0a8","Original source");
  const ev=r.construction.calls[0].return.value,rv=r.construction.calls[1].return.value;
  need(ev.status==="EXACT_REAL_PROPOSAL"&&rv.status==="F64_WORD_PROPOSAL","Original constructor outcomes");
  const labels=ev.labels,words=ev.feature_words;
  need(labels.length===8&&new Set(labels).size===6&&ev.full_row_rank===true,"Original row/class/rank report");
  need(JSON.stringify(labels)===JSON.stringify(r.labels.labels)
    &&JSON.stringify(labels)===JSON.stringify(rv.labels),"Shared labels");
  need(JSON.stringify(words)===JSON.stringify(r.feature_binding.feature_words)
    &&JSON.stringify(words)===JSON.stringify(rv.source_feature_words),"Shared saved feature words");
  need(words.every(x=>x.length===16)&&r.feature_binding.feature_bytes_f64le.bytes===1024,"128 feature words");
  const X=words.map(row=>row.map(word));
  const raw=r.feature_binding.feature_bytes_f64le.hex;
  need(raw.length===2048,"Feature byte length");
  for(let i=0;i<8;i++)for(let k=0;k<16;k++)
    need(eq(X[i][k],littleWord(raw.slice(16*(16*i+k),16*(16*i+k+1)))),"Feature bytes versus hex words");
  const phi=X.map(row=>[...row,O]);
  const alpha=exact(ev.alpha);need(cmp(alpha,Z)>0&&cmp(alpha,O)<0,"Scaled alpha range");
  const A=ev.matrix17x94.map(row=>row.map(exact));
  need(A.length===17&&A.every(row=>row.length===94),"Exact proposal shape");
  const peak=max(A.flat().map(abs));need(eq(peak,Q(4)),"Saved scaled maximum exactly4");
  need(ev.exact_logits.length===8&&ev.exact_logits.every(row=>row.length===94),"Saved exact logit shape");
  for(let i=0;i<8;i++)for(let c=0;c<94;c++)
    need(eq(exact(ev.exact_logits[i][c]),c===labels[i]-33?alpha:Z),"Saved exact interpolation return");
  need(rv.edited_rows.length===94,"Complete converted rows");
  const W=rv.edited_rows.map((row,c)=>{
    need(row.ascii===c+33&&row.flattened_output_row===290+c&&row.weight16_words.length===16,"ASCII layout");
    return [...row.weight16_words,row.bias_word].map(word);
  });
  need(W.every(row=>row.every(v=>cmp(abs(v),Q(4))<=0)),"Stored box");
  const Wexact=Array.from({length:94},(_,c)=>A.map(row=>row[c]));
  const minNonzero=arr=>min(arr.map(abs).filter(x=>x.n!==0n));
  const f32X=X.map(row=>row.map(binary32));
  const f32W=W.map(row=>row.map(binary32));
  need(f32X.flat().every(v=>v.normal_or_zero)&&f32W.flat().every(v=>v.normal_or_zero),"No nonzero F32 subnormal inputs");
  const u64=pow2(-53),u32=pow2(-24);
  const gamma=u=>div(mul(Q(17),u),sub(O,mul(Q(17),u)));
  const g64=gamma(u64),g32=gamma(u32);
  const rowOutputs=[];let minProduct64=null,minProduct32=null,maxAbsoluteSum=Z;
  const minProduct=(current,v)=>v.n===0n?current:current===null?abs(v):min([current,abs(v)]);
  const all32EqualPairs=[],featurePairs=[];
  const norms=W.map(w=>sum(w.slice(0,16).map(abs)));
  for(let i=0;i<8;i++) {
    const target=labels[i]-33,m=exact(rv.exact_margin_of_converted_words[i]);
    const actual=r.decision.per_row[i],savedMargin=exact(actual.actual_F64_logits_margin);
    need(actual.row===i&&actual.desired_code===labels[i]&&actual.actual_strict_winner===true,"Saved actual row identity");
    const savedLogits=actual.actual_F64_logits_word_hex.map(word);
    need(savedLogits.length===94,"Saved94 machine logits");
    const diffs=savedLogits.filter((_,c)=>c!==target).map(v=>{counts.saved_logit_margin_subtractions++;return sub(savedLogits[target],v);});
    need(eq(min(diffs),savedMargin)&&cmp(savedMargin,Z)>0,"Saved actual margin recomputation");
    const E64=[],E32=[],Rconv=[],Sabs=[];
    for(let c=0;c<94;c++) {
      const products=phi[i].map((x,k)=>mul(x,W[c][k]));
      for(const v of products)minProduct64=minProduct(minProduct64,v);
      const sa=sum(products.map(abs));Sabs.push(sa);maxAbsoluteSum=max([maxAbsoluteSum,sa]);
      E64.push(mul(g64,sa));
      const rc=sum(phi[i].map((x,k)=>mul(abs(x),abs(sub(W[c][k],Wexact[c][k])))));
      Rconv.push(rc);
      const quantErrors=[];
      const p32=[];
      for(let k=0;k<16;k++) {
        const dx=abs(sub(f32X[i][k].value,X[i][k])),dw=abs(sub(f32W[c][k].value,W[c][k]));
        quantErrors.push(add(add(mul(abs(X[i][k]),dw),mul(abs(W[c][k]),dx)),mul(dx,dw)));
        const vp=mul(f32X[i][k].value,f32W[c][k].value);p32.push(abs(vp));
        minProduct32=minProduct(minProduct32,vp);
      }
      quantErrors.push(abs(sub(f32W[c][16].value,W[c][16])));p32.push(abs(f32W[c][16].value));
      E32.push(add(sum(quantErrors),mul(g32,sum(p32))));
    }
    const rivals=Array.from({length:94},(_,c)=>c).filter(c=>c!==target);
    const pair64=rivals.map(c=>add(E64[target],E64[c]));
    const pair32=rivals.map(c=>add(E32[target],E32[c]));
    const conversionPairs=rivals.map(c=>add(Rconv[target],Rconv[c]));
    const max64=max(pair64),max32=max(pair32),maxConvert=max(conversionPairs);
    const lb64=sub(m,max64),lb32=sub(m,max32),lbFromAlpha=sub(sub(alpha,maxConvert),max64);
    let radius=null;
    for(let c=0;c<94;c++)if(c!==target) {
      const l1=sum(W[target].slice(0,16).map((v,k)=>abs(sub(v,W[c][k]))));
      const denominator=add(l1,mul(g64,add(norms[target],norms[c])));
      const numerator=sub(m,add(E64[target],E64[c]));
      if(denominator.n!==0n) {
        const rr=div(numerator,denominator);radius=radius===null?rr:min([radius,rr]);
      }
    }
    rowOutputs.push({row:i,desired_ascii:labels[i],saved_exact_converted_margin:pack(m),
      saved_actual_F64_margin:pack(savedMargin),exact_to_converted_error_pair_upper:pack(maxConvert),
      F64_pair_roundoff_upper:pack(max64),F64_margin_lower:pack(lb64),
      F64_alpha_based_margin_lower:pack(lbFromAlpha),
      F64_bound_certifies_same_saved_input:cmp(lb64,Z)>0&&cmp(lbFromAlpha,Z)>0,
      F32_conversion_plus_roundoff_pair_upper:pack(max32),F32_margin_lower:pack(lb32),
      F32_bound_certifies_same_saved_input:cmp(lb32,Z)>0,
      input_linf_strict_radius_F64_sufficient:pack(radius),
      F64_margin_to_error_ratio:pack(div(m,max64)),
      F32_error_to_margin_ratio:pack(div(max32,m)),
      max_absolute_dot_plus_bias:pack(max(Sabs))});
  }
  for(let i=0;i<8;i++)for(let j=i+1;j<8;j++) {
    const difference=X[i].map((v,k)=>abs(sub(v,X[j][k]))),l1=sum(difference),linf=max(difference);
    const same32=f32X[i].every((v,k)=>eq(v.value,f32X[j][k].value));
    if(same32)all32EqualPairs.push({i,j,different_labels:labels[i]!==labels[j]});
    featurePairs.push({i,j,different_labels:labels[i]!==labels[j],l1:pack(l1),linf:pack(linf),
      boxed_uniform_margin_upper:labels[i]!==labels[j]?pack(mul(Q(4),l1)):null});
  }
  const P=div(Q(4),alpha),WstarFrobeniusSquared=div(sum(A.flat().map(v=>mul(v,v))),mul(alpha,alpha));
  const unseen=Array.from({length:94},(_,c)=>c+33).filter(c=>!labels.includes(c));
  need(unseen.every(c=>W[c-33].every(v=>v.n===0n)),"All88 unused class vectors zero in saved proposal");
  const exact0=Q(1n,1n<<1074n),exact32=Q(1n,1n<<149n);
  // Every exact sum of dyadic products is a multiple of the smallest product quantum.
  const dyadicExponent=q=>{let d=q.d,n=absI(q.n);if(n===0n)return null;
    need((d&(d-1n))===0n,"Dyadic input");let v=0;while((n&1n)===0n){n>>=1n;v++;}
    return v-(d.toString(2).length-1);};
  const productQuantum64=Math.min(...phi.flat().map(dyadicExponent).filter(v=>v!==null))
      +Math.min(...W.flat().map(dyadicExponent).filter(v=>v!==null));
  const productQuantum32=Math.min(...f32X.flat().map(v=>dyadicExponent(v.value)).filter(v=>v!==null),0)
      +Math.min(...f32W.flat().map(v=>dyadicExponent(v.value)).filter(v=>v!==null));
  const all64=rowOutputs.every(x=>x.F64_bound_certifies_same_saved_input);
  const all32=rowOutputs.every(x=>x.F32_bound_certifies_same_saved_input);
  const qmin=items=>items.reduce((a,b)=>cmp(exactPacked(a),exactPacked(b))<=0?a:b);
  const exactPacked=v=>Q(hexInt(v.numerator_hex),hexInt(v.denominator_hex));
  return {schema:"shared_text.saved_word_margin_audit.v1",scope:{
    reads:"Original retained RESULT values only; no new bank/target access",
    original_success_unchanged:true,old_result_no_rewrite:true,
    constructor_inverse_not_reexecuted:true,old_pure8_not_reexecuted:true,
    exact_affine_logits_not_recomputed:true,
    original_exact_interpolation_identity:"Original saved exact_logits and previously checked construction provenance; no new matrix-vector forward",
    error_model:"IEEE RN binary64 or binary32, 16 products + bias, gamma17; no mixed precision, TF32, arbitrary approximate GEMM or unbounded readout changes",
    conversion:"RN-even F32 word quantization of saved128+1598 words is exact integer analysis, not F32 model inference",
    proof_failure_not_prediction_failure:true},
    owner:r.selected_owner_identity,source_manifest:r.source_manifest,published_commit:r.published_commit,
    feature_sha256:r.feature_binding.feature_sha256,labels,distinct_labels:[...new Set(labels)].sort((a,b)=>a-b),
    alpha:pack(alpha),unscaled_peak:pack(P),kappa_phi_lower_from_peak:pack(P),
    kappa_gram_lower_from_peak:pack(mul(P,P)),
    kappa_phi_squared_lower_from_frobenius:pack(WstarFrobeniusSquared),
    scaled_peak:pack(peak),zero_unused_classes:unseen.length,
    minimum_nonzero_feature:pack(minNonzero(X.flat())),minimum_nonzero_weight:pack(minNonzero(W.flat())),
    min_nonzero_exact_product64:pack(minProduct64),min_nonzero_exact_product32:pack(minProduct32),
    smallest_product_quantum_exponent64:productQuantum64,
    smallest_product_quantum_exponent32:productQuantum32,
    minimum_product_quantum_above_normal64:productQuantum64>=-1022,
    minimum_product_quantum_above_normal32:productQuantum32>=-126,
    max_absolute_dot_plus_bias:pack(maxAbsoluteSum),gamma17_F64:pack(g64),gamma17_F32:pack(g32),
    rows:rowOutputs,pairs:featurePairs,F32_equal_rows:all32EqualPairs,
    min_saved_actual_margin:qmin(rowOutputs.map(x=>x.saved_actual_F64_margin)),
    min_saved_converted_margin:qmin(rowOutputs.map(x=>x.saved_exact_converted_margin)),
    min_F64_margin_lower:qmin(rowOutputs.map(x=>x.F64_margin_lower)),
    min_strict_input_radius:qmin(rowOutputs.map(x=>x.input_linf_strict_radius_F64_sufficient)),
    all_F64_same_input_certified:all64,all_F32_same_input_certified:all32,
    F32_uncertified_rows:rowOutputs.filter(x=>!x.F32_bound_certifies_same_saved_input).map(x=>x.row),
    original_actual_CE_word:r.candidate_ce_word,original_actual_CE_delta:r.decision.candidate_CE_minus_current,
    actual_derived_analysis_counts:counts};
}
