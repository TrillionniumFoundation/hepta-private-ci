'use strict';
// No input records or network access. All values are invented for this regression.
// Rational masses, e.g. using a common denominator. No identity or permission is inferred.
function prior64(masses,cap=(1n<<64n)-1n,exercise=false){
  if(!Array.isArray(masses)||masses.length<1||masses.length>8||
     typeof cap!=='bigint'||cap<=0n||cap>=(1n<<64n))throw Error('shape');
  for(let n of masses)if(typeof n!=='bigint'||n<0n||n>=(1n<<8192n))throw Error('mass');
  const D=masses.reduce((v,w)=>v+w,0n);
  if(!D||D>=(1n<<8192n))throw Error('denominator');
  const gcd=(a,b)=>{while(b){let m=a%b;a=b;b=m}return a};
  const reduce=(n,d)=>{let g=gcd(n,d);return [String(n/g),String(d/g)]};
  const rows=masses.map((n,i)=>({n,i})).filter(t=>t.n>0n),r=BigInt(rows.length);
  if(!exercise&&rows.every(t=>D/gcd(t.n,D)<=cap)){
    return {change:false,pairs:masses.map(n=>reduce(n,D)),tv:['0','1']};
  }
  if(r>cap)throw Error('support');
  const m=masses.map(n=>n===0n?0n:1n+(cap-r)*n/D);
  const left=cap-m.reduce((v,w)=>v+w,0n);
  if(left<0n||left>=r)throw Error('quota');
  for(let t of rows)t.rem=(cap-r)*t.n%D;
  rows.sort((a,b)=>a.rem>b.rem?-1:a.rem<b.rem?1:a.i-b.i);
  for(let i=0;i<Number(left);i++)m[rows[i].i]++;
  let diff=0n;
  for(let [i,n] of masses.entries()){
    if((n===0n)!==(m[i]===0n))throw Error('lost support');
    let u=m[i]*D-cap*n;
    if(u>0n)diff+=u;
  }
  if(m.reduce((v,w)=>v+w,0n)!==cap||diff>r*D)throw Error('quantization');
  return {change:diff!==0n,pairs:m.map(v=>reduce(v,cap)),tv:reduce(diff,cap*D)};
}
if(typeof module!=='undefined')module.exports={prior64};

function run() {
  const S=10n**12n, N=32768n, B=S/16n, fee=B/2n;
  const ensure=(ok,msg)=>{if(!ok)throw Error(msg)};
  const min=(a,b)=>a<b?a:b, max=(a,b)=>a>b?a:b, clip=x=>min(0n,max(-S,x));
  const floor=(a,b)=>a>=0n?a/b:-((-a+b-1n)/b);
  const ceil=(a,b)=>-floor(-a,b);
  const f=x=>(x<0n?'-':'')+String((x<0n?-x:x)/S)+'.'+String((x<0n?-x:x)%S).padStart(12,'0');
  function root(x) {
    ensure(x>=0n,'negative radicand');
    let a=1n<<BigInt(Math.ceil(x.toString(2).length/2));
    while(true){let b=(a+x/a)/2n; if(b>=a)break; a=b}
    ensure(a*a<=x&&(a+1n)**2n>x,'sqrt bracket');
    return [a,a*a===x?a:a+1n];
  }
  // K=2, Nrows=6, deltaP = deltaC = 1/40 in round 1. ln 2 < 7/10.
  function radius(n,mult,rows=6n) {
    ensure(n>0n,'no confirmed samples');
    const count=mult*rows*n*(n+1n)*40n;
    const k=BigInt((count-1n).toString(2).length);
    ensure((1n<<k)>=count&&((1n<<(k-1n))<count),'ceil(log2)');
    const a=7n*k*S*S, b=20n*n;
    let u=root(ceil(a,b))[1];
    ensure(u*u*b>=a&&(u-1n)**2n*b<a,'outward radius');
    return min(S,u);
  }
  const e=radius(N,4n),t=radius(N,2n);
  // M=1, rho=1, lambda=0, beta=beta2/2. The raw branch is only for A2.
  function F(p,x,y,c=0n,beta2=1n,raw=false){
    ensure(0n<=p&&p<=S&&c>=0n&&[1n,2n].includes(beta2),'backup domain');
    ensure(raw||(x===clip(x)&&y===clip(y)),'terminal not projected');
    const m=p*x+(S-p)*y-c*S;
    const [lo,hi]=root(S**4n+p*(S-p)*(x-y)**2n);
    return [clip(floor(2n*m-beta2*(hi-S*S),4n*S)),clip(ceil(2n*m-beta2*(lo-S*S),4n*S))];
  }
  const point=x=>[x,x];
  const pv=F(S/2n,-S,0n), optimistic=F(0n,-S,0n);
  ensure(64n*pv[0]**2n>=5n*S*S&&64n*pv[1]**2n<=5n*S*S&&pv[1]<0n&&optimistic.every(v=>v===0n),'optimism');
  // d(-Jhat)/dq = 1/2 at q=1/2, since d(q(1-q))/dq=0. Gamma cancels exactly.
  const derivative=[1n,20n,10n**18n].map(g=>S/2n+g*(-S+S));
  ensure(derivative.every(v=>v===S/2n),'regularizer');
  const tv=(a,b)=>a.reduce((v,w,i)=>v+max(w-b[i],0n),0n);
  const q=[1n,6n,3n],p=[7n,2n,1n],s=[6n,3n,1n],l=[2n,3n,1n],u=[2n,5n,3n];
  const d=tv(l,q),a=10n-l.reduce((v,w)=>v+w);
  ensure(tv(l,u)===0n&&tv(l,s)===0n&&tv(u,q)===1n&&tv(p,s)===1n&&d===1n&&a===4n&&tv(p,q)===a+2n*d,'Completion TV');
  let sharp=0, cases=0, diameter=0n, tighter=0, tightInside=0, maxSlack=0n;
  const pts=[];
  for(let i=0n;i<=10n;i++)for(let j=0n;i+j<=10n;j++)pts.push([i,j,10n-i-j]);
  const complete=pts.filter(w=>tv(l,w)===0n);
  const near=w=>complete.map(v=>tv(v,w)).reduce(min);
  const plausible=pts.filter(v=>near(v)<=1n);
  for(let v of pts) {
    ensure(near(v)===tv(l,v),'distance identity');
    // Tight per-predictor TV. For any proper subset B, minimize p(B) on the completed law set.
    let exact=0n;
    for(let mask=0;mask<7;mask++){
      const sum=r=>r.reduce((a,x,i)=>a+((mask>>i)&1?x:0n),0n);
      exact=max(exact,sum(v)-max(0n,sum(l)-1n));
    }
    ensure(exact===plausible.map(w=>tv(v,w)).reduce(max),'exact envelope');
    let slack=min(10n,1n+a+near(v))-exact;
    if(slack>0n){tighter++;if(near(v)<=1n)tightInside++}
    maxSlack=max(maxSlack,slack);
    for(let w of plausible){
      const bound=min(10n,1n+a+near(v));
      ensure(tv(v,w)<=bound,'error radius');
      cases++;if(tv(v,w)===bound)sharp++;
      if(near(v)<=1n)diameter=max(diameter,tv(v,w));
    }
  }
  ensure(diameter===6n,'diameter');
  const full=F(15n*S/16n,-S,0n,0n,2n), outside=F(15n*S/16n,-5n*S/4n,S/4n,0n,2n,true);
  const projected=F(15n*S/16n,clip(-5n*S/4n),clip(S/4n),0n,2n);
  ensure(full[0]-outside[1]>S/8n&&outside[0]>-S&&full[1]<0n&&String(full)===String(projected),'A2');
  for(let z of [0n,S]){
    ensure(max(z-S/2n,S/2n-z)===S/2n&&S/2n>e,'A1');
  }
  // Two complete policies, one action per visited history. First outcome at root = rare.
  function fixture(){
    return [1n,12n,8n,1n,12n,7n].map((k,i)=>({
      generation:i<3?'old':'new', history:['root','rare','common'][i%3],
      action:'fixed',schema:'binary',physical:i<3?'theta0':'theta1', confirmed:true,
      n:N,left:k*N/16n,right:(16n-k)*N/16n,fee,B
    }));
  }
  function validate(rows){
    ensure(rows.length===6,'coverage');
    let spec=fixture();
    for(let [i,r] of rows.entries()){
      for(let field of ['generation','history','action','schema','physical','B','confirmed','n'])
        ensure(r[field]===spec[i][field],field);
      ensure(typeof r.left==='bigint'&&typeof r.right==='bigint'&&r.left>=0n&&r.right>=0n&&r.left+r.right<=N,'counts');
      ensure(typeof r.fee==='bigint'&&r.fee>=0n&&r.fee<=B,'fee');
    }
  }
  function bounds(r,x,y,e,t){
    // Each confirmed row has n equal known fees. Unknown outcome does not imply unknown cost.
    const p0=max(0n,floor(r.left*S,N)-e),p1=min(S,S-floor(r.right*S,N)+e);
    const dc=ceil(B*t,S),c0=max(0n,r.fee-dc),c1=min(B,r.fee+dc);
    const L=[p0,p1].map(p=>F(p,x[0],y[0],c1)[0]).reduce(min);
    const U=[p0,p1].map(p=>F(p,x[1],y[1],c0)[1]).reduce(max);
    ensure(L<=U,'order');
    return {v:[L,U],p:[p0,p1],c:[c0,c1]};
  }
  function policy(rows,e,t){
    let [r,x,y]=rows;
    const rare=bounds(x,point(-S),point(0n),e,t),common=bounds(y,point(-S),point(0n),e,t);
    const top=bounds(r,rare.v,common.v,e,t);
    // Cross-check 5 equally spaced probabilities (including endpoints) and both fee endpoints per row.
    let grid=0;
    function values(b,children){
      let r=[];
      for(let i=0n;i<=4n;i++){
        let p=b.p[0]+i*(b.p[1]-b.p[0])/4n;
        for(let c of b.c)for(let [x,y] of children) {
          let v=[F(p,x[0],y[0],c)[0],F(p,x[1],y[1],c)[1]];
          ensure(b.v[0]<=v[0]&&v[1]<=b.v[1],'grid containment');r.push(v);
        }
      }
      return r;
    }
    let end=[[point(-S),point(0n)]],a=values(rare,end),b=values(common,end);
    grid=values(top,a.flatMap(x=>b.map(y=>[x,y]))).length;
    return {rare,common,top,grid};
  }
  const approve=(x,y)=>x[0]>y[1];
  function solve(rows){
    validate(rows);
    let old=policy(rows.slice(0,3),e,t),fresh=policy(rows.slice(3),e,t);
    return {old,fresh,margin:fresh.top.v[0]-old.top.v[1],strict:approve(fresh.top.v,old.top.v)};
  }
  let baseline=solve(fixture());
  let trend=[],prev=null;
  // Mask successes first. Keep all units and all fees. Never change the denominator.
  for(let j=0n;j<=16n;j++){
    let rows=fixture(),r=rows[4],miss=j*N/16n;
    r.right=max(0n,r.right-miss);r.left=N-miss-r.right;
    let cur=solve(rows),[l,u]=cur.fresh.top.v;
    if(prev)ensure(l<=prev[0]&&prev[1]<=u,'nested intervals');
    prev=[l,u];
    trend.push({pending:Number(miss),v:[l,u],margin:cur.margin,strict:cur.strict});
  }
  ensure(!approve([-S/2n,0n],[-S,-S/2n]),'equality');
  let rejected=[];
  function negative(name,reason,mutate){
    let rows=fixture();mutate(rows,rows[4]);
    try{solve(rows)}catch(err){ensure(err.message===reason,name+' reason');rejected.push(name);return}
    throw Error('negative '+name);
  }
  negative('checkpoint','physical',(_,r)=>r.physical='theta2');
  negative('unconfirmed membership','confirmed',(_,r)=>r.confirmed=false);
  negative('missing cost bound','B',(_,r)=>r.B=null);
  negative('above bound','fee',(_,r)=>r.fee=B+1n);
  negative('negative fee','fee',(_,r)=>r.fee=-1n);
  negative('undisclosed outcome','schema',(_,r)=>r.schema='ternary');
  negative('undeclared action','action',(_,r)=>r.action='alternate');
  negative('copied row','history',rows=>rows[4]=rows[5]);
  negative('partial round','coverage',rows=>rows.pop());
  negative('too many labels','counts',(_,r)=>r.left++);
  negative('omitted trials','n',(_,r)=>r.n--);
  negative('old generation','generation',(_,r)=>r.generation='old');
  // Exhaust the boundary cases on denominator 5. The oracle discretizes both s and p.
  function boundary(){
    const counts={checked:0,noLabels:0,zeroEpsilon:0,fullRadius:0,K1:0};
    function grid(k,n){
      if(k===1)return [[n]];
      const out=[];
      for(let j=0;j<=n;j++)for(let rest of grid(k-1,n-j))out.push([j,...rest]);
      return out;
    }
    const tvN=(p,q)=>p.reduce((s,v,i)=>s+Math.max(0,v-q[i]),0);
    const n=5;
    for(let k=1;k<=4;k++){
      const qs=grid(k,n);
      for(let ll of grid(k+1,n)){
        const l=ll.slice(0,k), ss=qs.filter(s=>tvN(l,s)===0);
        const ds=qs.map(p=>Math.min(...ss.map(s=>tvN(p,s))));
        for(let eps=0;eps<=n;eps++){
          let ps=qs.filter((_,i)=>ds[i]<=eps);
          for(let q of qs){
            let v=0;
            for(let mask=0;mask<(1<<k)-1;mask++){
              let sum=x=>x.reduce((s,x,i)=>s+((mask>>i)&1?x:0),0);
              v=Math.max(v,sum(q)-Math.max(0,sum(l)-eps));
            }
            let oracle=Math.max(...ps.map(p=>tvN(q,p)));
            ensure(oracle===v,'boundary oracle');counts.checked++;
            if(ll[k]===n||eps===n)ensure(v===n-Math.min(...q),'simplex');
            if(ll[k]===n)counts.noLabels++;
            if(eps===0)counts.zeroEpsilon++;
            if(eps===n)counts.fullRadius++;
            if(k===1){ensure(v===0,'singleton');counts.K1++}
          }
        }
      }
    }
    return counts;
  }
  const edges=boundary();
  // Arithmetic witness only. Does not import or call the upstream one-step core.
  function carry(){
    const m=2n**63n, bits=x=>x.toString(2).length;
    const gcd=(u,v)=>v===0n?u:gcd(v,u%v);
    const b=[m,m+1n],den=b[0]+b[1];
    ensure(b.every(t=>bits(t)===64&&bits(t-1n)<=64&&gcd(t-1n,t)===1n),'kernel');
    ensure(b.every(t=>gcd(t,den)===1n)&&bits(den)===65,'posterior');
    return {kernelDenominators:b.map(String),posteriorNumerators:[...b].reverse().map(String),posteriorDenominator:String(den),bits:bits(den),fitsNextPrior:false};
  }
  const carryWitness=carry();
  function testPrior(){
    let count=0,rejected=0;
    function sweep(k,n,prefix){
      if(k===1){prior64([...prefix,BigInt(n)],13n,true);count++;return}
      for(let j=0;j<=n;j++)sweep(k-1,n-j,[...prefix,BigInt(j)]);
    }
    for(let k=1;k<=8;k++)for(let n=1;n<=8;n++)sweep(k,n,[]);
    for(let args of [[[]],[[0n,0n]],[[-1n,2n]],[[1n,2n],1n],[[1]],[[1n<<8192n]],[Array(9).fill(1n)]]){
      try{prior64(...args)}catch(e){rejected++;continue} throw Error('prior negative');
    }
    ensure(!prior64([1n,2n,0n]).change,'representable prior');
    const m=1n<<63n,cap=2n*m-1n,carry=prior64([m+1n,m]);
    ensure(carry.change&&carry.tv[0]==='1'&&BigInt(carry.tv[1])===cap*(2n*m+1n),'carry tv');
    // A second observation selecting the first two states. Both models assign positive mass.
    const masses=[1n,3n,m*(m-4n)],rare=prior64(masses);
    ensure(rare.change&&rare.pairs[0][0]==='1'&&rare.pairs[1][0]==='1'&&
      rare.pairs[0][1]===String(cap)&&rare.pairs[1][1]===String(cap),'rare support');
    const trueFirst=masses[0]*S/(masses[0]+masses[1]);
    const approxFirst=S/2n;
    ensure(approxFirst-trueFirst===S/4n,'conditional amplification');
    return {count,rejected,carry,rare,conditionalTV:approxFirst-trueFirst};
  }
  const quantization=testPrior();
  // Separate deterministic sensitivity panel after the six-row check. 3 * (1 + 65) declared rows.
  const nrows=3n*(1n+65n),eAll=radius(N,4n,nrows),tAll=radius(N,2n,nrows);
  const oldAll=policy(fixture().slice(0,3),eAll,tAll);
  const positive=[],delayed=[],flips=[],distinct=new Set(),budgetError=[];
  for(let k=0;k<=64;k++){
    let rows=fixture(),j=rows[5];
    validate(rows);
    for(let r of rows.slice(3)){r.generation='candidate'+k;r.physical='theta@'+k;distinct.add(r.generation+'/'+r.history)}
    j.left=N*BigInt(k)/64n;j.right=N-j.left;
    const full=policy(rows.slice(3),eAll,tAll);
    const under=policy(rows.slice(3),e,t);
    if(approve(full.top.v,oldAll.top.v))positive.push(k);
    else if(approve(under.top.v,baseline.old.top.v))budgetError.push(k);
    rows[4].left=0n;rows[4].right=0n;
    const unknown=policy(rows.slice(3),eAll,tAll);
    ensure(unknown.top.v[0]<=full.top.v[0]&&unknown.top.v[1]>=full.top.v[1],'mask');
    if(approve(unknown.top.v,oldAll.top.v)){
      ensure(positive.includes(k),'mask cannot approve');
      delayed.push(k);
    }else if(positive.includes(k))flips.push({k,before:full.top.v[0]-oldAll.top.v[1],pending:unknown.top.v[0]-oldAll.top.v[1]});
  }
  ensure(distinct.size+3===Number(nrows),'all rows');
  const panel={nrows:Number(nrows),eAll,tAll,old:oldAll.top.v,positive,delayed,flips,budgetError};
  return JSON.stringify({source:'synthetic regression only',epsilon:e,t,optimism:{physical:pv,predicted:optimistic,trueGain:0,derivative},
    geometry:{grid:pts.length,complete:complete.length,plausible:plausible.length,cases,sharp,tighter,tightInside,maxSlack_tenths:Number(maxSlack),diameter_tenths:Number(diameter)},
    sharedLabel:{possiblePaths:2,tv:S/2n},clip:{full,outside,projected},
    baseline,trend,panel,edges,carryWitness,quantization,rejected},(_,v)=>typeof v==='bigint'?f(v):v,2)+'\n';
}
if(typeof module!=='undefined'&&require.main===module)process.stdout.write(run());
