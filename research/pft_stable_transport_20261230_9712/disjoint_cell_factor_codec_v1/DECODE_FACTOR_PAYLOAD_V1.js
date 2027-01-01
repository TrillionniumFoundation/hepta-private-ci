function decodeCellFactorPayload(payload, parent) {
  "use strict";
  const work={u32_reads:0,u64_reads:0,f32_decodes:0,f64_decodes:0,
    norm_squares:0,norm_additions:0,coordinate_multiplications:0,
    coordinate_additions:0,coordinate_fixed_shifts:0,
    center_quantizations:0,candidate_rne:0,nearest_even_divisions:0,
    gcd_calls:0,maximum_integer_bits_at_explicit_checks:0,model_calls:0,gate_queries:0};
  const need=(ok,code)=>{if(!ok)throw new Error(code);};
  const abs=n=>n<0n?-n:n, bits=n=>abs(n).toString(2).length;
  function bounded(n){work.maximum_integer_bits_at_explicit_checks=Math.max(work.maximum_integer_bits_at_explicit_checks,bits(n));need(bits(n)<=8192,"INTEGER_CHECK_POINT_BIT_CAP");return n;}
  function u32(a,o){work.u32_reads++;return a[o]+256*a[o+1]+65536*a[o+2]+16777216*a[o+3];}
  function u64(a,o){work.u64_reads++;let n=0n;for(let k=7;k>=0;k--)n=(n<<8n)+BigInt(a[o+k]);return n;}
  function f32units(word){
    work.f32_decodes++;
    const e=Math.floor(word/8388608)%256,m=word%8388608;
    need(e!==255,"PARENT_OR_HIDDEN_NONFINITE");
    const n=e===0?BigInt(m):BigInt(8388608+m)<<BigInt(e-1);
    return bounded(word>=2147483648?-n:n);
  }
  function f64units(word){
    work.f64_decodes++;
    const exponent=Number((word>>52n)&2047n),fraction=word&((1n<<52n)-1n);
    need(exponent!==2047,"DELTA_NONFINITE");
    const n=exponent===0?fraction:((1n<<52n)|fraction)<<BigInt(exponent-1);
    return bounded((word>>63n)?-n:n);
  }
  function nearest(n,d){
    work.nearest_even_divisions++;
    const q=n/d,r=n%d;
    return q+((2n*r>d||(2n*r===d&&(q&1n)))?1n:0n);
  }
  function rne(n,d){
    work.candidate_rne++;need(work.candidate_rne<=4608,"CANDIDATE_CAP");
    need(d>0n,"POSITIVE_DENOMINATOR");bounded(n);bounded(d);
    const negative=n<0n,sign=negative?2147483648:0;n=abs(n);
    need(n<bounded(d*((1n<<128n)-(1n<<103n))),"F32_OVERFLOW");
    if(n===0n)return 0;
    if(bounded(n<<126n)<d)return sign+Number(nearest(bounded(n<<149n),d));
    let e=bits(n)-bits(d);
    if(e>=0?n<bounded(d<<BigInt(e)):bounded(n<<BigInt(-e))<d)e--;
    const shift=e-23;
    let m=shift>=0?nearest(n,bounded(d<<BigInt(shift))):nearest(bounded(n<<BigInt(-shift)),d);
    if(m===(1n<<24n)){m>>=1n;e++;}
    need(e>=-126&&e<=127&&m>=(1n<<23n)&&m<(1n<<24n),"NORMAL_RANGE");
    return sign+(e+127)*8388608+Number(m-(1n<<23n));
  }
  function quantize(n){
    work.center_quantizations++;const q=nearest(abs(n),1n<<133n);
    need(q<=(1n<<24n),"Q16_DOMAIN");
    return Number(n<0n?-q:q);
  }
  try {
  need(payload instanceof Uint8Array&&payload.length===6528,"PAYLOAD_BYTES");
  need(parent instanceof Uint8Array&&parent.length===1536,"PARENT_BYTES");
  const P=Array.from({length:384},(_,i)=>f32units(u32(parent,i*4)));
  const words=[],centers=[],radii=[],normUnits=[];
  for(let i=0;i<12;i++){
    const h=[],q=[];let norm=0n;
    for(let k=0;k<128;k++){
      const word=u32(payload,i*544+k*4);
      need(word%2147483648<=1132462080,"HIDDEN_ABS_LE_256");
      const n=f32units(word);h.push(n);q.push(quantize(n));
      work.norm_squares++;work.norm_additions++;norm=bounded(norm+bounded(n*n));
    }
    need(norm>0n,"ZERO_PROTOTYPE");
    const delta=Array.from({length:3},(_,r)=>f64units(u64(payload,i*544+512+r*8)));
    const radius=u64(payload,i*544+536);
    need(radius>0n&&radius<=(1n<<57n),"RADIUS_RANGE");
    const denominator=bounded(norm<<925n);
    for(let r=0;r<3;r++)for(let k=0;k<128;k++){
      work.coordinate_multiplications+=2;work.coordinate_fixed_shifts++;
      work.coordinate_additions++;
      const numerator=bounded((bounded(P[r*128+k]*norm)<<776n)+bounded(delta[r]*h[k]));
      words.push(rne(numerator,denominator));
    }
    centers.push(q);radii.push(radius.toString());normUnits.push(norm.toString());
  }
  need(words.length===4608&&work.center_quantizations===1536,"FINAL_COUNTS");
  return {schema:"pft.disjoint-cell-factor-payload.decode.v1",status:"completed",
    absolute_f32_words:words,centers_q16:centers,radii_squared:radii,
    hidden_squared_norm_integer_units_2pow_minus298:normUnits,work,
    scope:"Fixed admitted payload decoding; no native model/gate execution, no global geometry reconstruction."};
  } catch(error) { error.partial={status:"failed",error_type:error.name,error_code:error.message,work}; throw error; }
}
