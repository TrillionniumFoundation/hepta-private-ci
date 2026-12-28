"use strict";
// Independent BigInt verification arithmetic for the frozen finite-law audit.
// No model, Reader, parameter update, host process, filesystem or network API.
function createAuditArithmetic() {
  const limits = Object.freeze({
    checks: 4000000, rational_results: 500000, gcd_steps: 20000000,
    reduced_bits: 8192, intermediate_bits: 16386,
    flow_calls: 4096, exp_terms: 196608, conditional_atoms: 262144
  });
  const w = {checks:0,rational_results:0,gcd_steps:0,max_reduced_bits:0,
    max_intermediate_bits:0,flow_calls:0,exp_terms:0,conditional_atoms:0,
    exp_cache_hits:0,exp_cache_entries:0,flow_cache_hits:0,flow_cache_entries:0,flow_returns:0,first_error:null};
  function fail(s) { if(w.first_error===null)w.first_error=s;throw Error(s); }
  function charge(k,n=1) {
    if(!Number.isSafeInteger(n)||n<0||w[k]+n>limits[k])fail("audit cap: "+k);
    w[k]+=n;
  }
  function need(v,s) {charge("checks");if(!v)fail(s);}
  function bits(x) {return (x<0n?-x:x).toString(2).length;}
  function guard(x) {
    need(typeof x==="bigint","BigInt operand");
    const n=bits(x);w.max_intermediate_bits=Math.max(w.max_intermediate_bits,n);
    need(n<=limits.intermediate_bits,"intermediate bit cap");return x;
  }
  function gcd(a,b) {
    a=a<0n?-a:a;b=b<0n?-b:b;
    while(b!==0n){charge("gcd_steps");const t=a%b;a=b;b=t;}return a;
  }
  function rat(n,d=1n) {
    charge("rational_results");guard(n);guard(d);need(d!==0n,"zero denominator");
    if(d<0n){n=-n;d=-d;}const g=gcd(n,d);n/=g;d/=g;
    const b=Math.max(bits(n),bits(d));w.max_reduced_bits=Math.max(w.max_reduced_bits,b);
    need(b<=limits.reduced_bits,"reduced bit cap");return {n,d};
  }
  const integer = n => {need(Number.isSafeInteger(n),"safe input integer");return rat(BigInt(n));};
  function read(x) {
    need(Array.isArray(x)&&x.length===2&&x.every(y=>typeof y==="string"),"rational pair");
    need(/^-?(0|[1-9][0-9]*)$/.test(x[0])&&/^[1-9][0-9]*$/.test(x[1]),"integer spelling");
    need(x[0]!=="-0"&&x[0].length<=2500&&x[1].length<=2500,"rational input cap");
    const r=rat(BigInt(x[0]),BigInt(x[1]));
    need(r.n.toString()===x[0]&&r.d.toString()===x[1],"canonical rational");return r;
  }
  const pack=x=>[x.n.toString(),x.d.toString()];
  const add=(a,b)=>rat(guard(a.n*b.d+b.n*a.d),guard(a.d*b.d));
  const neg=a=>rat(-a.n,a.d);
  const sub=(a,b)=>add(a,neg(b));
  const mul=(a,b)=>rat(guard(a.n*b.n),guard(a.d*b.d));
  const div=(a,b)=>{need(b.n!==0n,"rational division by zero");return rat(guard(a.n*b.d),guard(a.d*b.n));};
  const cmp=(a,b)=>{const d=guard(a.n*b.d-b.n*a.d);return d<0n?-1:d>0n?1:0;};
  const equal=(a,b)=>a.n===b.n&&a.d===b.d;
  const min=(a,b)=>cmp(a,b)<=0?a:b,max=(a,b)=>cmp(a,b)>=0?a:b;
  const zero=rat(0n),one=rat(1n),four=rat(4n),low=rat(-4n);
  const Q=1n<<32n,GRID=1n<<96n;
  function interval(v) {
    need(Array.isArray(v)&&v.length===2,"interval shape");
    need(cmp(low,v[0])<=0&&cmp(v[0],v[1])<=0&&cmp(v[1],zero)<=0,"value box");
    return v;
  }
  function readInterval(v) {return interval(v.map(read));}
  const packInterval=v=>v.map(pack);
  function sameInterval(a,b,s) {need(equal(a[0],b[0])&&equal(a[1],b[1]),s);}
  function floor(n,d) {need(d>0n,"floor denominator");let q=n/d;if(n<0n&&n%d!==0n)q--;return q;}
  function outward(v) {
    interval(v);return interval([rat(floor(guard(v[0].n*GRID),v[0].d),GRID),
      rat(-floor(guard(-v[1].n*GRID),v[1].d),GRID)]);
  }
  const exps=new Map();
  function exponential(u) {
    need(cmp(zero,u)<=0&&cmp(u,rat(27n,32n))<=0,"exp argument");
    const key=pack(u).join("/");
    if(exps.has(key)){w.exp_cache_hits++;return exps.get(key);}
    let term=one,total=one;
    for(let k=1;k<=48;k++){
      charge("exp_terms");term=div(mul(term,u),integer(k));total=add(total,term);
    }
    const next=div(mul(term,u),integer(49));
    const tail=div(next,sub(one,div(u,integer(50))));
    const upper=add(total,tail);
    need(cmp(one,total)<=0&&cmp(total,upper)<=0&&cmp(upper,integer(3))<0,"exp enclosure box");
    need(cmp(tail,rat(1n,1n<<192n))<0,"proved Taylor tail width");
    const e=[total,upper];exps.set(key,e);w.exp_cache_entries++;return e;
  }
  function mobius(e,y) {
    need(cmp(e,zero)>0&&cmp(low,y)<=0&&cmp(y,zero)<=0,"Mobius box");
    const denominator=add(four,mul(sub(one,e),y));
    need(cmp(denominator,zero)>0,"Mobius denominator");
    const v=div(mul(mul(four,e),y),denominator);
    need(cmp(low,v)<=0&&cmp(v,zero)<=0,"Mobius invariant");return v;
  }
  function coefficient(p) {
    need(Array.isArray(p)&&p.length===2&&p.every(x=>Number.isSafeInteger(x)&&Math.abs(x)<=4294967296),"held P");
    const a=rat(4n*Q-BigInt(p[0])-BigInt(p[1]),256n*Q);
    need(cmp(a,rat(1n,128n))>=0&&cmp(a,rat(3n,128n))<=0,"a range");return a;
  }
  const flows=new Map();
  function flow(p,d,v) {
    charge("flow_calls");need(Number.isSafeInteger(d)&&d>=0&&d<=9,"integer service duration");
    interval(v);const a=coefficient(p);
    const key=p.join(",")+"|"+d+"|"+pack(v[0]).join("/")+"|"+pack(v[1]).join("/");
    if(flows.has(key)){w.flow_cache_hits++;w.flow_returns++;return flows.get(key).slice();}
    const u=mul(mul(four,a),integer(d)),e=exponential(u);
    const result=outward([mobius(e[1],v[0]),mobius(e[0],v[1])]);
    flows.set(key,result);w.flow_cache_entries++;w.flow_returns++;return result.slice();
  }
  function mean(items) {
    need(Array.isArray(items)&&items.length>=1&&items.length<=64,"conditional support");
    let mass=0,lo=zero,hi=zero;
    for(const [count,value] of items) {
      charge("conditional_atoms");need(Number.isSafeInteger(count)&&count>=1&&count<=64,"positive mass");
      interval(value);mass+=count;lo=add(lo,mul(integer(count),value[0]));hi=add(hi,mul(integer(count),value[1]));
    }
    need(mass<=64,"conditional denominator");return interval([div(lo,integer(mass)),div(hi,integer(mass))]);
  }
  function meanScalar(items) {
    let mass=0,sum=zero;
    for(const [count,v] of items){need(Number.isSafeInteger(count)&&count>0,"scalar mass");mass+=count;sum=add(sum,mul(integer(count),v));}
    need(mass>=1&&mass<=64,"scalar denominator");return div(sum,integer(mass));
  }
  function maximum(values) {
    need(values.length>=1&&values.length<=4,"legal menu size");
    return interval([values.map(x=>x[0]).reduce(max),values.map(x=>x[1]).reduce(max)]);
  }
  function snapshot(){return Object.freeze({...w});}
  return {limits,need,rat,integer,read,pack,add,neg,sub,mul,div,cmp,equal,min,max,
    zero,one,readInterval,packInterval,sameInterval,flow,mean,meanScalar,maximum,
    coefficient,snapshot,charge,exponential,mobius,outward,interval};
}
return {createAuditArithmetic};
