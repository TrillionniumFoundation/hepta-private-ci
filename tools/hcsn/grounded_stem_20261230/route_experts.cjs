#!/usr/bin/env node
'use strict';
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
const {join}=require('node:path');
const sha=v=>createHash('sha256').update(v).digest('hex');
const src=readFileSync(join(__dirname,'route_stream.cjs'),'utf8');
if(sha(src)!=='1791a53b8c5e8f6a130bcf9c4c26819cd4d95910ba92fbc358180cb238bbc917')
  throw Error('route_stream.cjs digest');
const {pinned,loadInputs,check,scores,dominance}=
  Function('require','module','__dirname',src.slice(src.indexOf('\n'))+
    '\nreturn Object.freeze({pinned,loadInputs,check,scores,dominance});'
  )(require,Object.freeze({}),__dirname);
const benchNames=['last','one_pole','hcsn_prior','threshold','four','hcsn_gate','pole_gate','pair'];
const lexical=Object.fromEntries(benchNames.map(k=>[k,[]]));
const shuffled=Object.fromEntries(benchNames.map(k=>[k,[]]));
const occupancy={lexical:Array(7).fill(0),shuffled:Array(7).fill(0)};

const PROTOCOL='f21acac04807b551d2be26590e2dfc7b41f8ba7d';
const TASK={S:[11,0],P:[13,1],I:[11,8],L:[11,0],E:[13,0],A:[11,15],D:[13,0]};
const SEQ=['SPILEADS','SDAELIPS'];
const FIXED=['majority','last','position','one_pole','hcsn_prior','unknown_bank',
 'hcsn_bank40','ewma_bank40','hcsn_count28','ewma_count28','pair0','four0'];
const ONLINE=['pair','four','threshold','hcsn_gate','pole_gate'];
const ALL=[...FIXED,...ONLINE], POW=Array.from({length:15},(_,j)=>3**j);
const bits={maximum_state:0,maximum_intermediate:0,all_reduced_pair_matches:0};
function predict(xs,prior,bank,counts) {
  const z=scores(xs,prior,bank,counts), n=xs.length;
  let K=0,J=0;
  for(let symbol of xs) {
    const x=symbol==='+'?1:-1;
    K+=x;J=x-J;
    bits.maximum_state=Math.max(bits.maximum_state,Math.abs(K),Math.abs(J));
  }
  const x=z.last,T=2*x-K;
  const F=v=>POW[(n+v)/2]-POW[(n-v)/2];
  const s=F(K),l=F(T),a=F(J),i=2**n*x;
  const step=Math.sign(x*(K-x));
  z.pair0=s+l;z.four0=s+l+a+i;
  check(step!==0&&(z.pair0>0)===(x>0),'equal priors');
  const dynamic=Array.from({length:7},(_,j)=>{
    const d=j-3,p=POW[Math.max(d,0)]*s,q=POW[Math.max(-d,0)]*l;
    const pair=p+q,four=pair+a+i;
    const v=d>=2?K:d<=-2?T:null;
    const threshold=v??x;
    const reduced=v||x;
    check((pair>0)===(reduced>0),'no table identity');
    bits.all_reduced_pair_matches++;
    bits.maximum_intermediate=Math.max(bits.maximum_intermediate,
      ...[p,q,s,l,a,i,pair,pair+a,four,z.pair0,z.four0].map(Math.abs));
    return {pair,four,threshold,hcsn_gate:v??z.hcsn_prior,pole_gate:v??z.one_pole};
  });
  return {step,z,dynamic};
}
function likelihood(xs,t) {
  const [p,h]=TASK[t].map(BigInt),n=xs.length;
  let a=1n,b=1n;
  for(let j=0;j<n;j++) {
    if(j>0) {
      const flip=(t==='L'&&j===n-1)||(t==='E'&&j===n-2)||(t==='D'&&(j===n/2||j===n-2));
      const rate=flip?16n:h;
      [a,b]=[(16n-rate)*a+rate*b,(16n-rate)*b+rate*a];
    }
    a*=xs[j]==='+'?p:16n-p;
    b*=xs[j]==='-'?p:16n-p;
  }
  return [a,b];
}
function tabs(n,prior,bank,counts) {
  const all=Object.fromEntries(Object.keys(TASK).map(t=>[t,{D:0n,up:0n,
    fixed: Object.fromEntries(FIXED.map(k=>[k,0n])),
    online:Object.fromEntries(ONLINE.map(k=>[k,Array(7).fill(0n)]))}]));
  let d=0;
  const cases=[];
  for(let i=0;i<2**n;i++){
    const xs=i.toString(2).padStart(n,'0').replaceAll('0','-').replaceAll('1','+');
    const {step,z,dynamic}=predict(xs,prior,bank,counts);
    cases.push({step,z,dynamic});
    occupancy.lexical[d+3]++;
    for(const k of benchNames) lexical[k].push(Number((z[k]??dynamic[3+d][k])>0));
    d=Math.max(-3,Math.min(3,d+step));
    for(const t of Object.keys(TASK)) {
      const {fixed,online}=all[t], [a,b]=likelihood(xs,t);
      all[t].D+=a+b;
      if(step>0)all[t].up+=a+b;
      for(const k of FIXED)fixed[k]+=z[k]>0?a:b;
      for(const k of ONLINE)for(let j=0;j<7;j++)online[k][j]+=dynamic[j][k]>0?a:b;
    }
  }
  d=0;
  for(let i=0;i<cases.length;i++) {
    const {step,z,dynamic}=cases[(4051*i+157)%cases.length];
    occupancy.shuffled[d+3]++;
    for(const k of benchNames) shuffled[k].push(Number((z[k]??dynamic[3+d][k])>0));
    d=Math.max(-3,Math.min(3,d+step));
  }
  for(const r of Object.values(all))check(r.D===2n*16n**BigInt(2*n-1));
  return all;
}
const ppb=(u,v)=>Number(u*1000000000n/v);
function integrate(all,seq) {
  const v0=()=>Object.fromEntries(ALL.map(k=>[k,0n]));
  const total=v0(), blocks=[];
  let states=[0n,0n,0n,1n,0n,0n,0n],weight=1n;
  for(const t of seq) {
    const r=all[t], block=v0(), down=r.D-r.up;
    for(let j=0;j<24;j++){
      const sum={};
      for(const k of FIXED)sum[k]=weight*r.fixed[k];
      for(const k of ONLINE)sum[k]=states.reduce((s,q,i)=>s+q*r.online[k][i],0n);
      for(const k of ALL) {
        total[k]=total[k]*r.D+sum[k];
        block[k]=block[k]*r.D+sum[k];
      }
      states=states.map((_,i)=>(i?states[i-1]*r.up:states[0]*down)+
        (i===6?states[6]*r.up:states[i+1]*down));
      weight*=r.D;
    }
    check(states.reduce((s,t)=>s+t,0n)===weight);
    blocks.push(Object.fromEntries(ALL.map(k=>[k,ppb(block[k],weight*24n)])));
  }
  return {den:weight*192n,total,blocks};
}
function experts(prior,bank,counts) {
  const fixed={},flows={},results={};
  const keep=(vectors,key,v)=>{(vectors[key]??=[]).push(v)};
  for(const n of [8,14]) {
    const all=tabs(n,prior,bank,counts);
    const families={},streams={};
    for(const [t,r] of Object.entries(all)) {
      const p={mass:String(r.D),up:String(r.up),accuracy_e9:{}};
      for(const k of ALL) {
        const correct=r.fixed[k]??r.online[k][3];
        p.accuracy_e9[k]=ppb(correct,r.D);
        if(FIXED.includes(k))keep(fixed,k,[correct,r.D]);
      }
      families[t]=p;
    }
    for(const seq of SEQ) {
      const {den,total,blocks}=integrate(all,seq);
      streams[seq]={};
      for(const k of ALL) {
        keep(flows,k,[total[k],den]);
        streams[seq][k]=[ppb(total[k],den),...blocks.map(b=>b[k])];
      }
    }
    results[n]={families,streams};
  }
  check(bits.maximum_state<=127&&bits.maximum_intermediate<2**31);
  return {schema:'hepta.r3.experts.v1',protocol:PROTOCOL,bits,results,
    occupancy,shuffled_sha256:Object.fromEntries(benchNames.map(k=>[k,sha(Uint8Array.from(shuffled[k]))])),
    prediction_sha256:Object.fromEntries(benchNames.map(k=>[k,sha(Uint8Array.from(lexical[k]))])),
    fixed_dominance:dominance(fixed),flow_dominance:dominance(flows)};
}

if(require.main===module) {
  const root=process.argv[2]||join(__dirname,'..');
  pinned(join(root,'evidence_cell_20261230/results/evidence_fast.npz'),
    '2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187');
  pinned(join(root,'evidence_cell_20261230/results/evidence_slow.npz'),
    '7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316');
  const bank=JSON.parse(pinned(join(__dirname,'route_belief.json'),
    'e4bda66bf0508b812d2d6d76c353260956c95c5f8277b590a7b3ae6abbfa605a').toString('utf8'));
  const countFields=JSON.parse(pinned(join(__dirname,'route_count.json'),
    '9da2a8819951e1413db6ff4b2813417a3ec8b314265e26b56752644cee3377a6').toString('utf8'));
  const [,prior]=loadInputs(root);
  const report=experts(prior,bank,countFields);
  process.stdout.write(JSON.stringify(report)+'\n');
}
