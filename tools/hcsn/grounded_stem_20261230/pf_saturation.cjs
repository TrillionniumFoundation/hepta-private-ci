'use strict';
const assert=require('node:assert/strict').ok;
const crypto=require('node:crypto');
const hash=s=>crypto.createHash('sha256').update(s,'utf8').digest();
const fixed={fast:'b2e5bdf69d22b41e42096befbd30e651df3a7a994190ab19d62104f39ba90c25',
             slow:'6129d400e269cbb75e6289c7be4d20db1777003d4fe2cf886b71164d842d49f6'};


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
const designs=obs=>{
  const a=fast.evolve(obs),b=slow.evolve(obs);
  return [a[0].concat(b[0]),a[1].concat(b[1])];
}
const scenes=[
  ['static',64,.65,0,[]],['markov',64,.8,.125,[]],['forced',64,.8,0,[48]],
  ['long',128,.6,0,[]],['high',64,.8,.25,[]],['double',96,.8,0,[32,80]]
];


// Closed second moments on a single clock, with latent sign as a two-state index.
function moments(clock,[,n,p,h,changes],ewma=false){
  const size=5,q=clock.k[1],initial=ewma?[0,0,0,0,1]:[.5,.5,.5,.5,1];
  const vec=f=>Array.from({length:size},(_,i)=>f(i)),matrix=f=>vec(i=>vec(j=>f(i,j)));
  const zero=()=>matrix(()=>0),signs=[-1,1];
  let state=[zero(),matrix((i,j)=>initial[i]*initial[j])];
  const operators=signs.map(x=>{
    const a=clock.k[x+1],b=clock.k[1-x],M=zero();
    M[0][0]=a.D;M[4][4]=1;
    if(ewma)M[0][4]=(1-a.D)*x;
    else{
      M[0][1]=a.g;M[0][4]=a.t;M[1][1]=a.A;M[1][4]=a.s;
      M[2][2]=b.D;M[2][3]=b.g;M[2][4]=b.t;M[3][3]=b.A;M[3][4]=b.s;
    }
    return M;
  });
  const dot=(x,y)=>x.reduce((a,b,i)=>a+b*y[i],0);
  for(let t=0;t<n;t++){
    const rate=changes.includes(t)?1:t===0?0:h;
    state=[0,1].map(k=>{
      const mixed=matrix((i,j)=>(1-rate)*state[k][i][j]+rate*state[1-k][i][j]);
      const dst=zero();
      for(const [s,M] of operators.entries()){
        const c=s===k?p:1-p;
        const mid=matrix((i,j)=>dot(M[i],mixed[j]));
        for(let i=0;i<size;i++)for(let j=0;j<size;j++)dst[i][j]+=c*dot(mid[i],M[j]);
      }
      return dst;
    });
  }
  const r=ewma?[1,0,0,0,0]:[q.D,q.g,-q.D,-q.g,0].map(x=>x/clock.scales[0][0]);
  const alignment=dot(r,state[1][4])-dot(r,state[0][4]);
  const power=state.reduce((m,M)=>m+dot(r,M.map(x=>dot(x,r))),0);
  assert(Math.abs(state[0][4][4]+state[1][4][4]-1)<1e-12);
  return {alignment,power,lower:alignment>0?alignment**2/power:0};
}
function analytic(){
  return Object.fromEntries(scenes.map(scene=>[scene[0],Object.fromEntries(kinds.flatMap((name,i)=>
    [fast,slow].map((c,k)=>[name+(k?'_slow':'_fast'),moments(c,scene,!!i)])))]));
}
function processOracle(xs,i){
  const [,n,p,h,changes]=scenes[i];
  if(!h){
    let count=0;
    for(let t=0;t<n;t++)count=(changes.includes(t)?-count:count)+xs[t];
    return count;
  }
  let a=.5,b=.5;
  for(const x of xs){
    const c=(a*(1-h)+b*h)*(x>0?p:1-p);
    b=(b*(1-h)+a*h)*(x<0?p:1-p);
    a=c;
  }
  return (a-b)/(a+b);
}
function eValue(hist,tau){
  const logs=[];
  for(let k=1;k<=8;k++)logs.push(hist.reduce((a,n,j)=>a+n*Math.log1p(2**(-k)*(j/2-1-tau)),0));
  const m=Math.max(...logs);
  const logE=m+Math.log(logs.reduce((s,x)=>s+Math.exp(x-m),0)/8);
  return {logE,rejectAt120:logE>=Math.log(120)};
}
function marginPanel(){
  return {min:Infinity,max:0,absSum:0,small:0,changed:0,far:0,drift:0};
}
function checkScores(panel,output,o){
  const f=output[o+4],s=output[o+5],q=output[o],idx=o?1:0;
  const [F,,S]=scale[idx],A=f/F,B=s/S;
  const ideal=(A+32*B*B*(A+B))/512;
  const field=bank[kinds[idx]].saturation;
  const c=field.w[1];
  const [a,b,d]=[0,11,20].map(j=>2*c[j]);
  const crossing=d*Math.abs(s)**3/(a+b*s*s);
  const raw=Math.abs(q),oldFlip=(q>0)!==(f>0);
  assert(Math.max(Math.abs(f),Math.abs(s))<=1);
  const residual=Math.abs(ideal-q);
  assert(residual<=field.coefficient_bound+1e-12);
  panel.min=Math.min(panel.min,raw);panel.max=Math.max(panel.max,raw);panel.absSum+=raw;
  panel.small+=Number(raw<=1e-6);
  panel.changed+=Number((ideal>0)!==(q>0));panel.drift=Math.max(panel.drift,residual);
  panel.far+=Number(raw>1e-12);
  if(oldFlip)assert(f*s<=0&&Math.abs(f)<=crossing+1e-10);
}


const triples=[];
for(let i=0;i<4;i++)for(let j=i;j<4;j++)for(let k=j;k<4;k++)triples.push([i,j,k]);
function features(u){
  return u.concat(triples.map(([i,j,k])=>u[i]*u[j]*u[k]));
}
const kinds=['hcsn','ewma'];
const ordered=['saturation','linear','sum','cubic'];
const arms=[...ordered,'fast','slow','erase_slow','erase_fast','clear'];
function fields(){
  const out={};
  for(let i=0;i<2;i++){
    const [F,,S]=scale[i],prior=i?1:fast.prior;
    const materialize=(a,b,c,d)=>{
      const r=Array(24).fill(0);
      r[0]=a/F;r[2]=b/S;
      r[4+triples.findIndex(t=>t.join()==='0,2,2')]=c/(F*S*S);
      r[4+triples.findIndex(t=>t.join()==='2,2,2')]=d/(S*S*S);
      const s=r.map(x=>Math.fround(x/1024)),w=[s.map(x=>-x),s];
      const coefficient_bound=r.reduce((z,x,j)=>z+Math.abs(x/512-2*s[j]),0);
      const norm=t=>Math.sqrt(t.reduce((a,b,k)=>a+2*(b-(k===0?Math.fround(.5/prior):0))**2,0));
      const storedNorm=norm(s),requestNorm=norm(r.map(x=>x/1024));
      assert(coefficient_bound<=.001&&Math.max(storedNorm,requestNorm)<=12);
      return {w,storedNorm,requestNorm,coefficient_bound};
    };
    out[kinds[i]]={scale:[F,S],saturation:materialize(1,0,32,32),
                    linear:materialize(1,.5,0,0),sum:materialize(1,1,0,0),cubic:materialize(1,0,0,12)};
  }
  return out;
}
const bank=JSON.parse(JSON.stringify(fields()));
function score(w,h){
  let negative=0,positive=0;
  for(let j=0;j<24;j++){negative+=w[0][j]*h[j];positive+=w[1][j]*h[j]}
  return positive-negative;
}
function variants(u,field){
  const h=features(u),w=field.saturation.w;
  return [score(w,h),...ordered.slice(1).map(key=>score(field[key].w,h)),
          u[0],u[2],score(w,features([u[0],u[1],0,0])),
          score(w,features([0,0,u[2],u[3]])),score(w,features([0,0,0,0]))];
}
// Equivalent 12-component unknown process mixture in probability space.
// Short horizon, at most 128 factors, so all representable under this protocol.
const bankP=[.6,.75,.9],bankH=[0,.02,.1,.3];
function unknown(xs){
  let total=0,mass=0;
  for(const p of bankP)for(const h of bankH){
    let a=.5,b=.5;
    for(const x of xs){
      const na=(a*(1-h)+b*h)*(x>0?p:1-p);
      b=(b*(1-h)+a*h)*(x<0?p:1-p);
      a=na;
    }
    total+=a-b;mass+=a+b;
  }
  return total/mass;
}
const names=kinds.flatMap(k=>arms.map(a=>k+'_'+a)).concat(['clock','bayes','last','majority','zero','oracle']);
function classify(xs,i){
  const a=fast.evolve(xs,true),b=slow.evolve(xs,true);
  const u=a[0].concat(b[0]),v=a[1].concat(b[1]);
  const gate=(a[2]*u[0]+b[2]*u[2])*6*Math.fround(1/3)/(a[2]+b[2]+.5**xs.length);
  return variants(u,bank.hcsn).concat(variants(v,bank.ewma),[gate,unknown(xs),xs.at(-1),
                                                  xs.reduce((a,b)=>a+b,0),0,processOracle(xs,i)]);
}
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
  const [,n,p,h,switches]=scenes[i];
  const next=random('pf-saturation-v1/'+namespace+'/'+i+'/'+j);
  const flips=Array.from({length:n},next);
  const x=[];let y=1;
  for(let t=0;t<n;t++){
    if(switches.includes(t)||(t>0&&flips[t]<h))y=-y;
    x.push(next()<p?y:-y);
  }
  return {x,y};
}
function scene(namespace,i,N){
  const records=names.map(()=>({correct:0,loss:0,repair:0,flips:0,minimum:Infinity,squares:0,hist:[0,0,0,0,0]}));
  const reference=names.map(n=>n.startsWith('ewma_')?arms.length+4:4);
  const comparison={plus:0,minus:0,equal:0};
  let oddPeak=0,pairPeak=0;
  const margin=kinds.map(marginPanel);
  for(let j=0;j<N;j++){
    const {x,y}=episode(namespace,i,j);
    const a=classify(x,i),b=classify(x.map(t=>-t),i);
    for(let s=0;s<2;s++){checkScores(margin[s],a,s*arms.length);checkScores(margin[s],b,s*arms.length)}
    assert(a.length===names.length&&b.length===a.length);
    const pair=a.map((s,k)=>Number((s>0?1:-1)===y)+Number((b[k]>0?1:-1)===-y));
    if(pair[0]>pair[arms.length])comparison.plus++;
    else if(pair[0]<pair[arms.length])comparison.minus++;
    else comparison.equal++;
    for(let k=0;k<a.length;k++){
      const r=records[k],z=reference[k],delta=(pair[k]-pair[z])/2;
      r.correct+=pair[k];r.squares+=delta**2;r.hist[2+2*delta]++;
      r.minimum=Math.min(r.minimum,Math.abs(a[k]),Math.abs(b[k]));
      if(k!==names.indexOf('bayes'))oddPeak=Math.max(oddPeak,Math.abs(a[k]+b[k]));
      else pairPeak=Math.max(pairPeak,Math.abs(a[k]+b[k]));
      for(let side=0;side<2;side++){
        const w=side?b:a,truth=(side?-y:y)>0;
        if((w[k]>0)!==(w[z]>0)){
          r.flips++;
          if((w[k]>0)===truth)r.repair++;else r.loss++;
        }
      }
    }
  }
  assert(oddPeak<1e-12&&pairPeak<1e-12);
  const scores={};
  records.forEach((r,k)=>{
    const diff=(r.repair-r.loss)/(2*N);
    assert(r.correct-records[reference[k]].correct===r.repair-r.loss);
    const se=Math.sqrt(Math.max(0,r.squares/N-diff*diff)/(N-1));
    scores[names[k]]={...r,accuracy:r.correct/(2*N),diff,se,...eValue(r.hist,(i===0||i===3)?.05:-.02)};
  });
  assert(scores.hcsn_clear.correct===N&&scores.ewma_clear.correct===N);
  return {name:scenes[i][0],N,comparison,oddPeak,pairPeak,margin,scores};
}
function evaluate(namespace,N){
  const results=scenes.map((_,i)=>scene(namespace,i,N));
  const pass=Object.fromEntries(names.map(key=>[key,results.every((r,i)=>{
    const v=r.scores[key],required=i===0||i===3?5:-2;
    return 100*(v.repair-v.loss)>=required*2*N;
  })]));
  return {namespace,N,primary:pass.hcsn_saturation,pass,results};
}


function selfCheck(){
  let cells=0,peak=0;
  for(const spec of [['small',4,.65,0,[]],['small',4,.8,.25,[]],['small',4,.8,0,[1,3]]]){
    const [,n,p,h,forced]=spec;
    for(const clock of [fast,slow])for(let i=0;i<2;i++){
      let a=0,b=0;
      for(let m=0;m<1<<(2*n-1);m++){
        let y=1,w=1;const x=[];
        for(let t=0;t<n;t++){
          if(t){
            const q=forced.includes(t)?1:h,toggle=!!(m&(1<<(n+t-1)));
            if(toggle)y=-y;
            w*=toggle?q:1-q;
          }
          const match=!!(m&(1<<t));x.push(match?y:-y);w*=match?p:1-p;
        }
        const s=clock.evolve(x)[i][0]/clock.scales[i][0];
        a+=w*s*y;b+=w*s*s;cells++;
      }
      const theory=moments(clock,spec,!!i);
      peak=Math.max(peak,Math.abs(a-theory.alignment),Math.abs(b-theory.power));
    }
  }
  assert(peak<1e-12);
  const angles=Array.from({length:11},(_,i)=>i/5-1);
  for(const f of angles)for(const s of angles)for(const i of [0,1]){
    const q=bank[kinds[i]],out=variants([f,0,s,0],q);
    checkScores(marginPanel(),i?Array(arms.length).fill(0).concat(out):out,i*arms.length);
  }
  return {cells,peak};
}
function shortChecks(){
  const s=selfCheck();
  const v=evaluate('DEVELOPMENT',8);
  const draw=random('test');
  return {bank,scenes,analytic:analytic(),s,prng:Array.from({length:6},()=>draw()*4294967296),
       testPairs:v.results.map(r=>r.scores.hcsn_saturation.correct)};
}
function replay(namespace){
  assert(/^[0-9a-f]{40}$/.test(namespace));
  const slice=evaluate(namespace,8),report=evaluate(namespace,8192);
  return {namespace,fixed,bank,scenes,analytic:analytic(),slice,report};
}

function devset(n,seed,all=scenes.slice(0,3)){
  let a=seed;
  const rng=()=>{a^=a<<13;a^=a>>>17;a^=a<<5;return (a>>>0)/4294967296};
  return all.map(([name,N,p,h,switches])=>{
    const rows=[];
    for(let i=0;i<n;i++){
      let y=1,obs=[];
      for(let t=0;t<N;t++){
        if(switches.includes(t)||t&&rng()<h)y=-y;
        obs.push(rng()<p?y:-y);
      }
      const d=designs(obs);
      rows.push(d.map((v,j)=>v.map((x,k)=>y*x/scale[j][k])));
    }
    return rows;
  });
}
function survey(data,opts,cross=false){
  return opts.map(([a,b,c,d=0,e=0,g=0])=>{
    const tests=data.map(rows=>{
      const diff=[0,0],prior=[0,0];
      for(const r of rows)for(let k=0;k<2;k++){
        const [f,u,s,t]=r[k];
        const score=f+a*(u-f)+b*s**3+c*s+d*f**3+e*(t-s)+g*(cross?f*s*s:(s-t)**2*s);
        diff[k]+=Number(score>0)-Number(f>0);prior[k]+=Number(f>0);
      }
      return diff.map(v=>+(100*v/rows.length).toFixed(3))
    });
    return [[a,b,c,d,e,g],tests.map(x=>x[0]),tests.map(x=>x[1])];
  });
}

function development(){
  const extras=[['d',104,.61,0,[]],['e',56,.24+.55,.22,[]],['f',92,.78,0,[36,78]]];
  const menus=[[[0,4,0],[0,12,0],[0,6,-0.25],[2,8,0],[3,8,0],[4,8,0]],[[0,12,0],[0,4,0],[-2,15,0],[-4,15,0],[-6,15,0],[-8,15,0],[-4,20,-0.25],[-4,6,0.5],[-3,0,0.5],[-8,15,0.5]],[[0,12,0,0,-4],[0,12,0,0,-8],[0,12,0,0,-16],[0,12,0,0,-24],[0,12,0,0,4],[0,12,0,0,8],[0,12,0,0,-4,-512],[0,12,0,0,-8,-1024],[-2,12,0,0,-8],[-4,12,0,0,-8]],[[0,0,0.5],[0,0,1],[0,4,0.25],[0,4,0.5],[0,5,0.5],[0,8,0.25],[0,8,0.5],[0,4,0.75],[0,4,0.5,1],[0,8,0.25,-0.5],[0,12,0,2],[0,0,0.65,-0.5]],[[0,8,0.25,0,0,4],[0,16,0.25,0,0,12],[0,24,0.125,0,0,24],[0,64,0,0,0,64],[0,32,0,0,0,32],[0,12,0.25,0,0,8],[0,16,0,0,0,8],[0,12,0.125,0,0,4],[0,8,0.375,0,0,8]]];
  const first=devset(16000,0x735aa071),more=devset(8192,0x4d1b05a1,scenes.slice(0,3).concat(extras));
  return menus.map((m,i)=>survey(i?more:first,m,i===4));
}

function main(argv){
  assert(argv.length===3||argv.length===4);
  if(argv[2]==='--check')return shortChecks();
  if(argv[2]==='--development')return development();
  assert(argv[2]==='--run'&&argv.length===4);
  return replay(argv[3]);
}
console.log(JSON.stringify(main(process.argv),null,2));
