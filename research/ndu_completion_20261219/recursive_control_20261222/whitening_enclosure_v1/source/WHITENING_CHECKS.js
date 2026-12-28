"use strict";
function createWhiteningChecks(A) {
  const Q=1n<<24n,half=A.rat(1n,2n*Q),zero=A.zero;
  const work={assertions:0,cases:0,first_error:null};
  function check(v,s){work.assertions++;A.need(work.assertions<=25000,"whitening checker cap");if(!v){work.first_error=s;throw Error("whitening independent check: "+s);}}
  const eq=A.equal,read=A.read;
  const abs=x=>A.cmp(x,zero)<0?A.neg(x):x;
  function decode(raw) {
    const bits=BigInt("0x"+raw).toString(2).padStart(64,"0"),exp=parseInt(bits.slice(1,12),2);
    check(exp<2047,"independent finite word");
    const fraction=BigInt("0b"+bits.slice(12)),sign=bits[0]==="1"?-1n:1n;
    const mantissa=exp===0?fraction:(1n<<52n)+fraction,shift=exp===0?-1074:exp-1075;
    return shift<0?A.rat(sign*mantissa,1n<<BigInt(-shift)):A.rat(sign*(mantissa<<BigInt(shift)));
  }
  function rne(x) {
    const sign=x.n<0n?-1n:1n,n=x.n<0n?-x.n:x.n,q=n/x.d,rem=n%x.d;
    const increment=2n*rem>x.d||(2n*rem===x.d&&q%2n!==0n);
    return sign*(q+(increment?1n:0n));
  }
  const interval=v=>v.map(read);
  const contains=(v,x)=>A.cmp(v[0],x)<=0&&A.cmp(x,v[1])<=0;
  function one(c,r) {
    work.cases++;check(r.name===c.name&&r.status===c.expected.status,"frozen status");
    check(r.levels.length===c.expected.levels&&Boolean(r.exact)===c.expected.exact_fallback,"fixed refinement/fallback path");
    check(JSON.stringify(r.selected_q24)===JSON.stringify(c.expected.raw),"declared adopted Q24 result or null");
    if(c.expected.status==="invalid_input"){
      check(r.first_error&&r.first_error.code===c.expected.code&&r.shadow===null,"original zero diagonal rejection before solve");
      check(r.levels.length===0&&r.exact===null,"invalid input causes no numerical returns");return;
    }
    const p=c.profile,truth=c.expected.exact.map(read),L=p.lower.map(row=>row.map(decode)),input=c.source[0].map(decode);
    const max=decode(p.maximum_absolute_z);
    for(let j=0;j<p.driver_dimension;j++){
      let lhs=truth[j];
      if(p.coordinates==="WhitenedIncrement"){
        lhs=zero;for(let i=j;i<p.driver_dimension;i++)lhs=A.add(lhs,A.mul(truth[i],L[i][j]));
      }
      check(eq(lhs,input[j]),"independent analytic truth solves original exact bit inputs");
      check(A.cmp(abs(input[j]),max)<=0,"source bound is original bound");
    }
    const shadow=r.shadow.rows[0],sv=shadow.words.map(decode);
    check(shadow.values.length===sv.length&&shadow.values.every((x,j)=>eq(read(x),sv[j])),"saved shadow exact bit values");
    if(shadow.q24_raw){
      for(let j=0;j<sv.length;j++){
        check(BigInt(shadow.q24_raw[j])===rne(A.mul(sv[j],A.rat(Q))),"legacy shadow quantizer independent parity");
        const error=abs(A.sub(sv[j],A.rat(BigInt(shadow.q24_raw[j]),Q)));
        check(eq(error,read(shadow.quantization_errors[j]))&&A.cmp(error,half)<=0,"legacy quantization alone satisfies half tick");
      }
    }
    if(r.residual){
      const saved=r.residual[0],bounds=saved.absolute_solve_error_bound.map(read);
      for(let j=0;j<truth.length;j++){
        let lhs=zero;for(let i=j;i<truth.length;i++)lhs=A.add(lhs,A.mul(sv[i],L[i][j]));
        const residual=A.sub(input[j],lhs);
        check(eq(residual,read(saved.residual[j])),"residual evaluated over exact dyadics");
        let rhs=abs(residual);for(let i=j+1;i<truth.length;i++)rhs=A.add(rhs,A.mul(abs(L[i][j]),bounds[i]));
        check(eq(A.mul(bounds[j],L[j][j]),rhs),"triangular absolute-error induction");
        check(A.cmp(abs(A.sub(truth[j],sv[j])),bounds[j])<=0,"solve error covered, not just output quantization");
        check(contains(interval(saved.true_value_enclosure[j]),truth[j]),"residual interval contains analytic truth");
        if(shadow.q24_raw)check(A.cmp(abs(A.sub(truth[j],A.rat(BigInt(shadow.q24_raw[j]),Q))),read(saved.legacy_total_error_bound[j]))<=0,"full legacy error covered");
      }
    }
    let previous=null;
    for(const level of r.levels){
      check(level.precision===64||level.precision===128,"predeclared precision");
      const row=level.rows[0].map(interval);
      for(let j=0;j<row.length;j++){
        check(contains(row[j],truth[j]),"every outward return encloses analytic truth");
        const D=1n<<BigInt(level.precision);
        check((row[j][0].n*D)%row[j][0].d===0n&&(row[j][1].n*D)%row[j][1].d===0n,"declared dyadic endpoint grid");
        if(previous)check(A.cmp(previous[j][0],row[j][0])<=0&&A.cmp(row[j][1],previous[j][1])<=0,"nested same-input refinement");
        const qr=row[j].map(x=>rne(A.mul(x,A.rat(Q))).toString());
        check(JSON.stringify(qr)===JSON.stringify(level.decision.details[0][j].q24_endpoint_rounds),"closed-cell endpoint parity independently checked");
        if(level.decision.status==="certified")check(qr[0]===qr[1]&&A.cmp(row[j][0],A.neg(max))>=0&&A.cmp(row[j][1],max)<=0,"certification requires entire interval in original domain and one RNE cell");
      }
      previous=row;
    }
    const exact=r.exact??r.original_point;
    if(exact)for(let j=0;j<truth.length;j++){
      const v=interval(exact.rows[0][j]);check(eq(v[0],truth[j])&&eq(v[1],truth[j]),"exact fallback/original point is analytic truth");
    }
    if(r.selected_q24)for(let j=0;j<truth.length;j++){
      const raw=BigInt(r.selected_q24[0][j]),error=abs(A.sub(truth[j],A.rat(raw,Q)));
      check(raw===rne(A.mul(truth[j],A.rat(Q)))&&A.cmp(error,half)<=0,"accepted Q24 is exact true-coordinate RNE without epsilon");
    }
    if(c.name==="cancellation_original_counterexample"){
      check(JSON.stringify(shadow.q24_raw)===JSON.stringify(c.expected.legacy_raw[0]),"actual legacy counterexample raw");
      check(eq(sv[0],zero)&&eq(sv[1],A.rat(6004799503160661n,1n<<54n)),"actual legacy shadow is [0, nearest 1/3]");
      check(eq(read(r.residual[0].residual[1]),read(c.expected.residual_second)),"nonzero residual hidden by f64 multiply");
      check(eq(abs(A.sub(truth[0],sv[0])),read(c.expected.legacy_solve_error_first)),"exact amplified cancellation error");
      check(A.cmp(abs(truth[0]),half)>0,"old half-tick claim does not cover solve error");
      const first=interval(r.levels[0].rows[0][0]);
      check(eq(first[0],A.rat(-342n,Q))&&eq(first[1],A.rat(-341n,Q)),"coarse exact directed enclosure [-342,-341] ticks");
      check(r.levels[0].decision.status==="ambiguous_quantization"&&r.levels[1].decision.status==="certified","predeclared finer precision resolves counterexample");
    }
    if(c.name.includes("half")){
      check(r.levels.every(level=>level.decision.status==="ambiguous_quantization"),"all finite-grid half-boundary intervals remain honestly undecided");
      if(r.exact)check(r.exact.decision.status==="certified","only exact fallback resolves the tie");
      else check(r.selected_q24===null,"no exact permission means no half-unit adoption");
    }
    if(c.name==="true_output_outside_original_bound"){
      check(A.cmp(abs(truth[0]),max)>0&&r.shadow.status==="CoefficientBound","true and computed out-of-domain rejection preserved");
      check(r.selected_q24===null,"no clipping or domain relaxation");
    }
  }
  function finish(core,exact) {
    check(work.cases===9&&core.cases===9,"nine fixed cases only");
    check(core.decoded_words===72&&core.shadow_rows===8&&core.shadow_components===13,"actual binary64 input/shadow counts");
    check(core.residual_rows===7&&core.interval_levels===13,"residual and interval counts");
    check(core.component_steps===33&&core.grid_roundings===148&&core.exact_fallback_rows===4,"bounded outward/fallback work");
    check(core.first_error&&core.first_error.code==="SingularTransform","expected original-domain rejection preserved");
    check(exact.first_error===null&&exact.flow_calls===0&&exact.exp_terms===0,"no hidden arithmetic failure or old flow execution");
    return {...work};
  }
  return {one,finish,snapshot:()=>Object.freeze({...work})};
}
return {createWhiteningChecks};
