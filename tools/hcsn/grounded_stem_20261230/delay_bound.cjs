'use strict';
// Cascaded 28-bit delay for the frozen two-state HCSN law. CPU V8 only.
// All inequalities checked with directed integer arithmetic; no Math.exp.
function check(t,msg){if(!t)throw Error(msg);}
const S=10n**24n, R=10n**7n, E=100n, D=13;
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
  check(0n<=a[0]&&a[1]<=10n*S,'exponent');
  const x=div(a,i(16));
  let t=i(1),s=t,lo;
  for(let k=1;k<=24;k++) {
    t=div(mul(t,x),i(k));
    s=k%2?sub(s,t):add(s,t);
    if(k===23)lo=s[0];
  }
  let r=[lo,s[1]];
  for(let k=0;k<4;k++)r=mul(r,r);
  return r;
}
const one=i(1),half=fr(1,2);
const to7=a=>[floor(a[0]*R,S),ceil(a[1]*R,S)];
const num=a=>Number(a)/Number(R), vals=a=>a.map(num);
function coefficients(center,radius,balanced=false) {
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
  const dt=balanced?fr(21,40):add(fr(1,20),div(fr(19,20),add(one,expNeg(i(10)))));
  const q=expNeg(mul(fr(3,4),dt)),p=expNeg(mul(lam,dt));
  const g=mul(mul(fr(3,16),hit),div(sub(q,p),sub(lam,fr(3,4))));
  const a=mul(sub(one,p),eq), b=sub(mul(sub(one,q),steady),mul(g,eq));
  const ranges=[p,a,q,g,b].map(to7);
  check(ranges.every(x=>x[0]>0n),'positive transfer');
  return ranges;
}

const range=(lo,hi)=>[BigInt(lo),BigInt(hi)];
const maxFirst=10000100n,maxWarm=10076000n,write=1000n;
const profiles=[
  {gain:380,lowFirst:9550000n,lowWarm:9700000n,hiFirst:10472000n,hiWarm:10310000n,lo:18950000,loNear:19640000,hi:21120000},
  {gain:340,lowFirst:9340000n,lowWarm:9460000n,hiFirst:10707000n,hiWarm:10571000n,lo:18670000,loNear:19780000,hi:21420000}
];
const refBox=phase=>[range(9973500,9975000),range(9944000,10007000),range(10020000,10074000)][phase];
const insideRef=(box,phase)=>box[0]>=refBox(phase)[0]&&box[1]<=refBox(phase)[1];
function rms(pr,first){return first?[9999000n,pr.hiFirst]:[9924000n,pr.hiWarm];}
function checkRms(pr,first) {
  const [lo,hi]=rms(pr,first),m=first?pr.lowFirst:pr.lowWarm,M=first?maxFirst:maxWarm;
  const tmp=101000n,err=3000n;
  check(lo*lo*(M*M+tmp*tmp)<=R**4n&&hi*m>=R*R,'normalization envelope');
  check(2n*lo*m>=(BigInt(pr.lo)+err)*R && 2n*hi*M<=(BigInt(pr.hi)-err)*R,'drive range');
  if(first)check(2n*lo*9900000n>=(BigInt(pr.loNear)+err)*R,'narrow drive range');
  return {magnitude:vals([m,M]),compensation:vals([lo,hi])};
}
const all=[0n,R,0n,R], cold=[R/2n,R/2n,R/2n,R/2n];
const both=(x,y)=>[...x,...y];
function hull(v,w){return [min(v[0],w[0]),max(v[1],w[1])];}
function outward(a,b) {
  const u=[a[0]*b[0],a[0]*b[1],a[1]*b[0],a[1]*b[1]];
  return [floor(u.reduce(min),R),ceil(u.reduce(max),R)];
}
// A' and B' minus qB are affine in A. Bound each at A=0 and 1,
// then linearly interpolate endpoint bounds to enclose any A in [0,1].
const cells=new Map();
function envelope(lo,hi,sign) {
  const span=2000;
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
function checkReference(){
  const [p,a,q,g,b]=coefficients(5075600,1,true),env=[a,add(a,p),q,b,add(b,g)];
  check([0,1].every(j=>env[1][j]>=env[0][j]&&env[4][j]>=env[3][j]),'reference monotonicity');
  const stepRef=v=>step(v,env,20n);
  const amp=v=>[floor(60000n*(v[2]-3750000n),7446n),ceil(60000n*(v[3]-3750000n),7446n)];
  let v=cold,trace=[];
  for(let t=1;t<=7;t++){v=stepRef(v);check(insideRef(amp(v),t===1?0:t<7?1:2),'transient reference');trace.push({t,state:v.map(num),amplitude:vals(amp(v))});}
  const box=[5446000n,5463000n,4993500n,5000150n],inside=u=>u.every((x,j)=>j%2?x<=box[j]:x>=box[j]);
  const next=stepRef(box);
  check(inside(v)&&inside(next)&&insideRef(amp(box),2),'time-invariant reference box at t>=7');
  return {trace,box:box.map(num),next:next.map(num),tailAmp:vals(amp(box))};
}

function evidence(pr){
  const wide=[-1,1].map(s=>envelope(pr.lo,pr.hi,s));
  const near=[-1,1].map(s=>envelope(pr.loNear,pr.hi,s));
  for(const c of wide)check(step(all,c).every(x=>x>=0n&&x<=R),'full square invariant');
  const bins={};
  function save(k,span) {bins[k]=bins[k]?hull(bins[k],span):span;}
  function push(v,bit,env=wide){return both(step(v.slice(0,4),env[bit]),step(v.slice(4),env[1-bit]));}
  const Z=x=>[x[2]-x[7],x[3]-x[6]];
  const start=both(cold,cold);
  save('firstN',Z(push(start,0,near)));
  save('firstPnear',Z(push(start,1,near)));
  save('firstPwide',Z(push(start,1,wide)));
  let short=0,tail=0;
  function visit(state,k,prev,free){
    for(let j=0;j<2;j++){
      const next=push(state,j);
      if(!free||k+1===D){
        if(free)tail++;else short++;
        if(k>=1)save((k<6?'early':'late')+'NP'[prev]+'NP'[j],Z(next));
      }
      if(k+1<D-(free?0:1))visit(next,k+1,j,free);
    }
  }
  visit(start,0,null,false); visit(both(all,all),0,null,true);
  check(short===2**D-2&&tail===2**D,'complete enumeration');
  return {wide,near,bins,short,tail};
}
const Yerr=[-1000n,1000n],off=[130000n,130000n];
function category(key,Z,pr,gain=pr.gain){
  const first=key.startsWith('first'),early=key.startsWith('early'),positive=first||key.at(-2)==='P';
  const amp=refBox(first?0:early?1:2);
  let x;
  if(first)x=key==='firstN'?range(-10000100,-9999900):key==='firstPnear'?range(9900000,10000100):[pr.lowFirst,9900000n];
  else x=key.endsWith('N')?[-maxWarm,-pr.lowWarm]:[early?9938000n:9999000n,maxWarm];
  const tx=outward(x,[2600000n,2600000n]);
  const y=add(outward(sub(Z,tx),rms(pr,first)),Yerr);
  const logits=add(y,off).map(v=>v*BigInt(gain));
  const target=positive?logits[0]:-logits[1];
  check(target>0n,'wrong sign');
  // tanh(target/2) >= tanh(min(10,target)/2)
  const e=expNeg(fr(min(10n*R,target),R));
  const saturation=to7(div(sub(one,e),add(one,e)));
  const mag=[floor(amp[0]*saturation[0],R)-write,amp[1]+write];
  const minGoal=(positive&&!first)?(early?9938000n:9999000n):(first?pr.lowFirst:pr.lowWarm);
  const closes=mag[0]>=minGoal&&mag[1]<=(first?maxFirst:maxWarm);
  if(gain===pr.gain)check(closes&&logits[0]>-887000000n&&logits[1]<887000000n,'induction and F32 exponent');
  return {key,closes,Z:vals(Z),x:vals(x),y:vals(y),logits:vals(logits),mag:vals(mag),surplus:num(mag[0]-minGoal)};
}

function run(pr){
  const first=checkRms(pr,true),warm=checkRms(pr,false);
  const {wide,near,bins,short,tail}=evidence(pr);
  const rows=Object.entries(bins).map(([k,s])=>category(k,s,pr));
  check(rows.length===11,'case partition');
  const unproved320=pr.gain===340?Object.entries(bins).map(([k,s])=>category(k,s,pr,320)).filter(x=>!x.closes):undefined;
  const extreme=(list,i)=>i?Math.max(...list):Math.min(...list);
  return {gain:pr.gain,first,warm,drive:vals([pr.lo,pr.hi]),narrowFloor:num(pr.loNear),
    wide:wide.map(f=>f.map(vals)),narrow:near.map(f=>f.map(vals)),short,tail,
    globalLogits:[0,1].map(j=>extreme(rows.map(x=>x.logits[j]),j)),
    minimumMagnitude:Math.min(...rows.map(x=>x.mag[0])),cases:rows,unproved320};
}
function verify(){
  const result={bits:28,stages:12,layers:24,suffix:D,unitSquareStepError:num(E),
    driveError:.0003,referenceStepError:.000002,referenceDriveError:1e-7,
    scratchAmplitude:.0101,yError:.0001,writeError:num(write),
    reference:checkReference(),profiles:profiles.map(run)};
  return result;
}
if(typeof module!=='undefined'&&require.main===module)console.log(JSON.stringify(verify(),null,2));
