#!/usr/bin/env node
'use strict';
const {join}=require('node:path');
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
function source(name,digest) {
  const s=readFileSync(join(__dirname,name),'utf8');
  if(createHash('sha256').update(s).digest('hex')!==digest)throw Error('source digest '+name);
  return s.slice(s.indexOf('\n'));
}
const original=source('route_order.cjs','d4c60b05dab05b51abb528655ec64ff8605a7480ac651d58158dd47d8c100107');
const {pinned,loadInputs,check,add,triples,posterior,coeff,primitives,staticBelief,count}=
  Function('require','module','__dirname',original+
    '\nreturn Object.freeze({pinned,loadInputs,check,add,triples,posterior,coeff,primitives,staticBelief,count});'
  )(require,Object.freeze({}),__dirname);

const TASK={S:[5,0],M:[6,1],F:[6,4],L:[6,0],A:[7,7]};
const STREAMS=['SMFLAS','SALFMS'];
const METHODS=['last','position','one_pole','hcsn_prior','unknown_bank',
               'hcsn_bank40','ewma_bank40','hcsn_count28','ewma_count28'];
const MODES=['true','noise','one','three','seven'];
const R=1n<<24n; // common denominator for proxy correlations
function tails(task) {
  const [p,h]=TASK[task].map(BigInt);
  const r=(Number(p)-4)/4, q=(4-Number(h))/4, tau=r*r*q;
  const predicted=[1,0,r*q,r*q*tau,r*q*(3*tau-tau**3)/2].map(x=>BigInt(x*Number(R)));
  // Sum all 128 possible tails given terminal +. By symmetry E[proxy*y] is identical for -.
  const sums=[0n,0n,0n];
  for(let t=0;t<128;t++) {
    const x=Array.from({length:7},(_,j)=>t&(1<<j)?1n:-1n);
    let a=1n,b=0n;
    for(let z of x) {
      [a,b]=[(8n-h)*a+h*b,h*a+(8n-h)*b];
      a*=z>0?p:8n-p;
      b*=z<0?p:8n-p;
    }
    const majority=x[1]*x[2]+x[3]*x[4]+x[5]*x[6]>0n?1n:-1n;
    for(const [j,v] of [x[0],x[0]*x[1]*x[2],x[0]*majority].entries())sums[j]+=v*(a+b);
  }
  check(sums.every((s,j)=>s*R===predicted[j+2]*(1n<<42n)),'tail correlation');
  return predicted;
}
function scores(xs,prior,bank,counts) {
  const obs=Array.from(xs,c=>c==='+'?1:-1), n=obs.length;
  const u=primitives(xs), m=posterior(xs), k=staticBelief(count(xs));
  const db=coeff[0][1].db;
  let single=0;
  for(const x of obs) single=db*single+x;
  check((single>0)===(u.ewma[0]>0),'one pole');
  const result={majority:count(xs),last:obs[n-1],
    position:obs.reduce((v,x,i)=>v+x*3**(n-i-1)*4**i,0),
    one_pole:single,hcsn_prior:u.hcsn[0]*prior.hcsn[0],unknown_bank:m};
  for(const rep of ['hcsn','ewma']){
    const a=u[rep], h=[...a,...triples(4,3).map(([i,j,z])=>a[i]*a[j]*a[z])];
    for(const [name,mask,v,weights] of [
      ['bank40',65535,m,bank.probes[rep].bank40.positive_f32],
      ['count28',4107,k,counts.shared.accepted.find(t=>t.rep===rep).positive_f32]]) {
      const values=[...a,v],row=[...h,...add.filter((_,j)=>mask&(1<<j))
         .map(t=>t.reduce((w,i)=>w*values[i],1))];
      result[rep+'_'+name]=weights.reduce((s,[i,w])=>s+row[i]*w,0)*2;
    }
  }
  return result;
}
function joint(xs,task) {
  const [p,h]=TASK[task].map(BigInt);
  let a=1n,b=1n;
  for(let i=0;i<xs.length;i++){
    if(i>0) {
      const t=task==='L'&&i===xs.length-1?8n:h;
      [a,b]=[(8n-t)*a+t*b,t*a+(8n-t)*b];
    }
    a*=xs[i]==='+'?p:8n-p;
    b*=xs[i]==='-'?p:8n-p;
  }
  return [a,b];
}
function stats(n,prior,bank,counts) {
  const D=1n<<BigInt(6*n-2), result={};
  for(const task of Object.keys(TASK)) result[task]={mass:0n,majority:0n,
    experts: Object.fromEntries(METHODS.map(k=>[k,[0n,0n]])),rho:tails(task)};
  for(let j=0;j<(1<<n);j++) {
    const xs=j.toString(2).padStart(n,'0').replaceAll('0','-').replaceAll('1','+');
    const z=scores(xs,prior,bank,counts), c=z.majority>0;
    for(const task of Object.keys(TASK)) {
      const r=result[task], [a,b]=joint(xs,task);
      r.mass+=a+b;
      r.majority+=c?a:b;
      for(const k of METHODS) if(c!==(z[k]>0)) {
        r.experts[k][0]+=c?a:b;
        r.experts[k][1]+=c?b:a;
      }
    }
  }
  for(const r of Object.values(result)) check(r.mass===D,'panel mass');
  return result;
}

function fixed(r,k) {
  const [a,b]=r.experts[k];
  return r.majority-a+b;
}
function params(r,k,i) {
  const [a,b]=r.experts[k];
  const C=r.majority, B=fixed(r,k), D=r.mass;
  const up=(a+b)*R+(a-b)*r.rho[i], down=(a+b)*R-(a-b)*r.rho[i];
  const den=2n*R*D;
  check(up>=0n && down>=0n && up+down<=den);
  return {C,B,D,up,down,den};
}
function stationary(r,k,i) {
  const {C,B,D,up,down}=params(r,k,i);
  if(!up&&!down) return [C,D];
  let total=0n,correct=0n;
  for(let j=0n;j<7n;j++) {
    const v=up**j*down**(6n-j);
    total+=v;
    correct+=v*(j>=3n?C:B);
  }
  return [correct,total*D];
}
const unit=1000000000n;
function ratio(n,d) {return Number(n*unit/d-(n<0n&&n*unit%d!==0n?1n:0n))}
function flow(all,seq,k,i) {
  const states=[0n,0n,0n,1n,0n,0n,0n], slices=[];
  let denState=1n, total=0n, oracle=0n, baseC=0n, baseB=0n, denom=0n;
  for(const task of seq) {
    const {C,B,D,up,down,den}=params(all[task],k,i);
    baseC+=C; baseB+=B; oracle+=C>B?C:B;
    let first=0n,last=0n,block=0n;
    for(let t=0;t<32;t++) {
      const chooseC=states[3]+states[4]+states[5]+states[6];
      const sum=chooseC*C+(denState-chooseC)*B;
      denom=denState*D;
      total=total*den+sum;
      block=block*den+sum;
      if(t<8)first=first*den+sum;
      if(t===7)slices.push(ratio(first,denom*8n));
      if(t>=24)last=last*den+sum;
      const next=states.map((v,j)=>v*(den-up-down)+
        (j?states[j-1]*up:states[0]*down)+(j<6?states[j+1]*down:states[6]*up));
      states.splice(0,7,...next);
      denState*=den;
    }
    check(states.reduce((s,x)=>s+x,0n)===denState,'gate mass');
    slices.push(ratio(last,denom*8n),ratio(block,denom*32n));
  }
  const mass=all.S.mass;
  const d=denom*BigInt(seq.length*32);
  const scale=d/(mass*BigInt(seq.length));
  const baseline=baseC>baseB?baseC:baseB;
  check(total<=scale*oracle,'oracle');
  return {n:total,d,record:[ratio(total,d),ratio(total-baseline*scale,d),ratio(oracle*scale-total,d),...slices]};
}
function dominance(vectors) {
  const result={};
  for(const [x,v] of Object.entries(vectors)) {
    const strict=[],weak=[];
    for(const [y,u] of Object.entries(vectors)) if(x!==y) {
      const delta=v.map(([a,b],i)=>a*u[i][1]-b*u[i][0]);
      if(delta.every(t=>t>0n))strict.push(y);
      else if(delta.every(t=>t>=0n)&&delta.some(t=>t>0n))weak.push(y);
    }
    result[x]={strict,weak};
  }
  return result;
}

function experiment(prior,bank,counts) {
  const frozen={}, adaptive={}, results={};
  const keep=(vectors,key,v)=>{(vectors[key]??=[]).push(v)};
  let strict=0,tied=0;
  for(const n of [9,13]){
    const all=stats(n,prior,bank,counts);
    const per={},streams={};
    for(const [task,r] of Object.entries(all)){
      const D=r.mass;
      const p={mass:String(D),majority:String(r.majority),rho_e24:r.rho.map(Number),experts:{}};
      keep(frozen,'majority',[r.majority,D]);
      for(const k of METHODS){
        const exact=MODES.map((_,i)=>stationary(r,k,i));
        const [a,b]=r.experts[k];
        const diff=exact[4][0]*exact[3][1]-exact[3][0]*exact[4][1];
        if(a!==b&&task!=='F') {check(diff>0n,'stationary strict');strict++}
        else {check(diff===0n,'stationary tie');tied++}
        keep(frozen,k,[fixed(r,k),D]);
        p.experts[k]={C_only:String(a),B_only:String(b),fixed_e9:ratio(fixed(r,k),D),
                      stationary_e9:exact.map(([u,v])=>ratio(u,v))};
      }
      per[task]=p;
    }
    for(const seq of STREAMS) {
      const panel={};
      for(const k of ['majority',...METHODS]) {
        const mass=Array.from(seq).reduce((s,t)=>s+(k==='majority'?all[t].majority:fixed(all[t],k)),0n);
        keep(adaptive,'fixed/'+k,[mass,all.S.mass*6n]);
      }
      for(const k of METHODS) for(let i=0;i<MODES.length;i++) {
        const record=flow(all,seq,k,i),key=MODES[i]+'/'+k;
        panel[key]=record.record;
        if(i>0)keep(adaptive,key,[record.n,record.d]);
      }
      streams[seq]=panel;
    }
    results[n]={families:per,streams};
  }
  return {schema:'hepta.r3.stream.v1',protocol:'271f0e05ce983803ea09a35b24977e3b3582871c',
    modes:MODES,strict_stationary:strict,tied_stationary:tied,results,
    fixed_dominance:dominance(frozen),flow_dominance:dominance(adaptive)};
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
  const report=experiment(prior,bank,countFields);
  process.stdout.write(JSON.stringify(report)+'\n');
}
