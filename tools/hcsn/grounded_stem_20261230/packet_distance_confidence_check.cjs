'use strict';
const {encode,decode}=require('./packet_distance_sync.cjs');
const {observe,history,checkPolicy,compile,scan}=require('./packet_distance_confidence.cjs');
const assert=(x,m)=>{if(!x)throw Error(m);};
const full=Array(7).fill(31),erase=(j,m=31)=>full.map((x,k)=>k===j?x^m:x);
function masks(){
  const tables={oneBit:{},allPositions:{},oneDataLossPerWord:{}};
  function record(M,name){
    const a=checkPolicy(M,2),b=checkPolicy(M,1),c=checkPolicy(M,0);
    const key=[a.projected,a.radius,b.radius,c.radius].join('/');
    const t=tables[name];t[key]=(t[key]||0)+1;
  }
  for(let j=0;j<7;j++)for(let b=0;b<5;b++)record(erase(j,1<<b),'oneBit');
  for(let s=0;s<128;s++)record(full.map((v,j)=>s>>j&1?0:v),'allPositions');
  for(let s=0;s<2187;s++){
    let r=s;
    const M=full.map(v=>{const b=r%3;r=Math.floor(r/3);return v^(1<<b);});
    record(M,'oneDataLossPerWord');
  }
  return tables;
}
function dataMasks(){
  // Independent enumeration of all 2^21 low-bit masks.
  const N=1<<21,dist=new Uint8Array(N);dist.fill(8);
  for(let d=1;d<1024;d++){
    let a=1;
    while((a^d)<1||(a^d)>1017)a++;
    const x=encode(a),y=encode(a^d);
    const support=x.reduce((s,w,j)=>s|((w^y[j])<<(3*j)),0);
    dist[(N-1)^support]=0;
  }
  for(let i=1;i<N;i*=2)for(let j=i;j<N;j+=2*i)
    for(let k=0;k<i;k++)if(!dist[j+k])dist[j-i+k]=0;
  const count=[0,0,0,0,0],worstLoss=[-1,-1,-1,-1,-1];
  for(let m=0;m<N;m++){
    if(dist[m])for(let k=0;k<21;k+=3){
      const rest=m&~(7<<k);
      if(rest!==m)dist[m]=Math.min(dist[m],1+dist[rest]);
    }
    assert(dist[m]<=4,'distance');
    let n=0;
    for(let z=m;z;z&=z-1)n++;
    count[dist[m]]++;worstLoss[dist[m]]=Math.max(worstLoss[dist[m]],21-n);
    if(m%10007===0||m===N-1){
      const M=full.map((v,j)=>24|((m>>(3*j))&7));
      assert(checkPolicy(M,2,true).projected===dist[m],'mask cross-check');
    }
  }
  return {count,worstLoss};
}
function continuous(){
  assert(history(-2470001,0)==='cold'&&history(2930001,0)==='ready'&&history(1,3000000)===null,'history');
  const calculate=(y,b)=>observe(Array(5).fill(y),Array(5).fill(b));
  assert(calculate(100001,110200).mask===31&&calculate(100000,110201).mask===0,'legacy threshold');
  assert(calculate(-100001,310202).mask===0&&calculate(-100001,310201).mask===31,'robust threshold');
  assert(calculate(0,0)===null&&calculate(0,-1)===null,'inconsistent premise');
  let tested=0,oldReject=0,fullReturn=0;
  for(let j=0;j<7;j++)for(let b=0;b<5;b++){
    const M=erase(j,1<<b),safe=compile(M,1),strong=compile(M,2);
    for(let id=1;id<=1017;id++){
      const c=encode(id),original=c[j],scores=[],bounds=[];
      for(let i=0;i<5;i++){
        const bit=original>>i&1,sign=bit?1:-1;
        scores.push(sign*(i===b?-100001:210201));
        bounds.push(i===b?310202:0);
      }
      const measured=observe(scores,bounds);
      assert(measured.mask===M[j]&&measured.value===(original&M[j]),'confidence erasure');
      // One other word is actually substituted. The old hard sign gets
      // the low-confidence bit wrong, creating two observed differences.
      c[(j+1)%7]^=31;c[j]^=1<<b;
      if(!decode(c))oldReject++;
      assert(safe.decode(c)?.address===id,'bounded error plus bit erasure');
      const x=strong.decode(c);if(x){assert(x.address===id,'wrong stronger profile');fullReturn++;}
      tested++;
    }
  }
  assert(oldReject===tested,'negative control');
  return {tested,oldReject,budgetOneReturn:tested,budgetTwoReturn:fullReturn};
}
function positions(){
  let clean=0,pairs=0;
  for(let j=0;j<7;j++){
    const M=erase(j),tight=compile(M,2),one=compile(M,1);
    assert(tight.radius===0&&one.radius===1,'erasure profiles');
    for(let a=1;a<=1017;a++){
      const words=encode(a);
      words[j]^=31; // Unknown values are immaterial; deliberately invert all bits.
      assert(tight.decode(words)?.address===a,'known missing time');clean++;
      for(let k=0;k<7;k++)if(k!==j){
        for(let e=1;e<32;e++){
          words[k]^=e;
          assert(one.decode(words)?.address===a,'missing time and one substitution');
          assert(tight.decode(words)===null,'do not hide second-hard-error risk');
          words[k]^=e;pairs++;
        }
      }
    }
  }
  const w=encode(1),c=encode(2);
  w[4]=c[4];w[5]=c[5];
  const a=compile(erase(0),1).decode(w),b=compile(erase(0),2).decode(w);
  assert(a?.address===2&&b===null,'incompatible error model');
  return {clean,pairs,twoHardErrorsAndOneErasure:{from:1,budgetOne:a,budgetTwo:b}};
}

function stream(){
  const ids=[35,1,67,1017,42],all=ids.flatMap(encode).map(value=>({value,mask:31}));
  let knownRecovered=0,deletedRecovered=0,deletedNextLost=0;
  for(let j=7;j<14;j++){
    const erased=all.slice(),removed=all.slice();
    erased[j]=observe(Array(5).fill(null),Array(5).fill(0));
    removed.splice(j,1);
    const one=scan(erased).map(x=>x.address),two=scan(removed).map(x=>x.address);
    assert(one.join()===ids.join(),'hold erasure position');knownRecovered++;
    let last=-1;
    for(const x of two){const t=ids.indexOf(x);assert(t>last,'false re-alignment');last=t;}
    if(two.includes(1))deletedRecovered++;if(!two.includes(67))deletedNextLost++;
  }
  const v=encode(630).slice(1).concat(encode(4)[0]).map(x=>x&7);
  const tagsMissing=Array(7).fill(7);
  const trusted=compile(tagsMissing,0,true).decode(v);
  const uncertain=compile(tagsMissing,0,false).decode(v);
  assert(trusted?.address===78&&uncertain===null,'phase alias');
  const partial=[29,27,30,29,29,30,30],mod=compile(partial,1);
  for(let a=1;a<=1017;a++)assert(mod.decode(encode(a))?.address===a,'all words partly unknown');
  assert(compile(full.map(x=>x^1),0,true).projected===0,'repeated low bit');
  return {ids,knownRecovered,deletedRecovered,deletedNextLost,
    missingTags:{stream:[630,4],offset:1,v,incorrectlyAssumedAligned:trusted,unknownPhase:uncertain},
    everyWordPartial:{mask:partial,projected:mod.projected,radius:mod.radius,clean:1017}};
}
function pft(){
  // First five sign positions of the 11-bit address construction.
  const sign5=i=>{
    let r=0;
    for(let j=0;j<5;j++){
      const f=1|(j<<1)|((j&1)?(j>>1)<<6:0)|(((j&6)===6?1:0)<<10);
      let b=0;
      for(let t=i&f;t;t&=t-1)b^=1;
      r|=b<<j;
    }
    return r;
  };
  const freq=n=>{const a=Array(32).fill(0);for(let i=0;i<n;i++)a[sign5(i)]++;return a;};
  assert(freq(1024).every(x=>x===32),'uniform five-bit projections');
  const count=freq(1017);
  const limits=[4.12e-8,2.10e-11,1.06e-14,5.4e-18,2.8e-21,1.4e-24];
  const dots=[.3953,.2372,.0791,-.0790,-.2371,-.3952];
  for(let i=0;i<6;i++)assert((5-2*i)/Math.sqrt(160)<=dots[i]&&Math.exp(48*dots[i]-36+.02)<limits[i],'selector');
  const measured=[];
  for(let w=0;w<32;w++){
    let s=0;
    for(let j=0;j<32;j++){
      let d=0;
      for(let t=w^j;t;t&=t-1)d++;
      s+=count[j]/(1+Math.exp(36-48*(5-2*d)/Math.sqrt(160)-.02));
    }
    measured.push(s);
  }
  const total=limits.reduce((s,x,i)=>s+32*[1,5,10,10,5,1][i]*x,0);
  const delta=total*.205*3.75*12;
  const norm=delta*Math.sqrt(34),bit=norm*Math.sqrt(5)/3.17,ratio=norm/(3.965-norm);
  const drive=bit+ratio*(1.012+bit);
  assert(Math.max(...measured)<=total&&drive<.000069,'footprint');
  const n=1017,c=1016;
  const P=Array.from({length:n},(_,r)=>Array.from({length:32},(_,j)=>4*Math.sqrt(2/n)*Math.cos(Math.PI/n*(r+.5)*j)/(j?1:Math.sqrt(2))));
  const v=P.map((row,i)=>Number(i===c)-row.reduce((s,x,j)=>s+x*P[c][j]/16,0));
  const old=Math.max(...P[c].map((_,j)=>Math.abs(v.reduce((s,x,i)=>s+x*P[i][j],0))));
  const deltaCarrier=2e-4*254.9*v[c];
  assert(old<1e-11&&deltaCarrier>.047,'projection-only negative control');
  const rho=t=>Math.exp(-.5*t)*(1+.1875*t);
  const gain=[.05,.05+.95/(1+Math.exp(-10))].map(dt=>({dt,rho:rho(dt),maxGain:1/(1-rho(dt))}));
  return {projectionFrequency:count,worstGateSum:Math.max(...measured),total,delta,norm,bit,ratio,drive,
    coldProjectionCounter:{old,deltaCarrier},gain};
}
const result={pft:pft(),continuous:continuous(),stream:stream(),masks:masks(),dataMasks:dataMasks(),positions:positions()};
console.log(JSON.stringify(result,null,2));
