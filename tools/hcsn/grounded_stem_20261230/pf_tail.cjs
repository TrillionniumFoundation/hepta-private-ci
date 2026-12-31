'use strict';
// Conditional extension of a single previously specified comparison.
const assert=require('node:assert/strict').ok;
const crypto=require('node:crypto');
const hash=s=>crypto.createHash('sha256').update(s,'utf8').digest();
const run=require('./pf_saturation_result.json');
const check=require('./pf_saturation_check.json');
const first='acd4d624ffcc0adef5cbff9cfee5faab7af5d228';
assert(run.namespace===first&&run.report.N===8192&&run.report.results[3].name==='long');
assert(run.report.results[3].scores.hcsn_saturation.hist.join()==='3,0,7737,0,452');
for(const rep of ['hcsn','ewma'])assert(JSON.stringify(run.bank[rep].saturation.w)===JSON.stringify(check.bank[rep].saturation.w));
function core(time){
  const dt=.02+.98/(1+Math.exp(-time));
  const k=[-1,0,1].map(s=>{
    const z=.825-.25*s/Math.sqrt(.500001),e=Math.exp(-z),r=-Math.expm1(-z);
    const c=r**2*(469/2474*(2+e)+2944/11133*(3+2*e+e*e))+640/3711*(z*e**4-r);
    const h=(.625+.5*z)*e*e,p=(1+3*z)*Math.exp(-3*z);
    const λ=.5+h,u=.5/λ,D=Math.exp(-.75*dt),A=Math.exp(-λ*dt),g=.1875*h*(D-A)/(λ-.75),v=(3*c+9*p+4*u*h)/16;
    return {D,A,g,s:(1-A)*u,t:(1-D)*v-g*u,u,v};
  });
  const a=k[2].u-k[0].u,b=k[2].v-k[0].v,q=k[1];
  const scales=[q.D*b+q.g*a,q.A*a];
  function evolve(obs,gate=false){
    let mass=1;
    let a0=.5,a1=.5,b0=.5,b1=.5,e0=0,e1=0;
    for(const x of obs){
      if(gate)mass*=.01+.98/(1+Math.exp(-8*Math.fround(1/3)*3*x*(b0-b1)));
      const p=k[1+x],n=k[1-x];
      b0=p.D*b0+p.g*a0+p.t;
      b1=n.D*b1+n.g*a1+n.t;
      a0=p.A*a0+p.s;a1=n.A*a1+n.s;
      e0=q.D*e0+(1-q.D)*x;e1=q.A*e1-(1-q.A)*x;
    }
    return [[q.D*b0+q.g*a0+q.t-(q.D*b1+q.g*a1+q.t),q.A*a0+q.s-(q.A*a1+q.s)],
            [q.D*e0,q.A*e1],mass];
  }
  return {prior:b,evolve,scales:[scales,[q.D,-q.A]],k,dt};
}
const fast=core(-.040821995586156845),slow=core(-3.4552645683288574);
const scale=[0,1].map(i=>fast.scales[i].concat(slow.scales[i]));
const rotate=(x,k)=>(x<<k)|(x>>>(32-k));
function random(tag){
  const r=hash(tag),d=new DataView(r.buffer,r.byteOffset,r.byteLength);
  let a=d.getUint32(0,true),b=d.getUint32(4,true),c=d.getUint32(8,true),s=d.getUint32(12,true);
  assert(a|b|c|s);
  return ()=>{
    const value=Math.imul(rotate(Math.imul(b,5),7),9)>>>0,t=b<<9;
    c^=a;s^=b;b^=c;a^=s;c^=t;s=rotate(s,11);
    return value/4294967296;
  };
}
function episode(namespace,i,j){
  const n=128,p=.6,h=0,switches=[];
  const next=random('pf-saturation-extension-v1/'+namespace+'/'+i+'/'+j);
  const flips=Array.from({length:n},next);
  const x=[];let y=1;
  for(let t=0;t<n;t++){
    if(switches.includes(t)||(t>0&&flips[t]<h))y=-y;
    x.push(next()<p?y:-y);
  }
  return {x,y};
}

const PREC=1n<<160n;
const weight=1n<<192n;
const correct=2576980378n;
const suffixMass=Array.from({length:7},(_,i)=>correct**BigInt(i)*(4294967296n-correct)**BigInt(6-i));
const strengths=Array.from({length:8},(_,j)=>1n<<BigInt(j+1));
function start(old=false){
  const counts=old?run.report.results[3].scores.hcsn_saturation.hist:[0,0,0,0,0];
  return strengths.map(t=>{
    const q=40n*t;
    const num=counts.reduce((x,n,j)=>x*(q+20n*BigInt(j-2)-2n)**BigInt(n),PREC);
    const den=q**BigInt(counts.reduce((a,b)=>a+b,0));
    return {lo:num/den,hi:(num+den-1n)/den,den:20n*t*weight};
  });
}
function advance(arm,h){
  for(const v of arm){
    const p=v.den+20n*h-weight;
    v.lo=v.lo*p/v.den;
    v.hi=(v.hi*p+v.den-1n)/v.den;
  }
}
function intervals(arm){
  const lo=arm.reduce((a,b)=>a+b.lo,0n),hi=arm.reduce((a,b)=>a+b.hi,0n),d=8n*PREC;
  return {lowerNano:String(lo*1000000000n/d),upperNano:String((hi*1000000000n+d-1n)/d),
          atLeast120:lo>=120n*d,below120:hi<120n*d};
}

const zero=()=>[.5,.5,.5,.5,0];
function push(v,clock,x){
  const {D,A,g,s,t}=clock.k[1+x],o=clock.k[1-x];
  const [a,b,c,d,e]=v;
  return [A*a+s,D*b+g*a+t,o.A*c+o.s,D*d+o.g*c+o.t,D*e+(1-D)*x];
}
function query(v,clock){
  const [a,b,c,d,e]=v,{D,g,t}=clock.k[1];
  return [D*b+g*a+t-(D*d+g*c+t),D*e];
}
const coefficient=['hcsn','ewma'].map(name=>check.bank[name].saturation.w[1]);
function evaluate(f,s,i){
  const c=coefficient[i],m=2*(c[0]*f+c[11]*(f*s*s)+c[20]*(s*s*s));
  // Positive and negative initial signs are exact reflections of the two-channel
  // recurrences. Average their credits to include score ties.
  const pair=x=>x>0?2:x===0?1:0,old=pair(f),now=pair(m);
  const [F,,S]=scale[i],a=f/F,b=s/S,ideal=(a+32*b*b*(a+b))/512;
  return {old,now,delta:now-old,margin:Math.abs(m),drift:Math.abs(m-ideal),change:pair(m)!==pair(ideal)};
}
function row(){
  return {hist:Array.from({length:7},()=>Array(5).fill(0)),minimum:Infinity,
          random:null,drift:0,change:0,small:0,prior:[0,0,0,0,0,0,0],randomPrior:0};
}
function explore(xs){
  assert(xs.length===128&&xs.every(x=>Math.abs(x)===1));
  let f=zero(),s=zero();
  for(let j=0;j<122;j++){f=push(f,fast,xs[j]);s=push(s,slow,xs[j]);}
  const r=[row(),row()];
  function branch(u,v,d,n,actual){
    if(d<6){
      for(const x of [-1,1])branch(push(u,fast,x),push(v,slow,x),d+1,n+Number(x>0),actual&&xs[122+d]===x);
      return;
    }
    const a=query(u,fast),b=query(v,slow);
    for(let k=0;k<2;k++){
      const q=evaluate(a[k],b[k],k),t=r[k];
      t.hist[n][q.delta+2]++;
      t.minimum=Math.min(t.minimum,q.margin);
      t.prior[n]+=q.old;
      t.drift=Math.max(t.drift,q.drift);t.change+=Number(q.change);t.small+=Number(q.margin<=1e-6);
      if(actual){t.random=q.delta;t.randomPrior=q.old}
    }
  }
  branch(f,s,0,0,true);
  return r;
}
function integrate(v){
  let sum=0n,loss=0n,repair=0n,square=0n,total=0n;
  for(let i=0;i<7;i++)for(let j=0;j<5;j++){
    const q=suffixMass[i]*BigInt(v.hist[i][j]),d=BigInt(j-2);
    sum+=q*d;square+=q*d*d;total+=q;
    if(j<2)loss-=q*d;else repair+=q*d;
  }
  assert(total===weight&&sum%2n===0n&&v.random!==null);
  const x=sum/2n;
  return {x,prior:Number(v.prior.reduce((a,b,k)=>a+suffixMass[k]*BigInt(b),0n))/2/Number(weight),coin:BigInt(v.random)*weight/2n,repair:Number(repair)/2/Number(weight),
          loss:Number(loss)/2/Number(weight),dispersion:Number(square)/4/Number(weight),
          value:Number(x)/Number(weight)};
}
function sample(){
  return {support:0,mean:0,base:0,avgSq:0,unconditionalSq:0,repair:0,loss:0,
          smallest:Infinity,drift:0,changed:0,small:0,hist:Array(5).fill(0),prior:0,randomPrior:0,
          numerators:new Map(),fresh:start(),random:start()};
}
function aggregate(a,q,t){
  a.support++;a.mean+=t.value;
  a.numerators.set(t.x,(a.numerators.get(t.x)||0)+1);
  a.hist[q.random+2]++;a.prior+=t.prior;a.randomPrior+=q.randomPrior/2;
  a.drift=Math.max(a.drift,q.drift);a.changed+=q.change;a.small+=q.small;a.base+=q.random/2;a.avgSq+=t.value**2;
  a.unconditionalSq+=t.dispersion;
  a.loss+=t.loss;a.repair+=t.repair;a.smallest=Math.min(a.smallest,q.minimum);
  advance(a.fresh,t.x);advance(a.random,t.coin);
}
function finish(r){
  const n=r.support,v=r.mean/n;
  const unconditional=r.unconditionalSq/n-v*v,conditional=r.avgSq/n-v*v;
  assert(conditional<=unconditional+1e-12);
  const grouped=Array.from(r.numerators,([k,count])=>[String(k),count]).sort((a,b)=>a[0]<b[0]?-1:1);
  return {n,conditional:v,sampled:r.base/n,repair:r.repair/n,loss:r.loss/n,
    prior:r.prior/n,sampledPrior:r.randomPrior/n,drift:r.drift,changed:r.changed,small:r.small,
    randomHist:r.hist,conditionalIntegers:grouped,
    totalVariance:unconditional,prefixVariance:conditional,minimum:r.smallest,
    fresh:intervals(r.fresh),sampleOnly:intervals(r.random)};
}
function processMore(namespace,N){
  const a=[sample(),sample()],joint=start(true),random=start(true);let exact=0n;
  for(let seed=0;seed<N;seed++){
    const {x,y}=episode(namespace,3,seed);
    assert(y===1);
    const r=explore(x);
    for(let k=0;k<2;k++){
      const q=integrate(r[k]);aggregate(a[k],r[k],q);
      if(!k){advance(joint,q.x);advance(random,q.coin);exact+=q.x}
    }
  }
  const combined=intervals(joint);
  return {namespace,N,completions:64*N,old:intervals(start(true)),combined,randomCombined:intervals(random),
          primary:combined.atLeast120,exactSumNumerator:String(exact),weightExponent:192,
          hcsn:finish(a[0]),ewma:finish(a[1])};
}

function tests(){
  let trials=0,peak=0;
  for(const n of [0,1,2,3,4,5,6,7]){
    const x=episode('DEVELOPMENT',3,n).x,r=explore(x);
    for(let k=0;k<2;k++){
      const z=integrate(r[k]);
      let exact=0n;
      for(let mask=0;mask<64;mask++){
        let count=0,actual=true;
        const v=x.slice();
        for(let d=0;d<6;d++){
          const bit=(mask>>d)&1;count+=bit;
          v[122+d]=2*bit-1;actual=actual&&x[122+d]===v[122+d];
        }
        const direct=seq=>{
          const f=fast.evolve(seq)[k][0],s=slow.evolve(seq)[k][0],w=coefficient[k];
          const output=f*w[0]+f*s*s*w[11]+s*s*s*w[20];
          return [Number(output>0),Number(f>0),2*Math.abs(output)];
        };
        const a=direct(v),b=direct(v.map(c=>-c));
        const delta=a[0]-b[0]-a[1]+b[1];
        if(actual)assert(delta===r[k].random);
        exact+=BigInt(delta)*suffixMass[count];trials++;
        peak=Math.max(peak,Math.abs(a[2]-b[2]));
      }
      assert(2n*z.x===exact);
    }
  }
  const a=start(),terms=[weight,-weight,0n,weight/3n,weight/2n];
  for(const h of terms)advance(a,h);
  for(const v of a){
    const D=v.den**BigInt(terms.length);
    const p=terms.reduce((s,h)=>s*(v.den+20n*h-weight),PREC);
    assert(v.lo*D<=p&&v.hi*D>=p);
  }
  assert(peak<1e-14);
  const out=processMore('DEVELOPMENT',8);
  return {trials,peak,old:out.old,probabilityNumerator:String(correct),test:out};
}
if(process.argv[2]==='--check')console.log(JSON.stringify(tests(),null,2));
else{
  assert(process.argv.length===4&&process.argv[2]==='--run'&&/^[a-f0-9]{40}$/.test(process.argv[3]));
  assert(process.argv[3]!==first);
  console.log(JSON.stringify(processMore(process.argv[3],65536),null,2));
}
