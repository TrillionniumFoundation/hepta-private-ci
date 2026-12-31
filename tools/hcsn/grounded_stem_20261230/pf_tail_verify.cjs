'use strict';
// Independent aggregate check. Signed numerators are grouped after scoring.
// Use a floating binary exponent and directed BigInt endpoint rounding.
const ok=require('node:assert/strict').ok;
const fs=require('node:fs');
const W=1n<<192n,P=1n<<128n;
const bits=192n;
const ceil=(n,d)=>(n+d-1n)/d;
function multiply(x,y){
  const lo=x.lo*y.lo,hi=x.hi*y.hi;
  const shift=BigInt(hi.toString(2).length)-bits;
  ok(shift>0n);
  return {lo:lo>>shift,hi:ceil(hi,1n<<shift),e:x.e+y.e+shift};
}
function power(a,b,k){
  let x={lo:(a<<bits)/b,hi:ceil(a<<bits,b),e:-bits};
  let y={lo:1n<<bits,hi:1n<<bits,e:-bits};
  for(;k>0;k>>=1){
    if(k&1)y=multiply(x,y);
    x=multiply(x,x);
  }
  return y;
}
function test(bins){
  let lo=0n,hi=0n;
  for(let i=1n;i<=8n;i++){
    let state={lo:1n<<bits,hi:1n<<bits,e:-bits};
    const denom=20n*W*(1n<<i);
    for(const [x,n] of bins){
      const num=denom+20n*x-W;
      ok(num>0n);
      state=multiply(state,power(num,denom,n));
    }
    const d=state.e+128n;
    if(d>=0n){lo+=state.lo<<d;hi+=state.hi<<d}
    else{lo+=state.lo>>(-d);hi+=ceil(state.hi,1n<<(-d))}
  }
  return {lo,hi,denom:8n*P};
}
function checkInterval(field,bins){
  const {lo,hi,denom:d}=test(bins);
  const actual=BigInt(field.lowerNano),cap=BigInt(field.upperNano);
  ok(actual<=cap&&lo*1000000000n<=cap*d&&hi*1000000000n>=actual*d);
  ok(field.atLeast120===(lo>=120n*d)&&field.below120===(hi<120n*d));
  return {lowerNano:String(lo*1000000000n/d),upperNano:String(ceil(hi*1000000000n,d)),
          passed:lo>=120n*d};
}
function hist(v){
  ok(v.length===5&&v.every(x=>Number.isInteger(x)&&x>=0));
  return v.map((n,i)=>[W*BigInt(i-2)/2n,n]);
}
function audit(data,namespace){
  ok(data.namespace===namespace&&data.N===(namespace==='DEVELOPMENT'?8:65536));
  ok(data.weightExponent===192&&data.completions===data.N*64);
  const original=hist([3,0,7737,0,452]);
  const before=checkInterval(data.old,original),reports={};
  for(const key of ['hcsn','ewma']){
    const a=data[key],observed=hist(a.randomHist),bins=a.conditionalIntegers.map(([x,n])=>[BigInt(x),n]);
    ok(bins.every(([x,n])=>x>=-W&&x<=W&&Number.isInteger(n)&&n>0));
    ok(new Set(bins.map(([x])=>x)).size===bins.length);
    for(const list of [bins,observed])ok(list.reduce((v,q)=>v+q[1],0)===data.N);
    const N=BigInt(data.N),sum=arr=>arr.reduce((s,[x,n])=>s+x*BigInt(n),0n);
    const q=sum(bins),r=sum(observed);
    const mean=Number(q)/Number(W*N),avg=Number(r)/Number(W*N);
    const square=bins.reduce((s,[x,n])=>s+BigInt(n)*x*x,0n);
    const variance=Number(N*square-q*q)/Number((W*N)**2n);
    ok(Math.abs(mean-a.conditional)<1e-11&&a.sampled===avg&&Math.abs(variance-a.prefixVariance)<1e-11);
    ok(Math.abs(a.repair-a.loss-mean)<1e-11&&a.totalVariance>=variance-1e-11);
    reports[key]={n:data.N,unique:bins.length,mean,avg,variance,
      fresh:checkInterval(a.fresh,bins),sample:checkInterval(a.sampleOnly,observed)};
    if(key==='hcsn'){
      ok(String(q)===data.exactSumNumerator);
      const mix=checkInterval(data.combined,original.concat(bins));
      ok(data.primary===mix.passed);
      reports[key].combined=mix;
      reports[key].randomCombined=checkInterval(data.randomCombined,original.concat(observed));
    }
  }
  return {namespace,before,primary:data.primary,reports};
}
const dev=process.argv[2]==='--check';
const ns=dev?'DEVELOPMENT':process.argv[2];
ok(dev||/^[a-f0-9]{40}$/.test(ns));
const report=dev?require('./pf_tail_check.json').test:JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const result=audit(report,ns);
let rejected=0;
for(const corrupt of [r=>r.namespace='changed',r=>r.primary=!r.primary,r=>r.exactSumNumerator='x',
                       r=>r.hcsn.randomHist[0]++,r=>r.ewma.conditionalIntegers[0][1]++]){
  const altered=JSON.parse(JSON.stringify(report));corrupt(altered);
  try{audit(altered,ns)}catch{rejected++}
}
ok(rejected===5);
console.log(JSON.stringify({rejected,result},null,2));
