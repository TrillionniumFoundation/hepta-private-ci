#!/usr/bin/env node
'use strict';
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
const {join}=require('node:path');
const check=(b,s='check')=>{if(!b)throw Error(s)};
const SOURCE='32b171dc58d02588fa23ed5744d255e89e81572b074f21b2f2b6352a37f746f5';
// Candidate generation only. Proof code uses separate integer enclosures.
const invsqrt=1/Math.sqrt(2*Math.PI);
function normal(x) {
  // Compute the smaller tail. Positive central series and continued fraction
  // for the Mills ratio are checked against a separate erfc implementation.
  const z=Math.abs(x);
  let tail;
  if(z>=38)tail=0;
  else if(z>=2.5) {
    let d=0;
    for(let k=z>=6?16:64;k>0;k--) d=k/(z+d);
    tail=invsqrt*Math.exp(-.5*z*z)/(z+d);
  }else {
    let t=z,s=t;
    for(let k=1;k<=36;k++){
      t*=z*z/(2*k+1);
      s+=t;
      if(t<=1e-18)break;
    }
    tail=.5-invsqrt*Math.exp(-.5*z*z)*s;
  }
  return x<0?tail:1-tail;
}

function approximate([x,a,mu,sigma,h,T]){
  let m=0,j=0;
  for(let k=0;k*h<T;k++){
    const y=x+k*a,t=T-k*h,d=sigma*Math.sqrt(t);
    const r=(y+mu*t)/d;
    m+=normal(-r)+Math.exp(-2*mu*y/(sigma*sigma))*normal((-y+mu*t)/d);
    j+=y*Math.exp(-.5*r*r)*invsqrt/(t*d);
  }
  return [m,j];
}
function bracket(x,sigma,h,T,tm,tj) {
  let evaluations=0;
  function inner(a) {
    let lo=0,hi=.6;
    for(let i=0;i<54;i++){
      const mid=(lo+hi)/2;
      if(mid===lo||mid===hi)break;
      evaluations++;
      if(approximate([x,a,mid,sigma,h,T])[0]>tm)lo=mid;
      else hi=mid;
    }
    const mu=(lo+hi)/2;
    evaluations++;
    return {a,mu,prediction:approximate([x,a,mu,sigma,h,T])};
  }
  const endpoints=[inner(.5),inner(1.25)];
  let left=.5,right=1.25;
  for(let i=0;i<54;i++){
    const mid=(left+right)/2;
    if(mid===left||mid===right)break;
    if(inner(mid).prediction[1]>tj)left=mid;
    else right=mid;
  }
  const chosen=inner((left+right)/2);
  return {endpoints,chosen,evaluations};
}

// Closed fixed-point intervals. Both signs of multiplication/division round outward.
const B=1n<<224n;
const floor=(x,y)=>{check(y>0n);return x/y-(x<0n&&x%y!==0n?1n:0n)};
const ceil=(x,y)=>-floor(-x,y);
const lo=(a,b)=>a<b?a:b,hi=(a,b)=>a>b?a:b;
const point=x=>[x,x];
const fp=x=>{
  const q=x*2**224;
  check(Number.isSafeInteger(x)||Number.isInteger(q),'nonrepresentable');
  return point(BigInt(q));
};
const add=([a,b],[c,d])=>[a+c,b+d],sub=([a,b],[c,d])=>[a-d,b-c];
const width=([a,b],t)=>[a-t,b+t];
function times([a,b],[c,d]){
  const p=[a*c,a*d,b*c,b*d];
  return [floor(p.reduce(lo),B),ceil(p.reduce(hi),B)];
}
function div([a,b],[c,d]){
  check(c>0n,'denominator');
  return [floor(a*B,a<0?c:d),ceil(b*B,b>0?c:d)];
}
function square([a,b]){
  return [a<=0n&&b>=0n?0n:lo(a*a,b*b)/B,ceil(hi(a*a,b*b),B)];
}
function root(x){
  check(x>=0n);
  const n=x*B;
  if(!n)return 0n;
  let a=1n<<BigInt((n.toString(2).length+1)>>1);
  while(true){const b=(a+n/a)>>1n;if(b>=a)break;a=b}
  check(a*a<=n&&(a+1n)**2n>n,'sqrt');
  return a;
}
const sqrt=([a,b])=>[root(a),root(b)+1n];
function atanReciprocal(r) {
  let p=r,a=0n,b=0n;
  for(let j=0;j<=64;j++){
    const d=p*BigInt(2*j+1);
    if(j%2){a-=ceil(B,d);b-=B/d}
    else {if(j!==64)a+=B/d;b+=ceil(B,d)}
    p*=r*r;
  }
  return [a,b];
}
const pi=sub(times(fp(16),atanReciprocal(5n)),times(fp(4),atanReciprocal(239n)));
const densityAtZero=div(fp(1),sqrt(times(fp(2),pi)));
function expPoint(y){
  // exp(-y) via degree 59 and 60 at y/256, followed by eight squarings.
  check(0n<=y&&y<=256n*B,'exponential range');
  let term=point(B),sum=point(B);
  for(let k=1;k<=60;k++){
    const d=B*256n*BigInt(k);
    term=[term[0]*y/d,ceil(term[1]*y,d)];
    if(k===60)sum[1]+=term[1];
    else sum=k%2?sub(sum,term):add(sum,term);
  }
  for(let k=0;k<8;k++)sum=square(sum);
  return sum;
}
const expNeg=([a,b])=>[expPoint(b)[0],expPoint(a)[1]];
function normalPoint(x){
  if(x<0n)return sub(fp(1),normalPoint(-x));
  if(x>=9n*B) {
    check(9n*27n**40n>10n**58n,'tail proof');
    return [B-ceil(B,10n**18n),B];
  }
  // Integral of the two Maclaurin bounds for exp(-t*t/2), degrees 209 and 210 in t*t/2.
  let term=point(x),sum=point(x);
  for(let j=1;j<=210;j++){
    const p=x*x*BigInt(2*j-1),q=B*B*BigInt(2*j*(2*j+1));
    term=[term[0]*p/q,ceil(term[1]*p,q)];
    if(j===210)sum[1]+=term[1];
    else sum=j%2?sub(sum,term):add(sum,term);
  }
  const r=add(fp(.5),times(densityAtZero,sum));
  return [lo(B,r[0]),lo(B,r[1])];
}
const cdf=([a,b])=>[normalPoint(a)[0],normalPoint(b)[1]];
function physical(x,a,mu,sigma,h,T) {
  const s2=square(sigma);
  let m=fp(0),j=fp(0),k=0;
  for(;k<=30;k++) {
    const t=sub(T,times(h,fp(k)));
    if(t[1]<=0n)break;
    check(t[0]>0n,'cutoff');
    const y=add(x,times(fp(k),a)),d=times(sigma,sqrt(t));
    const p=div(add(y,times(mu,t)),d),z=div(sub(times(mu,t),y),d);
    const e=div(times(fp(2),times(mu,y)),s2);
    m=add(m,add(cdf(sub(fp(0),p)),times(expNeg(e),cdf(z))));
    j=add(j,div(times(times(y,densityAtZero),expNeg(div(square(p),fp(2)))),times(t,d)));
  }
  check(k===6,'frozen times');
  return [m,j];
}

const scale=10n**18n;
const bounds=([a,b])=>[String(floor(a*scale,B)),String(ceil(b*scale,B))];
const absUpper=([a,b])=>hi(-a,b);
function encode(values){
  const bytes=new Uint8Array(8*values.length),v=new DataView(bytes.buffer);
  values.forEach((x,j)=>v.setFloat64(8*j,x,true));
  return Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('');
}
function decode(s){
  const v=new DataView(Uint8Array.from(s.match(/../g),c=>parseInt(c,16)).buffer);
  return Array.from({length:s.length/16},(_,i)=>v.getFloat64(i*8,true));
}
function run(doc,candidate=null) {
  check(doc.source_commit==='8ba5df3ef01313d7c65792ed7a0d8c2ec9eb9557','baseline');
  const inputs=[doc.baseline_before,...doc.controls_before].map((v,i)=>{
    const upper=v.contexts[1],p=upper.parameters;
    check(p[2]===(upper.call-upper.risk)/2-.1,'drift');
    check(p[1]===.85&&p[3]===.8&&p[4]===.2&&p[5]===1.2,'context');
    const target=i?doc.control_targets[i-1]:doc.point_target;
    const active=approximate(p);
    check(active.every((x,j)=>Math.abs(x-v.prediction[j])<=1e-12),'old prediction');
    return {input:v.input,parameters:p,target,prediction:v.prediction};
  });
  const [x,_,anchor,sigma,h,T]=inputs[0].parameters,[tm,tj]=inputs[0].target;
  check(inputs.length===5&&tm===.43&&tj===.16,'inputs');
  const sol=candidate||bracket(x,sigma,h,T,tm,tj);
  const proofAt=(a,d)=>physical(...[x,a,d,sigma,h,T].map(fp));
  const large=proofAt(1.25,0)[0],small=proofAt(.5,.6)[0];
  const ends=sol.endpoints.map(({a,mu},i)=>{
    const left=mu-1e-9,right=mu+1e-9;
    const [ml,jl]=proofAt(a,left),[mr,jr]=proofAt(a,right);
    const ok=left>0&&right<.6&&ml[0]>fp(tm)[1]&&mr[1]<fp(tm)[0]&&
      (i===0?jr[0]>fp(tj)[1]:jl[1]<fp(tj)[0]);
    return {a,left,right,ml:bounds(ml),mr:bounds(mr),jl:bounds(jl),jr:bounds(jr),ok};
  });
  const exists=large[0]>fp(tm)[1]&&small[1]<fp(tm)[0]&&ends.every(v=>v.ok);
  const proof={minimum_at_zero:bounds(large),maximum_at_hi:bounds(small),ends,exists};
  function replay(slope,stress) {
    const bytes=encode([sol.chosen.a,sol.chosen.mu,slope,anchor]);
    const [a,d0,s,ref]=decode(bytes);
    const rad=stress?ceil(B,10n**8n):0n;
    const rows=inputs.map(({input,parameters:p,target},index)=>{
      const X=width(fp(p[0]),rad),D=width(fp(p[2]),rad);
      const stored=d0+s*(p[2]-ref);
      const MU=stress?width(add(fp(d0),times(fp(s),sub(D,fp(ref)))),B>>48n):fp(stored);
      const inBox=X[0]>=B/4n&&X[1]<=5n*B/4n&&MU[0]>=0n&&5n*MU[1]<=3n*B&&
        a>=.5&&a<=1.25&&sigma>=.6&&sigma<=1&&h>=.1&&h<=.5&&T>0&&T<=3;
      const evalAt=(a,mu)=>physical(X,fp(a),mu,fp(sigma),fp(h),fp(T));
      const loss=([m,j])=>div(add(square(sub(m,fp(target[0]))),square(sub(j,fp(target[1])))),fp(2));
      const old=evalAt(p[1],D),before=loss(old);
      if(!inBox)return {input,index,inBox,ok:false};
      const vals=evalAt(a,MU),after=loss(vals);
      const residual=vals.map((v,j)=>absUpper(sub(v,fp(target[j]))));
      const ok=index?after[1]<before[0]:residual.every(v=>v*10n**10n<=B);
      return {input,index,inBox,stored,drift:bounds(MU),x:bounds(X),old:old.map(bounds),
        prediction:vals.map(bounds),before:bounds(before),after:bounds(after),
        error_upper:residual.map(v=>String(ceil(v*scale,B))),ok};
    });
    return {slope,stress,f64le:bytes,rows,pass:rows.every(v=>v.ok),
      controls:rows.slice(1).filter(v=>v.ok).length};
  }
  const methods=[-8,1,0].flatMap(s=>[replay(s,false),replay(s,true)]);

  return {schema:'hepta.hcsn.window-shift.v1',protocol:'0f0b5a9dc4b664a9bcfa4aab029242eaa12b6019',
    source_sha256:SOURCE,scale:String(scale),precision_bits:224,inputs,sol,proof,
    field_order:['reset','anchor_drift','slope','old_anchor'],methods,primary:exists&&methods[0].pass};
}
if(require.main===module){
  const root=process.argv[2]||join(__dirname,'..');
  const raw=readFileSync(join(root,'window_task_edit_20261230_r3','RESULTS.json'));
  check(createHash('sha256').update(raw).digest('hex')===SOURCE,'context identity');
  process.stdout.write(JSON.stringify(run(JSON.parse(raw.toString('utf8'))))+'\n');
}
