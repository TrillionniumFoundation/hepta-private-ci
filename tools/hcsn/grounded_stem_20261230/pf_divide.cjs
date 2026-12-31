'use strict';
const fs=require('node:fs'),path=require('node:path'),ok=require('node:assert/strict').ok;
const raw=fs.readFileSync(path.join(__dirname,'pf_complete.json'));
const archive=require('node:crypto').createHash('sha256').update(raw).digest('hex');
ok(archive==='0920be287597b8f0d522b28dac9e7580c620fee1d3ba9ffc812807fb62e7b692');
const doc=JSON.parse(raw.toString('utf8'));

const N=43,D=96,A=4096,g=3/16,range=n=>Array.from({length:n},(_,i)=>i),
F=Math.fround,clip=x=>Math.max(-700,Math.min(700,x)),sig=x=>1/(1+Math.exp(-clip(x)));
function rates(){
  const d=.02+.98*sig(-3.75),h=1-.375*Math.exp(2*(.825-2));
  const r=.5+h,e=.5/r,z=(9+4*e*h)/16;
  const db=Math.exp(-.75*d),da=Math.exp(-r*d),k=.75*.25*h*(db-da)/(r-.75);
  return {d,h,r,e,z,db,da,k,ra:(1-da)*e,rb:(1-db)*z-k*e};
}
const R=rates();
function tick(a,b){return [R.da*a+R.ra,R.db*b+R.k*a+R.rb]}
function clock(n=N+1){
  let a=.5,b=.5;return [.375,...range(n).map(()=>{[a,b]=tick(a,b);return 3*(b-.375);})]
}
const H=clock(),tau=range(N+1).map(i=>F(1+(H[i]+H[i+1])/2));

// x is the sign carried by the reserved input 31, x0=0 in this namespace.

function idle(t){
  const d=.02+.98*sig(t),u=.825,z=Math.exp(-u),gap=-Math.expm1(-u);
  const call=gap*gap*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+640/3711*(u*Math.exp(-4*u)-gap);
  const hit=(.625+.5*u)*z*z,rate=.5+hit,eq=.5/rate,put=(1+3*u)*Math.exp(-3*u);
  const steady=(3*call+9*put+4*eq*hit)/16;
  const da=Math.exp(-rate*d),db=Math.exp(-.75*d),k=.1875*hit*(db-da)/(rate-.75);
  let a=.5,b=.5;
  return range(N+1).map(()=>{
    b=db*b+k*a+(1-db)*steady-k*eq;a=da*a+(1-da)*eq;
    return F(1/3)*(3*(b-.375));
  });
}
const idleFast=idle(doc.profiles.fast.time),idleSlow=idle(doc.profiles.slow.time);
function features(c,x,unused,gain=A,reference=c){
  const rms=Math.sqrt((x*x+24+c*c+2*unused*unused)/D+1e-6),v=c/rms,u=1/rms,s=x/rms;
  return tau.map(q=>2*reference*(sig(gain*(v+s-q*u))-sig(gain*(v-s-q*u))));
}
function write(y){
  ok(y.length>=1&&y.length<=N&&y.every(v=>v===1||v===-1));
  const m=tau.map((_,i)=>i<y.length?y[i]*(i?y[i-1]:1):0);
  const d=m.map((x,i)=>x-(i?m[i-1]:0)),row=d.map(x=>F(g*x));
  return {m,d,row,norm:Math.sqrt(6*dot(row,row))};
}
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const sign=d=>Math.abs(d)<=.0625?0:d>=.25?1:d<=-.25?-1:null;
function hard(clock,x,d,bins=tau){
  ok((x===1||x===-1)&&Number.isFinite(clock)&&clock>=0&&clock<=1);
  ok(d.length===N+1&&d.every(v=>Number.isInteger(v)&&Math.abs(v)<=2));
  let sum=0,y=0;
  for(const [i,z] of d.entries()){
    const p=sum;sum+=z;
    ok(Math.abs(sum)<=1&&(!i?sum!==0:p!==0||sum===0));
    if(Math.round(clock*65536)>=Math.round((bins[i]-1)*65536))y+=z;
  }
  ok(sum===0);
  return x*y;
}
// Single unnormalized causal cross-attention block, residual and a four-unit ReLU FFN.
// Every query sees the same immutable 44-token prefix, never later queries.
function token(t){return range(6).map(i=>t>>i&1?1:-1)}
function attention(m,kind){
  const embed=kind==='clock';
  const K=[],V=[];
  for(let j=1;j<=N+1;j++){
    const z=H[j];
    K.push(embed?[F(2*z),F(-z*z)]:token(j));
    V.push(F(m[j-1]));
  }
  return (c,x)=>{
    const query=embed?[F(2**21*c),2**21]:token(c).map(v=>8*v);
    const a=K.map(k=>dot(query,k)),top=Math.max(...a);
    const p=a.map(z=>Math.exp(z-top));
    const residual=[x,0+dot(p,V)/p.reduce((s,t)=>s+t,0)];
    const W1=[[1,1],[1,-1],[0,1],[0,-1]],W2=[1,-1,-2,2];
    const hidden=W1.map(w=>Math.max(0,dot(w,residual)));
    const output=residual[1]+dot(W2,hidden);
    return 2*g*output;
  };
}
function masks(n,init=1){let x=1;return range(n).map(i=>x*=init*(i%2?-1:1))}
const tests=[...range(11).map(i=>({id:'archived'+(i+1),y:doc.profiles.fast.targets.slice(0,i+1)})),
  {id:'obstruction',y:[1,-1,1,-1,1,1,-1,-1,-1]},
  {id:'alternating',y:masks(N)},{id:'opposite',y:masks(N,-1)},
  {id:'constant',y:range(N).map(()=>1)},
  {id:'pulse',y:range(N).map(i=>i===21?-1:1)},
  {id:'runs',y:range(N).map(i=>Math.floor(i/7)%2?-1:1)}];


// Outward enclosures with exact dyadic endpoints. No transcendental calls.
function enclosure(){
  const P=1n<<70n,down=(a,b)=>a/b-(a%b<0n?1n:0n),up=(a,b)=>-down(-a,b);
  const f=(x,y=1)=>[down(P*BigInt(x),BigInt(y)),up(P*BigInt(x),BigInt(y))];
  const plus=([a,b],[c,d])=>[a+c,b+d],minus=([a,b],[c,d])=>[a-d,b-c];
  const mul=([a,b],[c,d])=>{ok(a>=0n&&c>=0n);return [down(a*c,P),up(b*d,P)]};
  const div=([a,b],[c,d])=>{ok(a>=0n&&c>0n);return [down(a*P,d),up(b*P,c)]};
  const expMinus=x=>{
    let t=f(1),s=t;
    for(let i=1;i<=48;i++){
      t=div(mul(t,x),f(i));
      if(i===48)return [s[0],s[1]+t[1]];
      s=i%2?minus(s,t):plus(s,t);
    }
  };
  const v=expMinus(f(15,4));
  const d=plus(f(1,50),mul(f(49,50),div(v,plus(f(1),v))));
  const h=minus(f(1),mul(f(3,8),expMinus(f(47,20))));
  const rate=plus(f(1,2),h),eq=div(f(1,2),rate);
  const steady=div(plus(f(9),mul(f(4),mul(h,eq))),f(16));
  const db=expMinus(mul(f(3,4),d)),da=expMinus(mul(rate,d));
  const u=div(mul(f(3,16),h),minus(rate,f(3,4)));
  const coef=mul(u,minus(db,da));
  const L=mul(u,minus(f(1,2),eq)),M=minus(minus(steady,f(1,2)),L);
  const cap=mul(f(3),minus(steady,f(3,8)));
  ok(da[0]>0n&&db[0]>0n&&da[1]<db[0]&&db[1]<P&&L[0]>0n&&M[0]>0n);
  ok(plus(db,coef)[1]<f(977,1000)[0]&&cap[1]<f(81,100)[0]);
  let p=f(1),q=p,last=f(3,8),slack=P,spacings=P;
  for(let j=0;j<=N;j++){
    p=mul(p,da);q=mul(q,db);
    const c=minus(cap,mul(f(3),plus(mul(M,q),mul(L,p))));
    const t=BigInt((tau[j]-1)*Number(P));
    const a=t-last[1],b=c[0]-t;
    ok(F(tau[j])===tau[j]&&a>f(15,10000)[1]&&b>f(15,10000)[1]);
    if(a<slack)slack=a;if(b<slack)slack=b;
    if(c[0]-last[1]<spacings)spacings=c[0]-last[1];
    const time=BigInt(H[j+1]*Number(P));
    ok(time>=c[0]-P/(1n<<40n)&&time<=c[1]+P/(1n<<40n));
    last=c;
  }
  // Explicit perturbation envelope, using absolute errors in each local update.
  const e=div(f(1,2**22),f(23,1000));
  const delta=minus(minus(minus(f(15,10000),mul(f(3),e)),f(1,100000)),f(1,100000));
  ok(delta[0]*BigInt(A)*100n>55n*10n*P);
  ok(expMinus(f(10))[1]<f(1,20000)[0]);
  const each=plus(plus(mul(f(6),e),f(4,20000)),f(1,100000));
  const err=plus(mul(f(3*2*N,8),each),f(1,100000));
  const low=minus(f(9,32),err);
  ok(low[0]>f(1,4)[1]&&err[1]<f(1,16)[0]);
  const value=x=>Number(x)/Number(P);
  return {unitPower:70,slack:String(slack),minimumSlack:value(slack),minimumSpacing:value(spacings),
    contractionUpper:.977,maxClock:value(cap[1]),local:2**-22,trajectoryBound:value(e[1]),
    totalScoreError:value(err[1]),signedLower:value(low[0]),marginNumerator:String(low[0])};
}


const clockRows=kind=>{
  let a=.5,b=.5,theta=.5;
  return range(N+1).map(()=>{
    [a,b]=tick(a,b);
    theta=kind==='elapsed0'?theta:Math.exp(-1)*theta+(1-Math.exp(-1))*b;
    const c=3*(b-.375);
    return {c:kind==='stuck'?.375:kind==='normal'?c:3*(theta-.375),reference:c};
  });
};
const timed=clockRows('normal'),theta=clockRows('theta');
const calibrated=tau.map((_,j)=>F(1+((j?theta[j-1].c:.375)+theta[j].c)/2));
function assess(test){
  const {id,y}=test,{row,d,m,norm}=write(y),clockAtt=attention(m,'clock'),posAtt=attention(m,'position');
  const names=['hcsn','slow','hard','position','clock','transition','thetaRaw','thetaCalibrated',
    'thetaNoTime','clockStuck','smallGain'];
  const errors=Object.fromEntries(names.map(n=>[n,0]));
  let gap=Infinity,leak=0,sm=Infinity;
  for(let j=0;j<=N;j++)for(const x of [1,-1]){
    const {c}=timed[j],s=2*dot(features(c,x,idleFast[j]),row),expected=x*m[j];
    const a=posAtt(j+1,x),b=clockAtt(c,x);
    const scores=[s,2*dot(features(c,x,idleSlow[j]),row),2*g*hard(c,x,d),a,b,2*g*m[j]*x,2*g*hard(theta[j].c,x,d),
        2*g*hard(theta[j].c,x,d,calibrated),2*g*hard(.375,x,d,calibrated),
        2*dot(features(.375,x,idleFast[j],A,c),row),2*dot(features(c,x,idleFast[j],128),row)];
    scores.forEach((z,i)=>{if(sign(z)!==expected)errors[names[i]]++});
    if(expected)gap=Math.min(gap,s*expected);else leak=Math.max(leak,Math.abs(s));
    for(const z of [a,b])if(expected)sm=Math.min(sm,z*expected);
  }
  for(const k of ['hcsn','slow','hard','position','clock','transition','thetaCalibrated'])ok(!errors[k],id+k);
  let x=1,output=[];
  for(const [j,{c}] of timed.entries()){
    const z=sign(2*dot(features(c,x,idleFast[j]),row));ok(z!==null);
    if(!z)break;
    output.push(z);x=z;
  }
  ok(output.join()===y.join()&&norm<=12);
  return {id,y,d,norm,signedMinimum:gap,postStopPeak:leak,attentionMinimum:sm,errors};
}
function exhaustive(){
  const banks=timed.map(({c},j)=>[features(c,-1,idleFast[j]),features(c,1,idleFast[j])]);
  let words=0,steps=0,paths=0,events=0,weak=0,changes=0;
  for(let n=1;n<=11;n++)for(let code=0;code<2**n;code++){
    const y=range(n).map(j=>(code>>j)&1?1:-1),{row}=write(y);
    let x=1;
    for(let t=0;t<=n;t++){
      x=sign(2*dot(banks[t][Number(x>0)],row));
      ok(x===(y[t]??0));steps++;
    }
    words++;
  }
  const y=doc.profiles.fast.targets,{m,row,d}=write(y),pos=attention(m,'position'),clk=attention(m,'clock');
  for(let code=0;code<2**11;code++){
    let x=1,polarity=1;
    for(let j=0;j<=11;j++){
      if(code>>j&1){x=-x;polarity=-polarity;changes++}
      const v=sign(2*dot(banks[j][Number(x>0)],row)),t=j+1,c=H[t];
      ok(v===(y[j]??0)*polarity&&v===x*m[j]&&v===hard(c,x,d)&&v===sign(clk(c,x))&&v===sign(pos(t,x)));
      if(v!==(y[j]??0))weak++;
      x=v;events++;
    }
    paths++;
  }
  return {words,steps,paths,events,changes,weak};
}
function report(){
  const arms=tests.map(assess),results=exhaustive();
  const errors=Object.fromEntries(Object.keys(arms[0].errors).map(k=>[k,arms.reduce((s,a)=>s+a.errors[k],0)]));
  const active=d=>d.reduce((n,x)=>n+Number(x!==0),0);
  const worst=n=>Math.sqrt((2*g)**2*6*(4*n-2));
  const start=write(tests.find(x=>x.id==='alternating').y),end=write(tests.find(x=>x.id==='opposite').y);
  const jump=Math.sqrt(6*start.row.reduce((s,v,i)=>s+(v-end.row[i])**2,0));
  ok(jump===worst(N)&&jump<12&&worst(N+1)>12);
  const a=write(tests.find(t=>t.id==='constant').y),b=write(tests.find(t=>t.id==='pulse').y);
  const local=active(a.d.map((v,j)=>v-b.d[j]));
  const flip=masks(N);flip[21]*=-1;
  const three=write(flip),maxLocal=active(three.d.map((v,j)=>v-start.d[j]));
  ok(local===2&&maxLocal===3);
  let bad=0;
  for(const z of [[],range(N+1).map(()=>1),[0],[2],[1,-1,0]])try{write(z)}catch{bad++}
  ok(bad===5);
  const gateNorm=tau.reduce((s,v)=>s+2*A**2*(2+v*v),0);
  return {contract:'pf-divide-v1',archive,clock:R,tau,time:H,theta:calibrated,bounds:enclosure(),
    structure:{width:D,layers:2,fields:D*33+8*D*(D+1)+28*(D+7),gateBlockNorm:Math.sqrt(gateNorm),
      dotProducts:D*32+8*D*D+28*(D+7),stateScalars:D*4+4,editAddresses:6*tau.length},
    results:{...results,errors,operatorQueries:arms.length*2*tau.length,local,maxLocal,jump,
      overLimitFormula:worst(N+1),invalidRequests:bad},arms};
}

process.stdout.write(JSON.stringify(report(),null,2)+'\n');
