function exactFiniteJointFunctionalFixture(input,I){
"use strict";
const pins=Object.fromEntries(Object.entries(input).map(([k,v])=>[k,I.pinText(v)]));
for(const[k,g]of Object.entries({tests:"d7477f5fb913950a388e2b7f2fd690c38e71af37",codec:"1e6ede5207f0a41ab642e5d551460e025e1b5f97",original:"281650ab9c84f747bf87d44b771c5837e12ae51b",adapter:"c4573d38cb7f7e73c940270e25d14dcb0a5770ee"}))
 if(pins[k].git_blob!==g)throw Error("fixed functional fixture source "+k);
const q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);let a=n<0n?-n:n,b=d;while(b){const t=a%b;a=b;b=t;}return[n/a,d/a];};
const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>add(a,[-b[0],b[1]]),mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]);
function even(n,d){let s=1n;if(n<0n){s=-1n;n=-n;}const a=n/d,r=n%d;return s*(2n*r>d||(2n*r===d&&a%2n)?a+1n:a);}
const quality=[q(23,24)],quantizers=[];
for(const mode of[1,2,3]){
 const length=[64,3072,16000,12288][mode],period=mode===2?31:mode===1?17:19;
 let square=0n,minDiff=null,maxDiff=null;
 for(let j=0;j<length;j++){
  const x=BigInt(j%period-Math.floor(period/2));
  const a=mode===2?even(32767n*x,128n):even(255n*(256n+x),512n);
  const b=mode===2?even(32767n*(8n*x+1n),1024n):even(255n*(257n+x),512n);
  const diff=b-a;square+=diff*diff;minDiff=minDiff===null||diff<minDiff?diff:minDiff;maxDiff=maxDiff===null||diff>maxDiff?diff:maxDiff;
 }
 const span=mode===2?65535n:255n,den=BigInt(length)*span*span;
 quality.push(q(den-square,den));quantizers.push({mode,count:length,squared_difference_sum:String(square),min_integer_delta:String(minDiff),max_integer_delta:String(maxDiff)});
}
const both=[[q(1),q(1),q(1),q(1)],quality],fees=[q(10,64),q(25,64),q(39,64)];
const utility=both.map(row=>add(mul(row.reduce(add,q(0)),q(1,8)),mul(row.reduce((a,b)=>a[0]*b[1]<b[0]*a[1]?a:b),q(1,2))));
const pay=utility.map(v=>fees.map(f=>{const r=sub(v,f);if(r[0]<0n||r[0]>r[1])throw Error("complete value cube");return String(even(r[0]*(1n<<32n),r[1]));}));
const shapes=[["adapter_w",[4,4,768]],["adapter_b",[4,4]],["flow1_w",[32,44]],["flow1_b",[32]],["flow2_w",[16,32]],["flow2_b",[16]],["policy_w",[5,22]],["policy_b",[5]]];
for(let m=0;m<4;m++)for(const kind of["w","b"])shapes.push(["head"+m+"_"+kind,kind==="w"?[[16448,3072,16000,12288][m],16]:[[16448,3072,16000,12288][m]]]);
if(shapes.reduce((s,r)=>s+r[1].reduce((a,b)=>a*b,1),0)!==827123)throw Error("actual model dimensions");
function counts(budgets){
 if(!budgets.length)return{};
 const c={initial:0,policy:0,feedback:0,pre_flow:0,head:0,post_flow:0};
 for(const b of budgets){const n=b===1?1:9,post=b===1?0:8;
  c.initial++;c.policy+=n;c.feedback+=4*(n+post);c.pre_flow+=4*n;c.head+=16*n;c.post_flow+=post;}
 return c;
}
return{schema:"hepta.finite-joint-gradient-functional-fixture-exact.v1",input_pins:pins,
quality:both.map(row=>row.map(v=>v.map(String))),joint_quality:utility.map(v=>v.map(String)),payoff_Q32:pay,quantizers,
selected_parameters:[...shapes,["embedding_input",[4,768]]].map(([name,shape])=>({name,shape,bytes:4*shape.reduce((a,b)=>a*b,1)})),
call_tallies:{old_positive:counts([]),old_negative:counts([1,2,2]),after:counts([1,1,2,2,...Array(10).fill(2)])},
source_conditions:"All numeric fixture arguments are exact dyadics; F64 quantizer products are exact here. Rational ties-to-even reproduces the original integer operation. Counted graph calls exclude the separate direct-head method, which has no joint.bump wrapper.",
actual_native_execution:false,source_fixture_not_a_science_cohort:true};
}
