// Local CPU microbenchmark. The figures are observations, not assertions or a ranking guarantee.
import {performance} from "node:perf_hooks";
import {makeArithmetic,makeFastArithmetic} from "./arithmetic.js";
import {tableArm,attentionArm} from "./controls.js";

let guard=0;
function average(fn,n){
  const t=performance.now();
  for(let i=0;i<n;i++){
    const z=fn();
    if(!z)throw Error("inference failed");
    guard^=(z.steps??1)+(z.answer?.length??0);
  }
  return (performance.now()-t)*1e3/n;
}
function bench(fn,scale){
  average(fn,scale);
  let n=scale;
  let trial=average(fn,n);
  n=Math.min(50000,Math.max(1,Math.ceil(15000/Math.max(.01,trial))));
  const times=Array.from({length:9},()=>average(fn,n)).sort((a,b)=>a-b);
  const r=x=>+x.toFixed(5);
  return {batch:n,min:r(times[0]),median:r(times[4]),max:r(times[8])};
}
const tests={
  digitAdd:[a=>a.digit("add","9","7","1"),128],
  digitSub:[a=>a.digit("sub","0","9","1"),128],
  digitMul:[a=>a.digit("mul","9","8","7"),128],
  mul2:[a=>a.run("mul","13","57"),16],
  add32:[a=>a.run("add","9".repeat(32),"1"),8],
  sub32negative:[a=>a.run("sub","1","9".repeat(32)),4],
  mul32:[a=>a.run("mul","9".repeat(32),"8".repeat(32)),1]
};
const report={unit:"microseconds per call",repeats:9,results:{}};
for(const [name,build] of Object.entries({HCSN:makeArithmetic,factored:makeFastArithmetic,table:tableArm,attention:attentionArm})){
  const engine=build();
  const row={build:bench(build,4)};
  for(const [test,[fn,n]] of Object.entries(tests))row[test]=bench(()=>fn(engine),n);
  report.results[name]=row;
}
if(!Number.isInteger(guard))throw Error("observation");
console.log(JSON.stringify(report,null,2));
