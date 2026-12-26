export default function reviewNewHeadF32(lp, observed) {
  const abs=n=>n<0n?-n:n,gcd=(a,b)=>{a=abs(a);while(b){let t=a%b;a=b;b=t;}return a;};
  const q=(n,d=1n)=>{if(d<=0n)throw Error("positive denominator");const g=gcd(n,d);return[n/g,d/g];};
  const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>q(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]),cmp=(a,b)=>a[0]*b[1]-b[0]*a[1],aq=a=>[abs(a[0]),a[1]],zero=q(0n),one=q(1n);
  const hex=s=>{const m=/^(-?)0x([0-9a-f]+)(?:\.([0-9a-f]+))?p([+-][0-9]+)$/.exec(s);if(!m)throw Error("finite F64 hex");let n=BigInt("0x"+m[2]+(m[3]??""));if(m[1])n=-n;const e=Number(m[4])-4*(m[3]?.length??0);return e>=0?q(n<<BigInt(e)):q(n,1n<<BigInt(-e));};
  const from=x=>q(BigInt(x.fraction_numerator_decimal),BigInt(x.fraction_denominator_decimal));
  const encode=x=>({numerator:String(x[0]),denominator:String(x[1])});
  // Integer nearest-even rounding. Arithmetic here does not call Math.fround or a model.
  const rn32=x=>{
    if(!x[0])return zero;
    const n=abs(x[0]),d=x[1];let e=n.toString(2).length-d.toString(2).length;
    if(e>=0?n<d<<BigInt(e):n<<BigInt(-e)<d)e--;
    if(e>127)throw Error("outside declared finite F32 profile");
    const shift=Math.max(e-23,-149);
    let a=n,b=d;if(shift>=0)b<<=BigInt(shift);else a<<=BigInt(-shift);
    let m=a/b,rem=a%b;if(2n*rem>b||(2n*rem===b&&(m&1n)))m++;
    if(x[0]<0n)m=-m;
    return shift>=0?q(m<<BigInt(shift)):q(m,1n<<BigInt(-shift));
  };
  if(lp.published_commit!=="74fb32ff9303a947ad4e43617610670f423dc8d6"||lp.source_manifest!=="6a98114714e4e48a61af6757b1a8d64de7f6f6fe729872f8ff754fa9966f7ee8"||lp.selected_owner_identity!=="87c73dabcd3384b84b7bb4196a32d61bd716be57c2b0bfd00560d229c96dadfd"||JSON.stringify(lp.labels)!==JSON.stringify([97,105,105,101,116,97,110,112])||observed.data_binding.new_seals.owner!==lp.selected_owner_identity)throw Error("fixed original LP/owner/labels");
  const x=lp.feature_binding.feature_words.map(row=>row.map(hex)),
        w=lp.solver_inspection.proposal.edited_rows.map(row=>row.weight16_words.map(hex)),
        b=lp.solver_inspection.proposal.edited_rows.map(row=>hex(row.bias_word));
  if(x.length!==8||x.some(r=>r.length!==16)||w.length!==94||w.some(r=>r.length!==16)||b.length!==94)throw Error("declared shape");
  const X=x.map(r=>r.map(rn32)),W=w.map(r=>r.map(rn32)),B=b.map(rn32),
        gamma=q(17n,(1n<<24n)-17n),under=q(33n,((1n<<24n)-17n)*(1n<<126n));
  const minima={original:null,quantized:null,storage_split_lower:null,quantized_lower:null};
  const put=(key,v)=>{if(minima[key]===null||cmp(v,minima[key])<0n)minima[key]=v;};
  let pairs=0;const per_row=[];
  for(let i=0;i<8;i++){
    const exact=[],quant=[],S=[],E=[];
    for(let c=0;c<94;c++){
      let a=b[c],a32=B[c],storage=aq(sub(B[c],b[c])),mag=aq(B[c]);
      for(let k=0;k<16;k++){
        a=add(a,mul(x[i][k],w[c][k]));const product=mul(X[i][k],W[c][k]);a32=add(a32,product);mag=add(mag,aq(product));
        storage=add(storage,add(mul(aq(w[c][k]),aq(sub(X[i][k],x[i][k]))),mul(aq(X[i][k]),aq(sub(W[c][k],w[c][k])))));
      }
      if(cmp(aq(sub(a32,a)),storage)>0n)throw Error("derived storage error bound");
      exact.push(a);quant.push(a32);S.push(storage);E.push(add(mul(gamma,mag),under));
    }
    const t=lp.labels[i]-33;if(t<0||t>=94)throw Error("fixed label");
    let minLocal=null;
    for(let c=0;c<94;c++)if(c!==t){
      const real=sub(exact[t],exact[c]),quantized=sub(quant[t],quant[c]),errors=add(E[t],E[c]),
            split=sub(sub(real,add(S[t],S[c])),errors),lower=sub(quantized,errors);
      put("original",real);put("quantized",quantized);put("storage_split_lower",split);put("quantized_lower",lower);
      if(minLocal===null||cmp(split,minLocal)<0n)minLocal=split;pairs++;
    }
    per_row.push({row:i,minimum_storage_split_lower:encode(minLocal)});
  }
  const result=observed.owners.find(row=>row.role==="new").certificate;
  const bindings={original:"minimum_original_real_margin",quantized:"minimum_quantized_real_margin",storage_split_lower:"minimum_storage_split_lower",quantized_lower:"minimum_quantized_lower"};
  for(const [name,key]of Object.entries(bindings))if(cmp(minima[name],from(result[key]))!==0n)throw Error("independent exact mismatch "+name);
  if(cmp(gamma,from(result.gamma17))!==0n||cmp(under,from(result.underflow_absolute_per_logit))!==0n||pairs!==744)throw Error("complete count/constants");
  return {schema:"ndu.f32-text.root-independent-new-head.v1",status:"PASSED",source:"Original LP complete F64 feature/selected-head words, independently integer-rounded in root V8",rounding_words:1726,exact_logits:752,margin_pairs:pairs,minimum_original_real_margin:encode(minima.original),minimum_quantized_real_margin:encode(minima.quantized),minimum_storage_split_lower:encode(minima.storage_split_lower),minimum_quantized_lower:encode(minima.quantized_lower),all_storage_error_inequalities_verified:752,per_row,positive_storage_and_accumulation_bound:cmp(minima.storage_split_lower,zero)>0n,observed_actual_F32_logits_independently_recomputed:false,new_model_calls:0,scope:"Conditional RN-even/FMA/gradual-underflow accumulation bound for the 8 original saved feature rows and 94 j1 classes only; arbitrary BLAS and complete 400-state F32 not proved."};
}
