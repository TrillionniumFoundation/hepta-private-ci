'use strict';
// Gated five-bit temporal carrier for the frozen two-state HCSN law. CPU V8 only.
// All inequalities checked with directed integer arithmetic; no Math.exp.
function check(t,msg){if(!t)throw Error(msg);}
const S=10n**24n, R=10n**7n, E=500n, D=10;
const min=(a,b)=>a<b?a:b,max=(a,b)=>a>b?a:b;
function floor(n,d){if(d<0n)return floor(-n,-d);return n>=0n?n/d:-((-n+d-1n)/d);}
const ceil=(n,d)=>-floor(-n,d);
const i=n=>[S*BigInt(n),S*BigInt(n)], add=(a,b)=>[a[0]+b[0],a[1]+b[1]], sub=(a,b)=>[a[0]-b[1],a[1]-b[0]];
const mul=(a,b)=>{
  const n=[a[0]*b[0],a[0]*b[1],a[1]*b[0],a[1]*b[1]];
  return [floor(n.reduce(min),S),ceil(n.reduce(max),S)];
};
function div(a,b) {
  check(b[0]>0n||b[1]<0n,'zero denominator');
  const d=a.flatMap(x=>b.map(y=>[floor(x*S,y),ceil(x*S,y)]));
  return [d.map(v=>v[0]).reduce(min),d.map(v=>v[1]).reduce(max)];
}
const fr=(n,d)=>div(i(n),i(d)), pow=(a,n)=>n===0?i(1):mul(a,pow(a,n-1));
function expNeg(a) {
  check(0n<=a[0]&&a[1]<=512n*S,'exponent');
  const x=div(a,i(1024));
  let t=i(1),s=t,lo;
  for(let k=1;k<=24;k++) {
    t=div(mul(t,x),i(k));
    s=k%2?sub(s,t):add(s,t);
    if(k===23)lo=s[0];
  }
  let r=[lo,s[1]];
  for(let k=0;k<10;k++)r=mul(r,r);
  return r;
}
const one=i(1),half=fr(1,2);
const to7=a=>[floor(a[0]*R,S),ceil(a[1]*R,S)];
const num=a=>Number(a)/Number(R), vals=a=>a.map(num);
function coefficients(center,radius) {
  // Drive arguments in units of 1e-7.
  const d0=fr(center,10000000),eps=BigInt(radius)*S/R;
  const drive=[d0[0]-eps,d0[1]+eps];
  const x=sub(fr(33,40),drive);
  check(x[0]>0n||x[1]<0n,'rate branch');
  const y=x[0]>0n?x:i(0),z=expNeg(y),gap=sub(one,z);
  // Rational ratios from the upstream call polynomial.
  const poly=add(mul(fr(469,2474),add(i(2),z)),mul(fr(2944,11133),add(add(i(3),mul(i(2),z)),pow(z,2))));
  const rawCall=add(mul(pow(gap,2),poly),mul(fr(640,3711),sub(mul(y,pow(z,4)),gap)));
  const clip=a=>a.map(q=>min(S,max(q,0n)));
  const call=clip(rawCall), put=clip(mul(add(one,mul(i(3),y)),expNeg(mul(i(3),y))));
  const hit=x[0]>0n?mul(add(fr(5,8),mul(half,y)),pow(z,2)):sub(one,mul(fr(3,8),expNeg(mul(i(-2),x))));
  const lam=add(half,hit), eq=div(half,lam);
  const steady=div(add(add(mul(i(3),call),mul(i(9),put)),mul(i(4),mul(eq,hit))),i(16));
  const dt=add(fr(1,20),div(fr(19,20),add(one,expNeg(i(10)))));
  const q=expNeg(mul(fr(3,4),dt)),p=expNeg(mul(lam,dt));
  const g=mul(mul(fr(3,16),hit),div(sub(q,p),sub(lam,fr(3,4))));
  const a=mul(sub(one,p),eq), b=sub(mul(sub(one,q),steady),mul(g,eq));
  const ranges=[p,a,q,g,b].map(to7);
  check(ranges.every(x=>x[0]>=0n),'positive transfer');
  return ranges;
}

const range=(lo,hi)=>[BigInt(lo),BigInt(hi)];
const all=[0n,R,0n,R], cold=[R/2n,R/2n,R/2n,R/2n];
const both=(x,y)=>[...x,...y];
function hull(v,w){return [min(v[0],w[0]),max(v[1],w[1])];}
// A' and B' minus qB are affine in A. Bound each at A=0 and 1,
// then linearly interpolate endpoint bounds to enclose any A in [0,1].
const cells=new Map();
function envelope(lo,hi,sign) {
  const span=10000;
  check((hi-lo)%span===0,'drive grid endpoint');
  let env;
  for(let left=lo;left<hi;left+=span) {
    const where=sign*(left+span/2);
    if(!cells.has(where))cells.set(where,coefficients(where,span/2));
    const [p,a,q,g,b]=cells.get(where);
    const cell=[a,add(a,p),q,b,add(b,g)];
    env=env?env.map((v,k)=>hull(v,cell[k])):cell;
  }
  check([0,1].every(j=>env[1][j]>=env[0][j]&&env[4][j]>=env[3][j]),'monotone upper/lower envelopes');
  return env;
}
function step(v,c,err=E){
  const [a0,a1,q,b0,b1]=c,out=[];
  for(let j=0;j<2;j++) {
    const round=j?ceil:floor,e=j?err:-err,A=v[j],B=v[j+2];
    out[j]=round((R-A)*a0[j]+A*a1[j],R)+e;
    out[j+2]=round((R-A)*b0[j]+A*b1[j]+q[j]*B,R)+e;
  }
  return out;
}


const drives=[[110,132],[3.60,3.73],[2.47,2.56],[2.17,2.24],[2.05,2.12],[2,2.07],[1.97,2.05]];
const bands=[[-2,2],[13980,13986],[20347,20353],[23235,23241],
  [24540,24546],[25127,25134],[25389,25397],[25490,25620]].map(v=>v.map(x=>BigInt(x)*100000n));
const sq=x=>x*x;
// Independent of the signed table contents. Premises on total contamination
// and arithmetic still have to be checked on the execution being certified.
function geometry(){
  check(3953n**2n*32n>=5n*10000n**2n,'code overlap');
  const gate=expNeg(fr(360000n-48n*3953n-200n,10000));
  check(gate[1]*10n**10n<412n*S,'analytic selector leakage');
  const g=fr(412,10n**10n);
  const row=mul(mul(mul(i(1017*12),fr(205,1000)),fr(15,4)),g);
  check(row[1]*1000000n<387n*S,'row leakage');
  check(397n**2n*1017n>5n*32n*1000n**2n,'projection coordinate');
  check(16n*1017n*100n**2n-6n*1008n*100n**2n>317n**2n*1017n,'deleted Gram');
  check(150000n*100n<47400n*317n&&5n*47400n**2n<106000n**2n,'inverse and bit recovery');
  return {selectorGateCap:4.12e-8,idealRowAbs:.000387,totalErrorMax:.001,totalErrorL2:.015,
    singularMin:3.17,inverseErrorL2:.00474,idealBitError:.0106};
}
function driveProof(t,C){
  const [lo,hi]=C;
  const [small,big]=drives[Math.min(t,7)-1].map(x=>BigInt(Math.round(x*100)));
  const eps=10240n*R,base=65552n*R*R+eps;
  const l2=40150000n,side=4000000n;
  const minLength=t===1?39650000n:lo-side;
  const maxSq=t===1?sq(40350000n):sq(hi+side)+sq(l2);
  // d = +/-2 (sign + delta) sqrt(base / (||hidden||^2 + D eps)).
  check(sq(2n*988n)*base>=sq(10n*small)*(maxSq+eps),'drive floor');
  check(sq(2n*1012n)*base<=sq(10n*big)*(sq(minLength)+eps),'drive ceiling');
  if(t===1){
    check(32n*(side+hi)*100n<=339n*minLength,'off carrier');
    check(1000n*(side+hi)<2n*256n*R,'first history margin');
  }else{
    check(sq(3200n*minLength)>=sq(3198n)*(sq(minLength)+sq(l2)+eps),'active carrier');
    check(1000n*minLength>544n*256n*R,'active history margin');
  }
}
function carrier(){
  const [p,a,q,g,b]=coefficients(-122007,1),env=[a,add(a,p),q,b,add(b,g)];
  check([0,1].every(j=>env[1][j]>=env[0][j]&&env[4][j]>=env[3][j]),'carrier interpolation');
  const update=v=>step(v,env,20n),box=[7178000n,7190000n,2704000n,2709000n];
  const cv=(B,dir)=>dir(153600000000n*(3750000n-B),62718344n);
  const constraints=(t,v)=>{
    const band=bands[t-1],c=[cv(v[3],floor)-50000n,cv(v[2],ceil)+50000n];
    check(c[0]>=band[0]&&c[1]<=band[1],'carrier amplitude');
    driveProof(t,band);
    return {from:t,state:v.map(num),computedC:vals(c),carrier:vals(band),absDrive:drives[Math.min(t,7)-1]};
  };
  const inside=v=>v.every((x,j)=>j%2?x<=box[j]:x>=box[j]);
  let v=cold;
  const trace=[];
  for(let t=1;t<=7;t++){v=update(v);trace.push(constraints(t,v));}
  check(inside(update(v))&&inside(update(box)),'carrier tail invariant');
  trace.push(constraints(8,box));
  check(expNeg(fr(53425,1000))[1]*10n**6n<S&&expNeg(fr(1785,100))[1]*10n**6n<S,'gate ranges');
  return trace;
}
function test(){
  const envs=drives.map(([lo,hi],index)=>[-1,1].map(sign=>{
    if(index)return envelope(Math.round(1e7*lo),Math.round(1e7*hi),sign);
    const [p,a,q,g,b]=coefficients(sign*1210000000,110000000);
    return [a,add(a,p),q,b,add(b,g)];
  }));
  for(const env of envs)for(const c of env)check(step(env===envs[0]?cold:all,c).every(x=>x>=0n&&x<=R),'state box');
  const first=[],corr=2600000n;
  let short=0,tail=0;
  const stats={};
  function walk(v,t,prev,free=false){
    const c=envs[Math.min(6,t-1)];
    for(let j=0;j<2;j++){
      const x=both(step(v.slice(0,4),c[j]),step(v.slice(4),c[1-j]));
      const Z=[x[2]-x[7],x[3]-x[6]];
      if(!free)short++;else if(t===16)tail++;
      if(t===1)first.push(vals(Z));
      if(t>1&&(!free||t===16)) {
        const k=t<8?String(t):free?'tail':'8-15';
        const sign=j?1n:-1n;
        const low=prev===1?Z[0]-sign*corr:sign*corr-Z[1];
        stats[k]=min(stats[k]??R,low);
      }
      if(t<(free?16:15))walk(x,t+1,j,free);
    }
  }
  walk(both(cold,cold),1,null);
  walk(both(all,all),7,null,true);
  check(short===65534&&tail===1024,'prefix and tail coverage');
  const minimum=Object.values(stats).reduce(min);
  // /32 residual, correction, gate error, final readout error.
  const loss=ceil(10000n+47400n,32n)+ceil(26n*106000n,100n)+10n+10000n;
  check(minimum-loss>210000n,'strict signed readout margin');
  return {short,tail,first,signMarginByTime:Object.fromEntries(Object.entries(stats).map(([k,v])=>[k,num(v)])),
          minimum:num(minimum),maxReadoutLoss:num(loss),certifiedMargin:num(minimum-loss)};
}
function verify(){
  return {D:1024,bits:5,hiddenTolerance:geometry(),
    premises:{carrierBias:[-.0122008,-.0122006],carrierStepError:.000002,carrierOutputError:.005,
    bitEquivalentDriveError:.012,bitStepError:.00005,effectiveGateError:.000001,
    gateLogitError:.1,headTotalArithmeticError:.001,historyArithmeticError:.001},
    carrier:carrier(),memory:test()};
}
if(typeof module!=='undefined'&&require.main===module)console.log(JSON.stringify(verify(),null,2));
