function createCohortArithmetic(now) {
  "use strict";
  const caps = Object.freeze({
    rational_constructions: 120000, comparisons: 60000, gcd_steps: 500000,
    structure_units: 100000, reduced_bits: 512, intermediate_bits: 1024,
    input_bits: 32, elapsed_ms: 10000
  });
  const started = now();
  if (!Number.isSafeInteger(started)) throw Error("invalid_clock");
  const deadline = started + caps.elapsed_ms;
  if (!Number.isSafeInteger(deadline)) throw Error("invalid_clock_deadline");
  let last = started, firstError = null;
  const work = {rational_constructions:0, comparisons:0, gcd_steps:0, structure_units:0,
    max_reduced_bits:0, max_intermediate_bits:0};
  const absInteger = x => x < 0n ? -x : x;
  const bits = x => x === 0n ? 0 : absInteger(x).toString(2).length;
  function stop(code) {
    if (firstError === null) firstError = {code, work:{...work}};
    const error = new Error(firstError.code);
    error.kind = "budget_or_arithmetic_failure";
    throw error;
  }
  function clock() {
    if (firstError !== null) stop(firstError.code);
    const t = now();
    if (!Number.isSafeInteger(t) || t < last) stop("clock_regressed");
    last = t;
    if (t > deadline) stop("elapsed_budget");
  }
  function pulse(units = 1) {
    clock();
    if (!Number.isSafeInteger(units) || units < 0) stop("invalid_work_units");
    if (units > caps.structure_units - work.structure_units) stop("structure_budget");
    work.structure_units += units;
  }
  function raw(x) {
    const b = bits(x);
    work.max_intermediate_bits = Math.max(work.max_intermediate_bits, b);
    if (b > caps.intermediate_bits) stop("intermediate_bit_budget");
    return x;
  }
  function product(a,b) {
    if (a !== 0n && b !== 0n && bits(a) + bits(b) > caps.intermediate_bits)
      stop("multiplication_bound");
    return raw(a*b);
  }
  function sumInteger(a,b) {
    if ((a > 0n && b > 0n || a < 0n && b < 0n) &&
        Math.max(bits(a),bits(b)) + 1 > caps.intermediate_bits)
      stop("addition_bound");
    return raw(a+b);
  }
  function q(n,d=1n) {
    pulse();
    if (work.rational_constructions >= caps.rational_constructions) stop("rational_budget");
    work.rational_constructions++;
    if (typeof n !== "bigint" || typeof d !== "bigint") stop("integer_type");
    n=raw(n); d=raw(d);
    if (d===0n) stop("zero_denominator");
    if (d<0n) { n=-n; d=-d; }
    let a=absInteger(n),b=d;
    while (b!==0n) {
      clock();
      if (work.gcd_steps >= caps.gcd_steps) stop("gcd_budget");
      work.gcd_steps++;
      const r=a%b; a=b; b=r;
    }
    n/=a; d/=a;
    const width=Math.max(bits(n),bits(d));
    work.max_reduced_bits=Math.max(work.max_reduced_bits,width);
    if (width>caps.reduced_bits) stop("reduced_bit_budget");
    return Object.freeze({n,d});
  }
  const show=x=>x.d===1n?String(x.n):String(x.n)+"/"+String(x.d);
  function read(text,input=false) {
    pulse();
    if (typeof text!=="string" || text.length>320 ||
        !/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(text)) stop("rational_text");
    const p=text.split("/");
    if (p[0].replace("-","").length>155 || (p[1]||"1").length>155) stop("rational_digit_budget");
    const n=BigInt(p[0]),d=BigInt(p[1]||"1");
    if (input && Math.max(bits(n),bits(d))>caps.input_bits) stop("input_bit_budget");
    const value=q(n,d);
    if (show(value)!==text) stop("noncanonical_rational");
    return value;
  }
  const integer=n=>{
    if (!Number.isSafeInteger(n)) stop("unsafe_integer");
    return q(BigInt(n));
  };
  const add=(a,b)=>q(sumInteger(product(a.n,b.d),product(b.n,a.d)),product(a.d,b.d));
  const neg=a=>q(-a.n,a.d);
  const sub=(a,b)=>add(a,neg(b));
  const mul=(a,b)=>q(product(a.n,b.n),product(a.d,b.d));
  const div=(a,b)=>q(product(a.n,b.d),product(a.d,b.n));
  function cmp(a,b) {
    pulse();
    if (work.comparisons>=caps.comparisons) stop("comparison_budget");
    work.comparisons++;
    const d=sumInteger(product(a.n,b.d),-product(b.n,a.d));
    return d<0n?-1:d>0n?1:0;
  }
  function snapshot() {
    return Object.freeze({...work,elapsed_ms:last-started,
      first_error:firstError===null?null:{code:firstError.code,work:{...firstError.work}}});
  }
  return Object.freeze({caps,pulse,q,read,integer,show,add,neg,sub,mul,div,cmp,snapshot});
}
return {createCohortArithmetic};
