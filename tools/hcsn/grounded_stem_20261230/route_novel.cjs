#!/usr/bin/env node
'use strict';
const {join}=require('node:path');
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
function frozen(name,digest) {
  const bytes=readFileSync(join(__dirname,name));
  if(createHash('sha256').update(bytes).digest('hex')!==digest)throw Error(name);
  return bytes.toString('utf8');
}
function modulePart(name,digest,keys) {
  const source=frozen(name,digest);
  return Function('require','module','__dirname',source.slice(source.indexOf('\n'))+
    '\nreturn Object.freeze({'+keys+'});')(require,Object.freeze({}),__dirname);
}
const {loadInputs,check,triples,posterior}=modulePart('route_belief.cjs',
  'd83d2f743b331c7205c7acc8b8fd1c86c4eea04c1d4316be3e2fb6436422428a',
  'loadInputs,check,triples,posterior');
const {primitives}=modulePart('route_order.cjs',
  'd4c60b05dab05b51abb528655ec64ff8605a7480ac651d58158dd47d8c100107','primitives');
const {masses}=modulePart('route_joint.cjs',
  '93f63a95556ad8039dfed13e6c7033a5465dea651dcbc3781a5e2954ce5f6b36','masses');
const field=JSON.parse(frozen('route_joint.json',
  'a52490d72f8604c8db96dc3b958248a0c82279d30fccba755007b1e8b27425bf'));
const sealed=JSON.parse(frozen('route_refit.json',
 '7f9c7df64ee3fd6986ef4771351d0fcec57cc34aef857c7a8d6af7cde612370b'));
const reps=['hcsn','ewma'],models={constant:[13n,0n],drift:[15n,5n],anti:[13n,15n],
  weak:[11n,2n],middle:[15n,0n],late2:[16n,0n]};
const cubes=triples(4,3),den=n=>2n*20n**BigInt(2*n-1),max=(x,y)=>x>y?x:y;
function weights(rep) {
  const group=sealed.probes[rep],which=sealed.selected;
  const candidates={base48:field.probes[rep],selected:group[which]};
  for(const v of group)if(v.in_budget)candidates['mask'+v.mask]=v;
  const active=Object.entries(candidates);
  for(const [,v] of active)check(v.passed===354&&v.in_budget,'training');
  return active.map(([k,v])=>[k,v.positive_f32]);
}
const fields=Object.fromEntries(reps.map(r=>[r,weights(r)]));
const names=r=>['last','majority','position','observer','prior',...fields[r].map(([k])=>k)];
function score(xs,priors) {
  const q=masses(xs),u=primitives(xs),out={};
  let sum=0,last=0,position=0;
  for(let i=0;i<xs.length;i++){
    last=xs[i]==='+'?1:-1;
    sum+=last;position=3*position+last*4**i;
  }
  const observer=posterior(xs);
  for(const rep of reps) {
    const v=u[rep],h=[...v,...cubes.map(([i,j,k])=>v[i]*v[j]*v[k]),...q];
    const t=out[rep]={last,majority:sum,position,observer,prior:priors[rep][0]*v[0]};
    for(const [name,w] of fields[rep])t[name]=2*w.reduce((s,[i,p])=>s+p*h[i],0);
  }
  return out;
}
function ground(xs,key) {
  const [p,h]=models[key];
  let a=1n,b=1n;
  for(let j=0;j<xs.length;j++) {
    if(j){
      const flip=key==='middle'&&j===Math.floor(xs.length/2)||key==='late2'&&j===xs.length-2;
      const v=flip?20n:h;
      [a,b]=[(20n-v)*a+v*b,v*a+(20n-v)*b];
    }
    a*=xs[j]==='+'?p:20n-p;
    b*=xs[j]==='-'?p:20n-p;
  }
  return [a,b];
}
function create(){
  return Object.fromEntries(reps.map(r=>[r,Object.fromEntries(names(r).map(k=>[k,
    {correct:0n,repair:0n,damage:0n,changedFull:0n}]))]));
}
function run(priors) {
  const combined=create(),panels=[];
  let oracle=0n,mixture=0n,total=0n;
  for(const n of [11,15]){
    const near=Object.fromEntries(reps.map(r=>[r,Object.fromEntries(names(r).map(k=>[k,0]))]));
    const groups=Object.fromEntries(Object.keys(models).map(k=>[k,
      {mass:0n,oracle:0n,mixture:0n,records:create()}]));
    for(let i=0;i<2**n;i++){
      const xs=i.toString(2).padStart(n,'0').replaceAll('0','-').replaceAll('1','+');
      const scores=score(xs,priors);
      const laws=Object.keys(models).map(key=>[key,...ground(xs,key)]);
      const mixed=laws.reduce((s,[_,a,b])=>s+a-b,0n)>0n;
      for(const rep of reps)for(const [k,s] of Object.entries(scores[rep])){
        check(Number.isFinite(s),'finite');
        if(Math.abs(s)<=1e-12)near[rep][k]++;
      }
      for(const [key,a,b] of laws){
        const g=groups[key];g.mass+=a+b;g.oracle+=max(a,b);g.mixture+=mixed?a:b;
        for(const rep of reps){
          const u=scores[rep],previous=u.prior>0,full=u.base48>0;
          for(const [k,v] of Object.entries(g.records[rep])){
            const positive=u[k]>0;
            v.correct+=positive?a:b;
            if(positive!==previous){v.repair+=positive?a:b;v.damage+=positive?b:a}
            if(positive!==full)v.changedFull+=a+b;
          }
        }
      }
    }
    for(const g of Object.values(groups)){
      check(g.mass===den(n),'mass');
      const f=den(15)/g.mass;
      oracle+=f*g.oracle;mixture+=f*g.mixture;total+=f*g.mass;
      for(const r of reps)for(const [name,t] of Object.entries(g.records[r])){
        check(t.correct<=g.oracle&&t.correct-g.records[r].prior.correct===t.repair-t.damage);
        for(const k of Object.keys(t))combined[r][name][k]+=t[k]*f;
      }
    }
    panels.push({n,near,groups});
  }
  check(total===12n*den(15));
  const wins={};
  for(const r of reps){
    const q=combined[r];
    for(const v of Object.values(q))check(v.correct<=mixture,'Bayes');
    wins[r]=q.selected.correct>q.prior.correct&&q.selected.correct>q.base48.correct;
  }
  return {schema:'hepta.hcsn.restricted-transfer.v1',protocol:sealed.protocol,
    fields:'48cedf39283cea00a67345460739727225bdeb64',selected:sealed.selected,
    histories:2**11+2**15,panels,total,oracle,mixture,combined,wins,passes:wins.hcsn&&wins.ewma};
}
if(require.main===module) {
  const [_,priors]=loadInputs(process.argv[2]||join(__dirname,'..'));
  process.stdout.write(JSON.stringify(run(priors),(_,v)=>typeof v==='bigint'?String(v):v)+'\n');
}
