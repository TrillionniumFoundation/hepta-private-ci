function verifyReferenceHeadCore(input) {
  "use strict";
  const O=eval("("+input.oracle_source+")")(), M=eval("("+input.implementation_source+")")();
  const F=O.F, add=O.plus, sub=O.minus, mul=O.times, div=O.over, cmp=O.cmp, pair=O.pair;
  let checks=0;const failures=[],counts={primitive_boundary:0,primitive_deterministic:0,activation:0,algebra:0,counterexamples:0};
  function ok(v,label){checks++;if(!v){failures.push(label);throw Error(label);}}
  function eq(a,b,label){ok(JSON.stringify(a)===JSON.stringify(b),label);}
  function observe(f){try{return {word:O.hex(f())};}catch(e){if(!["NonFinite","Overflow","DivisionByZero","OutOfDomain"].includes(e.message))throw e;return {error:e.message};}}
  const boundary=input.protocol.finite_checks.boundary_words.map(x=>parseInt(x,16)),words=[...boundary,...boundary.map(x=>(x^0x80000000)>>>0)];
  const fixture=[];const fixtureKeys=new Set();
  function keep(op,a,b,out){const key=op+":"+O.hex(a)+":"+O.hex(b);if(fixtureKeys.has(key))return;fixtureKeys.add(key);fixture.push({op,a:O.hex(a),b:O.hex(b),...out});}
  for(let i=0;i<words.length;i++)for(let j=0;j<words.length;j++)for(const op of ["add","mul","div"]){
    const a=words[i],b=words[j],want=observe(()=>O.binary(op,a,b)),got=observe(()=>M.binary(op,a,b));
    eq(got,want,"boundary:"+op+":"+O.hex(a)+":"+O.hex(b));counts.primitive_boundary++;
    if(j%9===0||i===j||j===(i+words.length/2)%words.length)keep(op,a,b,want);
  }
  let state=parseInt(input.protocol.finite_checks.deterministic_pairs.seed,16)>>>0;
  function next(){state=(Math.imul(1664525,state)+1013904223)>>>0;return state;}
  for(let k=0;k<input.protocol.finite_checks.deterministic_pairs.pairs;k++){const a=next(),b=next();for(const op of ["add","mul","div"]){const want=observe(()=>O.binary(op,a,b));eq(observe(()=>M.binary(op,a,b)),want,"generated:"+k+":"+op);counts.primitive_deterministic++;if(k<64)keep(op,a,b,want);}}
  const activations=[];
  for(let k=-288;k<=288;k++){const x=O.encode(F(k,256)),want=observe(()=>O.rWord(x)),got=observe(()=>M.rWord(x));eq(got,want,"activation grid:"+k);counts.activation++;ok(!want.error,"activation finite:"+k);const y=O.decode(parseInt(want.word,16)),exact=O.exactR(O.decode(x));ok(cmp(O.abs(sub(y,exact)),O.pow2(-17))<0,"activation rounding bound:"+k);ok(cmp(O.abs(y),F(7,8))<0,"activation cube:"+k);activations.push({x:O.hex(x),...want});}
  for(const x of [0x80000000,0x3f900001,0xbf900001,0x7f800000,0xff800000,0x7fc00001]){const want=observe(()=>O.rWord(x));eq(observe(()=>M.rWord(x)),want,"activation controls:"+O.hex(x));counts.activation++;activations.push({x:O.hex(x),...want});}
  function P(a){return a.map(BigInt);}
  const polyAdd=(a,b)=>Array.from({length:Math.max(a.length,b.length)},(_,i)=>(a[i]||0n)+(b[i]||0n));
  const polySub=(a,b)=>polyAdd(a,b.map(x=>-x));
  const polyMul=(a,b)=>{const c=Array(a.length+b.length-1).fill(0n);for(let i=0;i<a.length;i++)for(let j=0;j<b.length;j++)c[i+j]+=a[i]*b[j];return c;};
  const derivative=a=>a.slice(1).map((v,i)=>v*BigInt(i+1));
  const trim=a=>{while(a.length>1&&a[a.length-1]===0n)a.pop();return a.map(String);};
  const N=P([0,27,0,1]),D=P([27,0,9]),dN=polySub(polyMul(derivative(N),D),polyMul(N,derivative(D)));
  eq(trim(dN),["729","0","-162","0","9"],"r derivative identity");counts.algebra++;
  const delta=polyAdd(polySub(dN,polyMul(D,D)),polyMul(N,N));
  eq(trim(delta),["0","0","81","0","-18","0","1"],"delta numerator x2(x2-9)^2");counts.algebra++;
  eq(trim(polySub(polyMul(P([3,1]),P([27,9])),polyMul(P([-9,1]),P([-9,1])))),["0","72","8"],"delta<=x2/9 polynomial");counts.algebra++;
  const endpoint=O.exactR(F(9,8));eq(pair(endpoint),["603","728"],"exact activation endpoint");counts.algebra++;
  const d=O.pow2(-18),rounded=mul(F(341,216),d),activationTotal=add(F(27,512),O.pow2(-17));
  ok(cmp(rounded,O.pow2(-17))<0,"six-step rounding <2^-17");counts.algebra++;
  ok(cmp(activationTotal,F(3,32))<0,"full activation <3/32");counts.algebra++;
  ok(cmp(add(endpoint,O.pow2(-17)),F(7,8))<0,"rounded activation endpoint <7/8");counts.algebra++;
  eq(pair(div(mul(mul(F(9,8),F(9,8)),F(9,8)),F(27))),["27","512"],"comparison ODE integrated endpoint");counts.algebra++;
  ok(cmp(F(17,16),F(9,8))<0,"inner 17/16 domain contained");counts.algebra++;
  const S=F(2084700749,2147483648),u=O.pow2(-24),gamma=div(mul(F(32),u),sub(F(1),mul(F(32),u))),eta=O.pow2(-144),affineError=add(mul(gamma,S),eta);
  eq(pair(gamma),["1","524287"],"gamma32");counts.algebra++;
  ok(cmp(affineError,O.pow2(-18))<0,"affine error <2^-18");counts.algebra++;
  ok(cmp(affineError,F(1,32))<0,"affine allocated error <1/32");counts.algebra++;
  ok(cmp(add(S,affineError),F(1))<0,"all final affine values inside activation domain");counts.algebra++;
  ok(cmp(add(S,affineError),F(9,8))<0,"head domain margin");counts.algebra++;
  const zeros=Array(16).fill(0),ones=Array(16).fill(0x3f800000);
  const orderW=[O.encode(F(1,4)),O.encode(O.pow2(-26)),O.encode(F(-1,4)),...zeros.slice(3)];
  const order=M.affine16(orderW,ones,0),orderExact=O.encode(O.pow2(-26));
  eq(order,0,"sequential order discriminator actual");counts.counterexamples++;
  ok(order!==orderExact,"sequential versus widened accumulation differs");counts.counterexamples++;
  const a=O.encode(add(F(1,4),O.pow2(-25))),b=O.encode(sub(F(1),O.pow2(-23))),bias=O.encode(F(-1,4));
  const fused=O.encode(add(mul(O.decode(a),O.decode(b)),O.decode(bias))),separate=M.binary("add",M.binary("mul",a,b),bias);
  eq(separate,0,"separate product/add result");counts.counterexamples++;
  eq(O.hex(fused),"a7800000","fused exact discriminator");counts.counterexamples++;
  ok(separate!==fused,"FMA cannot replace profile");counts.counterexamples++;
  const discriminators={ordered_sum:{weights:orderW.map(O.hex),inputs:ones.map(O.hex),bias:"00000000",sequential:O.hex(order),widened_then_round:O.hex(orderExact)},fma:{a:O.hex(a),b:O.hex(b),bias:O.hex(bias),separate:O.hex(separate),fused:O.hex(fused)}};
  return {schema:"hepta.reference-head.core-checks.v1",checks,counts,failures,arithmetic_result:"all independent exact-oracle comparisons passed",analytic_values:{r_endpoint:pair(endpoint),activation_analytic_error:["27","512"],six_step_rounding_bound:pair(rounded),total_activation_bound:pair(activationTotal),gamma32:pair(gamma),row_absolute_sum_bound:pair(S),affine_error_bound:pair(affineError)},discriminators,native_fixture:{schema:"hepta.reference-head.fixtures.v1",primitive:fixture,activation:activations,discriminators},limitations:["JS was executed; Rust was not compiled or executed","finite comparisons do not exhaust binary32 inputs; universal case proof is separate","no historical MKL path or model-training result is certified"]};
}