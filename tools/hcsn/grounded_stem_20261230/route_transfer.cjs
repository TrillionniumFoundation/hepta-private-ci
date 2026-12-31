#!/usr/bin/env node
'use strict';
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
const {join}=require('node:path');
function script(name,expected) {
  const text=readFileSync(join(__dirname,name),'utf8');
  if(createHash('sha256').update(text).digest('hex')!==expected)throw Error('source digest '+name);
  return text.slice(text.indexOf('\n'));
}
const base=script('route_order.cjs','d4c60b05dab05b51abb528655ec64ff8605a7480ac651d58158dd47d8c100107');
const joint=script('route_joint.cjs','93f63a95556ad8039dfed13e6c7033a5465dea651dcbc3781a5e2954ce5f6b36');
const {pinned,loadInputs,primitives,triples,posterior,check}=Function('require','module','__dirname',
  base+'\nreturn {pinned,loadInputs,primitives,triples,posterior,check};')(require,Object.freeze({}),__dirname);
const masses=Function('require','module','__dirname',joint+'\nreturn masses;')(require,Object.freeze({}),__dirname);

const MODELS={constant:[14n,0n],drift:[16n,4n],anti:[12n,16n],weak:[11n,1n],
              middle:[14n,0n],late3:[17n,0n]};
const original=['prior','base48','no_post','no_base','three_only','uniform_models'];
const cubic=triples(4,3), reps=['hcsn','ewma'];
function ground(xs,name) {
  const [p,h]=MODELS[name];
  let a=1n,b=1n;
  for(let i=0;i<xs.length;i++) {
    if(i>0) {
      const flip=name==='middle'&&i===xs.length/2||name==='late3'&&i===xs.length-3;
      const t=flip?20n:h;
      [a,b]=[(20n-t)*a+t*b,t*a+(20n-t)*b];
    }
    a*=xs[i]==='+'?p:20n-p;
    b*=xs[i]==='-'?p:20n-p;
  }
  return [a,b];
}
function predict(xs,prior,stored,matched) {
  const n=xs.length,x=Array.from(xs,c=>c==='+'?1:-1);
  const values={last:x[n-1],majority:x.reduce((a,b)=>a+b,0),
    position:x.reduce((s,v,j)=>s+v*3**(n-1-j)*4**j,0),
    unknown_bank:posterior(xs)};
  const raw=primitives(xs),q=masses(xs);
  const retained=q.map((v,j)=>[0,2,7].includes(j>>1)?v:0);
  const mass=retained.reduce((s,v)=>s+v,0);
  const three=retained.map(v=>v/mass),uniform=q.map((v,j)=>v/(12*(v+q[j^1])));
  for(const rep of reps) {
    const u=raw[rep],h=[...u,...cubic.map(([i,j,k])=>u[i]*u[j]*u[k])];
    const read=(field,mode)=> {
      let s=0;
      for(const [j,v] of field.positive_f32) {
        if(j<24) {if(mode!=='no_base')s+=v*h[j]}
        else if(mode!=='no_post') {
          const a=mode==='three_only'?three:mode==='uniform_models'?uniform:q;
          s+=v*a[j-24];
        }
      }
      return 2*s;
    };
    values[rep+'.prior']=u[0]*prior[rep][0];
    for(const key of original.slice(1))values[rep+'.'+key]=read(stored.probes[rep],key);
    for(const [key,pair] of Object.entries(matched.probes)) {
      check(pair[rep].in_budget&&pair[rep].passed===354);
      values[rep+'.'+key]=read(pair[rep],key);
    }
  }
  return values;
}
function run(prior,stored,matched) {
  const groups=[...original,...Object.keys(matched.probes)];
  const scoreKeys=['last','majority','position','unknown_bank',...reps.flatMap(r=>groups.map(k=>r+'.'+k))];
  const newCounts=()=>Object.fromEntries(scoreKeys.map(k=>[k,0n]));
  const totals={...newCounts(),oracle:0n};
  const near=Object.fromEntries(scoreKeys.map(k=>[k,0]));
  const summary=Object.fromEntries(groups.map(k=>[k,[0,0,0]]));
  const laws={};
  let sum=0n;
  const equalMass=2n*20n**31n;
  for(const n of [10,16]) {
    const D=2n*20n**BigInt(2*n-1),families={};
    for(const name of Object.keys(MODELS))families[name]={mass:0n,correct:{...newCounts(),oracle:0n},changed:{}};
    for(const r of Object.values(families))
      for(const k of scoreKeys)if(k.includes('.'))r.changed[k]=0n;
    for(let i=0;i<2**n;i++) {
      const xs=i.toString(2).padStart(n,'0').replaceAll('0','-').replaceAll('1','+');
      const scores=predict(xs,prior,stored,matched);
      const flipped=[];
      for(const key of scoreKeys) {
        const s=scores[key];
        check(Number.isFinite(s),'score');
        if(Math.abs(s)<=1e-12) near[key]++;
        if(key.includes('.')&&(s>0)!==(scores[key.split('.')[0]+'.prior']>0))flipped.push(key);
      }
      for(const [name,r] of Object.entries(families)) {
        const [a,b]=ground(xs,name);
        r.mass+=a+b;
        r.correct.oracle+=a>b?a:b;
        for(const key of scoreKeys)r.correct[key]+=scores[key]>0?a:b;
        for(const key of flipped)r.changed[key]+=a+b;
      }
    }
    for(const r of Object.values(families)) {
      check(r.mass===D,'law mass');
      for(const k of Object.keys(totals)) {
        check(r.correct[k]<=r.correct.oracle);
        totals[k]+=r.correct[k]*(equalMass/D);
      }
      for(const k of groups) {
        const diff=r.correct['hcsn.'+k]-r.correct['ewma.'+k];
        summary[k][diff>0n?0:diff<0n?1:2]++;
      }
      sum+=equalMass;
    }
    laws[n]=families;
  }
  return {schema:'hepta.r3.transfer.v1',protocol:'d5f5b91bf5faab2705c4bfe74a06e51411be529f',
    fields:'30705d970a377873558e9926d83e548f02b38472',sequences:66560,
    near_or_tied_at_1e_minus12:near,equal_weight:{mass:sum,correct:totals},wins_H_E_ties:summary,laws};
}

if(require.main===module) {
  const root=process.argv[2]||join(__dirname,'..');
  pinned(join(root,'evidence_cell_20261230/results/evidence_fast.npz'),
    '2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187');
  pinned(join(root,'evidence_cell_20261230/results/evidence_slow.npz'),
    '7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316');
  const stored=JSON.parse(pinned(join(__dirname,'route_joint.json'),
    'a52490d72f8604c8db96dc3b958248a0c82279d30fccba755007b1e8b27425bf').toString('utf8'));
  const matched=JSON.parse(pinned(join(__dirname,'route_match.json'),
    '1019735aaed43da248ffe362736d95402262608ff02a0ff0435be38a55326e74').toString('utf8'));
  const [,prior]=loadInputs(root);
  const out=run(prior,stored,matched);
  process.stdout.write(JSON.stringify(out,(_,v)=>typeof v==='bigint'?String(v):v)+'\n');
}
