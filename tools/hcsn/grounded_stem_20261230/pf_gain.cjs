'use strict';
const ok=require('node:assert/strict').ok;
const P=1n<<64n,down=(a,b)=>a/b-(a%b<0n?1n:0n),up=(a,b)=>-down(-a,b);
const f=(x,y=1)=>[down(P*BigInt(x),BigInt(y)),up(P*BigInt(x),BigInt(y))];
const plus=([a,b],[c,d])=>[a+c,b+d],minus=([a,b],[c,d])=>[a-d,b-c];
const mul=([a,b],[c,d])=>{ok(a>=0n&&c>=0n);return [down(a*c,P),up(b*d,P)]};
const div=([a,b],[c,d])=>{ok(a>=0n&&c>0n);return [down(a*P,d),up(b*P,c)]};
const expMinus=x=>{
  let t=f(1),s=t;x=div(x,f(32));
  for(let i=1;i<=20;i++){
    t=div(mul(t,x),f(i));
    if(i===20){let r=[s[0],s[1]+t[1]];for(let j=0;j<5;j++)r=mul(r,r);return r}
    s=i%2?minus(s,t):plus(s,t);
  }
};
const d=f(51,100);
const h=minus(f(1),mul(f(3,8),expMinus(f(47,20))));
const rate=plus(f(1,2),h),eq=div(f(1,2),rate);
const steady=div(plus(f(9),mul(f(4),mul(h,eq))),f(16));
const db=expMinus(mul(f(3,4),d)),da=expMinus(mul(rate,d));
const u=div(mul(f(3,16),h),minus(rate,f(3,4)));
const coef=mul(u,minus(db,da));
const L=mul(u,minus(f(1,2),eq)),M=minus(minus(steady,f(1,2)),L);
const cap=mul(f(3),minus(steady,f(3,8)));
ok(da[0]>0n&&db[0]>0n&&da[1]<db[0]&&db[1]<P&&L[0]>0n&&M[0]>0n);
ok(plus(db,coef)[1]<f(75,100)[0]&&cap[1]<f(81,100)[0]);

const neg=([a,b])=>[-b,-a],sq=x=>mul(x,x);
function carrier(t){
  let x=L,y=M;
  for(let j=0;j<t;j++){x=mul(x,da);y=mul(y,db)}
  return mul(f(6),minus(minus(steady,plus(x,y)),f(3,8)));
}
function floorRoot(n){
  let b=1n<<BigInt((n.toString(2).length+1)>>1);
  for(;;){
    const a=(b+n/b)>>1n;
    if(a>=b){ok(b*b<=n&&(b+1n)**2n>n);return b}
    b=a;
  }
}
function rms(c){
  const t=plus(div(plus(f(7),sq(c)),f(16)),f(1,1000000));
  return [floorRoot(t[0]*P),floorRoot(t[1]*P)+1n];
}
function sigmoid(k,n,r){
  const negative=n[1]<=0n;
  const a=div(mul(f(k),negative?neg(n):n),r);
  ok(a[1]<=P*50n);
  const u=expMinus(a),v=div(f(1),plus(f(1),u));
  return negative?minus(f(1),v):v;
}
// By complementing b in advance and reflecting all three signs, m=+1 and c>0 suffice.
function features(c,k,a,b){
  const r=rms(c);
  function channel(t){
    let result=f(0);
    for(const p of [-1,1]){
      const S=plus(c,f(a+p*b)),off=f(2*p-2-t);
      const A=sigmoid(k,plus(off,S),r),B=sigmoid(k,minus(off,S),r);
      result=plus(result,minus(A,B));
    }
    return result;
  }
  const high=channel(0),extreme=channel(2),low=minus(plus(extreme,extreme),high);
  return [high,low];
}
const view=t=>t.map(x=>Number(x)/Number(P));
function certify(k,t,minIn,minOut){
  const start=f(minIn,10000)[0],end=f(minOut,10000)[1],noise=P>>12n;
  const multiplier=[carrier(t)[0]/2n,cap[1]];
  let boxes=0,depth=0,low=P,high=0n;
  function interval(lo,hi,level){
    let lower=P,upper=0n;
    for(const a of [-1,1])for(const b of [-1,1]){
      const ab=features([lo,hi],k,a,b);
      const expect=[a+b<0?-1:1,a===b?1:-1];
      for(let i=0;i<2;i++){
        const oriented=expect[i]<0?neg(ab[i]):ab[i];
        if(oriented[0]<lower)lower=oriented[0];
        if(oriented[1]>upper)upper=oriented[1];
      }
    }
    const l=down(lower*multiplier[0],P)-noise,r=up(upper*multiplier[1],P)+noise;
    if(l>=end&&r<=P){
      if(l<low)low=l;if(r>high)high=r;
      boxes++;depth=Math.max(depth,level);return;
    }
    ok(level<20&&lo<hi,'failed '+[k,t,...view([lo,hi,l,r])]);
    const mid=(lo+hi)/2n;
    interval(lo,mid,level+1);interval(mid,hi,level+1);
  }
  interval(start,P,0);
  return {k,t,minIn,minOut,boxes,depth,interval:view([low,high]),units:[String(low),String(high)]};
}

function report(){
  const bounds=[10000,4170,3390,3160,3125,3125];
  const cold=bounds.slice(1).map((x,j)=>certify(2,j+1,bounds[j],x));
  const warm=certify(3,1,3125,3125);
  // Legal interval but an unpaired initial amplitude: lowest admitted c with the cold carrier.
  const c=f(5,16),rho1=div(carrier(1),f(2));
  const warmFailures=[1,2].map(k=>{
    const y=mul(features(c,k,-1,-1)[1],rho1);ok(y[1]<c[0]);
    return {k,gap:view(y),units:y.map(String)};
  });
  // Ordinary add: starting negative carry, then repeated 1+0 propagates the carry.
  // Reflect the entire path to evaluate with positive c until the first wrong sign.
  let v=f(1);const weak=[];
  for(let i=1;i<=4;i++){
    const x=features(v,1,-1,1)[0],rho=div(carrier(i),f(2));
    v=i<4?mul(x,rho):neg(mul(neg(x),rho));
    weak.push({gap:view(neg(v)),units:neg(v).map(String)});
  }
  ok(v[1]<0n&&BigInt(weak[1].units[0])>-5n*P/16n);
  return {scaleBits:64,additiveTolerance:1/4096,cold,warm,warmFailures,weak};
}
console.log(JSON.stringify(report(),null,2));
