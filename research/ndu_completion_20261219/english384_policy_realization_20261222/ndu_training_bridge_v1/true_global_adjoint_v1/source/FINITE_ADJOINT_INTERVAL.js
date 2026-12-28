"use strict";
function createAdjointIntervals(A) {
  const Q=1n<<96n,limit=500000;
  const w={interval_results:0,checks:0,max_endpoint_bits:0,max_intermediate_bits:0,max_rational_conversion_bits:0,first_error:null};
  function need(v,s){w.checks++;if(!v){if(w.first_error===null)w.first_error=s;throw Error("interval: "+s);}}
  function bits(x){return (x<0n?-x:x).toString(2).length;}
  function wide(x){const b=bits(x);w.max_intermediate_bits=Math.max(w.max_intermediate_bits,b);need(b<=1026,"intermediate bits");return x;}
  function floor(n,d){need(d!==0n,"division");if(d<0n){n=-n;d=-d;}let q=n/d;if(n<0n&&n%d!==0n)q--;return q;}
  function ceil(n,d){return -floor(-n,d);}
  function make(lo,hi){
    need(++w.interval_results<=limit,"result cap");need(typeof lo==="bigint"&&typeof hi==="bigint"&&lo<=hi,"ordered BigInt interval");
    const b=Math.max(bits(lo),bits(hi));w.max_endpoint_bits=Math.max(w.max_endpoint_bits,b);need(b<=512,"endpoint bits");
    return {lo,hi};
  }
  const integer=n=>make(BigInt(n)*Q,BigInt(n)*Q);
  function scaledRationalNumerator(x) {
    need(typeof x.n==="bigint"&&typeof x.d==="bigint"&&x.d>0n,"rational conversion");
    need(Math.max(bits(x.n),bits(x.d))<=A.limits.reduced_bits,"rational input bits");
    const n=x.n*Q,b=bits(n);w.max_rational_conversion_bits=Math.max(w.max_rational_conversion_bits,b);
    need(b<=A.limits.intermediate_bits,"rational conversion intermediate bits");return n;
  }
  const fromR=x=>{const n=scaledRationalNumerator(x);return make(floor(n,x.d),ceil(n,x.d));};
  const fromPair=p=>make(floor(scaledRationalNumerator(p[0]),p[0].d),ceil(scaledRationalNumerator(p[1]),p[1].d));
  const add=(x,y)=>make(x.lo+y.lo,x.hi+y.hi);
  const neg=x=>make(-x.hi,-x.lo);
  const sub=(x,y)=>add(x,neg(y));
  const extrema=xs=>[xs.reduce((a,b)=>a<b?a:b),xs.reduce((a,b)=>a>b?a:b)];
  function mul(x,y){
    const [lo,hi]=extrema([wide(x.lo*y.lo),wide(x.lo*y.hi),wide(x.hi*y.lo),wide(x.hi*y.hi)]);
    return make(floor(lo,Q),ceil(hi,Q));
  }
  function div(x,y){
    need(y.lo>0n||y.hi<0n,"nonzero denominator interval");
    const pairs=[[x.lo,y.lo],[x.lo,y.hi],[x.hi,y.lo],[x.hi,y.hi]];
    return make(extrema(pairs.map(([n,d])=>floor(wide(n*Q),d)))[0],
      extrema(pairs.map(([n,d])=>ceil(wide(n*Q),d)))[1]);
  }
  function square(x){
    const [a,b]=extrema([wide(x.lo*x.lo),wide(x.hi*x.hi)]);
    return make(x.lo<=0n&&x.hi>=0n?0n:floor(a,Q),ceil(b,Q));
  }
  const sum=xs=>xs.reduce(add,integer(0));
  const width=x=>x.hi-x.lo;
  const magnitude=x=>x.lo<0n?(-x.lo>x.hi?-x.lo:x.hi):x.hi;
  function valueBox(x){
    need(x.hi>=-4n*Q&&x.lo<=0n,"nonempty invariant value box");
    return make(x.lo< -4n*Q?-4n*Q:x.lo,x.hi>0n?0n:x.hi);
  }
  function partials(E,m){
    const one=integer(1),four=integer(4);
    const D=add(four,mul(sub(one,E),m)),D2=square(D),D3=mul(D2,D);
    need(D.lo>0n,"Mobius denominator");
    const L=div(mul(integer(16),E),D2);
    const H=div(mul(mul(four,m),add(four,m)),D2);
    const Fmm=div(mul(mul(integer(32),E),sub(E,one)),D3);
    const FmE=add(div(integer(16),D2),div(mul(mul(integer(32),E),m),D3));
    const FEE=div(mul(mul(integer(8),square(m)),add(four,m)),D3);
    return {L,H,Fmm,FmE,FEE,D};
  }
  function mobius(E,m){
    return valueBox(div(mul(mul(integer(4),E),m),add(integer(4),mul(sub(integer(1),E),m))));
  }
  function exponential(u){
    need(u.lo>=0n&&u.hi<=27n*Q/32n,"Taylor argument range");
    const lo=A.exponential(A.rat(u.lo,Q))[0],hi=A.exponential(A.rat(u.hi,Q))[1];
    return fromPair([lo,hi]);
  }
  const pack=x=>({precision_bits:96,lo:x.lo.toString(),hi:x.hi.toString()});
  const toPair=x=>[A.rat(x.lo,Q),A.rat(x.hi,Q)];
  const overlap=(x,y)=>x.lo<=y.hi&&y.lo<=x.hi;
  const contains=(x,r)=>x.lo*r.d<=r.n*Q&&r.n*Q<=x.hi*r.d;
  return {Q,need,make,integer,fromR,fromPair,add,neg,sub,mul,div,square,sum,width,magnitude,
    valueBox,partials,mobius,exponential,pack,toPair,overlap,contains,snapshot:()=>({...w})};
}
return {createAdjointIntervals};
