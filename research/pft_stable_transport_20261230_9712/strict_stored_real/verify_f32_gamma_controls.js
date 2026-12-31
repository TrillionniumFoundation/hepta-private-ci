"use strict";
// Independent arithmetic controls; this does not execute the Python interval scorer.
function runF32SummationControls(A) {
  const {Q,q}=A, started=Date.now(), checks=[];
  const b4=new ArrayBuffer(4),v4=new DataView(b4);
  const b8=new ArrayBuffer(8),v8=new DataView(b8);
  const pow=(m,e)=>e>=0?new Q(m*(1n<<BigInt(e))):new Q(m,1n<<BigInt(-e));
  function f32(bits) { v4.setUint32(0,bits>>>0,false);return v4.getFloat32(0,false); }
  function rational32(bits) {
    const x=BigInt(bits>>>0),s=(x>>31n)?-1n:1n,e=Number((x>>23n)&255n),f=x&8388607n;
    if(e===255)throw new Error("nonfinite F32");
    return e===0?pow(s*f,-149):pow(s*((1n<<23n)+f),e-150);
  }
  function rational64(x) {
    v8.setFloat64(0,x,false);const bits=v8.getBigUint64(0,false);
    const s=(bits>>63n)?-1n:1n,e=Number((bits>>52n)&2047n),f=bits&((1n<<52n)-1n);
    if(e===2047)throw new Error("nonfinite F64");
    return e===0?pow(s*f,-1074):pow(s*((1n<<52n)+f),e-1075);
  }
  const abs=x=>x.cmp(0)<0?x.neg():x;
  const max=(a,b)=>a.cmp(b)>0?a:b;
  function check(id,fn) { fn();checks.push({id,passed:true}); }
  function same(a,b) { if(a.cmp(b)!==0)throw new Error("exact mismatch"); }
  const edge=[0,0x80000000,1,0x80000001,0x007fffff,0x00800000,
    0x3f800000,0xbf800000,0x7f7fffff,0xff7fffff,0x3f800001,0x33800000];
  let exactProducts=0,scalarAdds=0,dots=0;
  check("IEEE_F32_exact_promotion_including_subnormals_and_signed_zero",()=>{
    for(const x of edge)same(rational32(x),rational64(f32(x)));
  });
  check("all_edge_pair_products_are_exact_F64",()=>{
    for(const x of edge)for(const y of edge) {
      same(rational64(f32(x)*f32(y)),rational32(x).mul(rational32(y)));exactProducts++;
    }
  });
  function boundDot(xs,ys,bb) {
    if(xs.length!==ys.length || xs.length===0)throw new Error("shape");
    let hat=f32(bb),exact=rational32(bb),sumAbs=abs(exact),mh=q(0),mw=q(0);
    for(let k=0;k<xs.length;k++) {
      const x=rational32(xs[k]),y=rational32(ys[k]);
      const product=f32(xs[k])*f32(ys[k]);
      same(rational64(product),x.mul(y));exactProducts++;
      hat=hat+product;scalarAdds++;
      exact=exact.add(x.mul(y));sumAbs=sumAbs.add(abs(x.mul(y)));
      mh=max(mh,abs(x));mw=max(mw,abs(y));
    }
    dots++;
    const n=q(xs.length),unit=q("1/9007199254740992");
    const gamma=n.mul(unit).div(q(1).sub(n.mul(unit)));
    const error=abs(rational64(hat).sub(exact));
    const global=gamma.mul(abs(rational32(bb)).add(n.mul(mh).mul(mw)));
    const component=gamma.mul(sumAbs);
    if(error.cmp(component)>0 || component.cmp(global)>0)throw new Error("gamma enclosure failed");
    return {error,gamma,global,hat,exact};
  }
  check("cancellation_with_nonzero_roundoff_is_not_reported_exact",()=>{
    const r=boundDot([0x3f800000,0x3f800000,0x3f800000],
      [0x71800000,0x3f800000,0xf1800000],0);
    same(r.error,q(1));same(r.exact,q(1));same(rational64(r.hat),q(0));
  });
  check("alternating_maxima_and_minimal_subnormals_768_terms",()=>{
    const x=[],y=[];
    for(let i=0;i<768;i++){x.push(edge[(7*i+4)%edge.length]);y.push(edge[(5*i+8)%edge.length]);}
    boundDot(x,y,0x80000001);
  });
  check("all_selected_fixed_widths_and_bias_signs",()=>{
    for(const n of [1,2,4,7,31,128,768])for(const bias of [0x7f7fffff,0xff7fffff,1]) {
      const x=[],y=[];
      for(let i=0;i<n;i++){x.push(edge[(i*5+n)%edge.length]);y.push(edge[(i*7+3)%edge.length]);}
      boundDot(x,y,bias);
    }
  });
  check("F32_product_lattice_and_global_magnitude_bounds",()=>{
    const lattice=q(1n<<298n);
    for(const x of edge)for(const y of edge) {
      const z=rational32(x).mul(rational32(y)).mul(lattice);
      if(z.d!==1n)throw new Error("product off lattice");
    }
    const peak=rational32(0x7f7fffff);
    if(peak.mul(peak).mul(768).add(peak).cmp(q(1n<<266n))>=0)throw new Error("partial sum bound");
  });
  check("gamma768_is_positive_and_below_one_in_trillion",()=>{
    const g=q(768).div((1n<<53n)-768n);
    if(g.cmp(0)<=0 || g.cmp("1/1000000000000")>=0)throw new Error("gamma");
  });
  check("nonfinite_F32_inputs_are_rejected",()=>{
    for(const x of [0x7f800000,0xff800000,0x7fc00000]){
      let threw=false;try{rational32(x);}catch(_){threw=true;}
      if(!threw)throw new Error("nonfinite accepted");
    }
  });
  return {schema:"hepta.f32_gamma_arithmetic_controls.v1",passed:checks.length,total:checks.length,
    checks,wall_ms:Date.now()-started,exact_product_comparisons:exactProducts,
    sequential_F64_additions:scalarAdds,synthetic_dot_products:dots,
    private_array_reads:0,real_scorer_evaluations:0,native_model_forwards:0,
    python_interval_scorer_executed:false,
    scope:"Cloud V8 arithmetic controls for F32 promotion/product and sequential gamma bounds; not Python implementation qualification."};
}
if(typeof module!=="undefined"&&module.exports)module.exports=runF32SummationControls;
