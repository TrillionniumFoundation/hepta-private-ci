'use strict';
// Autonomous bit delay for the frozen two-state HCSN law. CPU V8 only.
// Integer intervals are independent of Math.exp; F32 simulation is separate.
function check(t,msg){if(!t)throw Error(msg);}
const S=10n**24n, R=10n**7n, E=500n, D=10, F=Math.fround;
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
function coefficients(d100) {
  // d100 denotes hundredths, allowed drive deviation is 1e-6.
  const d0=fr(d100,100),eps=S/1000000n;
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
  check(ranges.every(x=>x[0]>0n),'positive transfer');
  return ranges;
}
const all=[0n,R,0n,R], cold=[R/2n,R/2n,R/2n,R/2n];
function step(v,c) {
  const [p,a,q,g,b]=c;
  return [floor(p[0]*v[0],R)+a[0]-E,ceil(p[1]*v[1],R)+a[1]+E,
    floor(q[0]*v[2]+g[0]*v[0],R)+b[0]-E,ceil(q[1]*v[3]+g[1]*v[1],R)+b[1]+E];
}
function proof(pair) {
  const drives=pair?[-200,200]:[24,80], coeff=drives.map(coefficients);
  for(const c of coeff){
    const v=step(all,c);
    check(v.every(x=>x>=0n&&x<=R),'unit square is invariant');
  }
  const cut=pair?100000n:20000n;
  const bins={first:[R,-R],nn:[R,-R],np:[R,-R],pn:[R,-R],pp:[R,-R]};
  let short=0,suffix=0;
  function walk(a,b,t,prev,tail) {
    for(let j=0;j<2;j++){
      const x=step(a,coeff[j]),y=pair?step(b,coeff[1-j]):null;
      if(!tail||t+1===D){
        const key=t===0?'first':'np'[prev]+'np'[j];
        const adjust=pair?(j?2600000n:-2600000n):(j?5710000n:4230000n);
        const low=x[2]-(pair?y[3]:0n)-adjust-E,high=x[3]-(pair?y[2]:0n)-adjust+E;
        bins[key][0]=min(bins[key][0],low); bins[key][1]=max(bins[key][1],high);
        if(tail)suffix++;else short++;
      }
      if(t+1<(tail?D:D-1)) walk(x,y,t+1,j,tail);
    }
  }
  walk(cold,cold,0,null,false);walk(all,all,0,null,true);
  check(short===2**D-2&&suffix===2**D,'complete prefix and suffix sets');
  const m=max(-bins.first[0],bins.first[1]),u=min(-max(bins.nn[1],bins.np[1]),min(bins.pn[0],bins.pp[0]));
  check(m<cut&&u>cut,'three output regions');
  return {drives:drives.map(x=>x/100),coeff:coeff.map(row=>row.map(vals)),short,suffix,
    bins:Object.fromEntries(Object.entries(bins).map(([k,v])=>[k,vals(v)])),
    firstAbsMax:num(m),validAbsMin:num(u),cut:num(cut),slack:num(min(cut-m,u-cut))};
}

// Independent numerical development tests, using the rational construction
// order of scale_replay.rates and the update order of scale_replay.flow.
const K=Math.sqrt(1/1024+1e-6),SCALE=1/Math.sqrt(24);
const plus=(x,y)=>F(x+y),times=(x,y)=>F(x*y),over=(x,y)=>F(x/y),
  ex=x=>F(Math.exp(x)),em=x=>F(Math.expm1(x)),unit=x=>Math.max(0,Math.min(x,1));
function simulatedCoefficient(t,bit,pair,clock) {
  const x=2*bit-1;
  const norm=F(Math.sqrt(plus(F(1/1024),F(1e-6))));
  const d=plus(times(F((t?-1:1)*(pair?2:.28)*K),over(x,norm)),F(pair?0:.52));
  const d1=5/9,d2=(1+4*d1)/9,r=(3*d2-2*d1/3)/(3-2/3),j=2*(d2-r),k=1+2*(1-d2);
  const w=3*j/5,u=(j+6*w)/5,b=(k/2+u-w)/3,a=k/4-b-u;
  const h=plus(F(.825),-d),y=Math.max(0,h),z=ex(-y),gap=-em(-y);
  const poly=plus(times(F(a/b),plus(2,z)),times(F(u/b),plus(plus(3,times(2,z)),times(z,z))));
  const call=unit(plus(times(times(gap,gap),poly),times(F(w/b),plus(times(y,F(z**4)),-gap))));
  const put=unit(times(plus(1,times(3,y)),ex(times(-3,y))));
  const hit=h>=0?times(times(plus(.625,times(.5,y)),z),z):plus(1,-times(.375,ex(times(2,h))));
  const lam=plus(.5,hit),eq=over(.5,lam);
  const steady=over(plus(plus(times(3,call),times(9,put)),times(times(4,eq),hit)),16);
  const dt=plus(F(.05),times(F(.95),over(1,plus(1,ex(-clock)))));
  const q=ex(times(-.75,dt)),p=ex(times(-lam,dt)),delta=times(plus(lam,-.75),dt);
  const g=times(times(times(times(.1875,hit),dt),q),delta?over(-em(-delta),delta):1);
  const rb=plus(times(-em(times(-.75,dt)),steady),-times(g,eq));
  const ra=times(-em(times(-lam,dt)),eq);
  return {d,p,q,ra,g,rb};
}
function runtime(pair,mode) {
  const clock=mode==='clock0'?0:10;
  const coeff=[0,1].map(bit=>Array.from({length:pair?2:1},(_,j)=>simulatedCoefficient(j,bit,pair,clock)));
  const cut=F(pair ? .01:.002),W=F(1/(3*SCALE)),zero=[.5,.5,.5,.5];
  function tick(state,bit) {
    const s=mode==='reset'?zero:state,next=[];
    let y=0;
    for(const [j,{p,q,ra,g,rb}] of coeff[bit].entries()){
      const A=s[2*j],B=s[2*j+1];
      const a=plus(times(p,A),ra),b=plus(plus(times(q,B),times(g,A)),rb);
      check(a>=0&&a<=1&&b>=0&&b<=1,'state domain');
      next.push(a,b);
      const act=times(.5,times(6,plus(b,-.375)));
      y=plus(y,times(j?-W:W,act));
    }
    const x=2*bit-1,h1=times(F(SCALE),y);
    const correction=mode==='noCurrent'?0:times(F(pair ? .26:.074),x);
    const score=plus(plus(h1,-correction),F(pair?0:-.122));
    const logits=[-score,cut,score,-2],answer=logits.indexOf(Math.max(...logits))-1;
    check(answer===(Math.abs(score)<=cut?0:Math.sign(score)),'strict head separation');
    return {next,answer,score};
  }
  return {tick,zero,coeff};
}
function exhaustive(pair,mode) {
  const {tick,zero}=runtime(pair,mode);
  let total=0,bad=0,absMin=1,firstMax=0,firstCounter=null;
  const samples={};
  function visit(state,len,previous,code) {
    if(len===16)return;
    for(let j=0;j<2;j++){
      const {next,answer,score}=tick(state,j),w=code*2+j;
      total++;
      if(len)absMin=Math.min(absMin,Math.abs(score));else firstMax=Math.max(firstMax,Math.abs(score));
      if(len===1)samples[['-','+'][previous>0?1:0]+['-','+'][j]]={score,answer};
      if(answer!==previous){
        bad++;
        if(!firstCounter||firstCounter.bits.length>len+1)firstCounter={bits:w.toString(2).padStart(len+1,'0'),answer,expected:previous,score};
      }
      visit(next,len+1,2*j-1,w);
    }
  }
  visit(zero,0,0,0);
  check(total===2**17-2&&((mode==='full')===(bad===0)),'baseline');
  return {mode,total,bad,absMin,firstMax,firstCounter,samples};
}
function longTest(pair) {
  const {tick,zero}=runtime(pair,'full');
  let state=zero,previous=0,bad=0,minAbs=1;
  const n=131072;
  for(let k=0;k<n;k++){
    // Long same-sign runs, alternating signs, aperiodic changes and short runs.
    const j=k<32768?0:k<65536?1:k<98304?k%2:(Math.floor(Math.sqrt(k*37))+Math.floor(k/7))%2;
    const {next,answer,score}=tick(state,j);
    if(answer!==previous)bad++;
    if(k)minAbs=Math.min(minAbs,Math.abs(score));
    previous=2*j-1;state=next;
  }
  check(bad===0,'long stream');
  return {n,bad,minAbs};
}
function verify(){
  const results={suffix:D,driveAbs:1e-6,stateStepAbs:num(E),readAbs:num(E),kappa:K,
    outWeight:1/(3*SCALE),singleDriveWeight:.28*K,pairDriveWeight:2*K};
  for(const pair of [false,true]){
    const cert=proof(pair);
    const coeff=runtime(pair,'full').coeff;
    let driveError=0,transferDistance=0;
    for(const [bit,row] of coeff.entries())for(const [j,v] of row.entries()){
      const id=bit^j;
      driveError=Math.max(driveError,Math.abs(v.d-cert.drives[id]));
      const d=[v.p,v.ra,v.q,v.g,v.rb].map((x,k)=>Math.max(Math.abs(x-cert.coeff[id][k][0]),Math.abs(x-cert.coeff[id][k][1])));
      transferDistance=Math.max(transferDistance,d[0]+d[1],d[2]+d[3]+d[4]);
    }
    check(driveError<=1e-6&&transferDistance<4e-5,'F32 parameter wrapper');
    results[pair?'pair':'single']={cert,driveError,transferDistance,tests:['full','clock0','reset','noCurrent'].map(m=>exhaustive(pair,m)),long:longTest(pair)};
  }
  const dt=.05+.95/(1+Math.exp(-10)),rho=Math.exp(-.5*dt)*(1+.1875*dt);
  results.blankContraction={dt,rho,pairBoundAt40:2*rho**40};
  return results;
}
if(typeof module!=='undefined'&&require.main===module)console.log(JSON.stringify(verify(),null,2));
