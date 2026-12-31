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
const {loadInputs,check,triples,witness}=modulePart('route_belief.cjs',
  'd83d2f743b331c7205c7acc8b8fd1c86c4eea04c1d4316be3e2fb6436422428a',
  'loadInputs,check,triples,witness');
const {primitives}=modulePart('route_order.cjs',
  'd4c60b05dab05b51abb528655ec64ff8605a7480ac651d58158dd47d8c100107','primitives');
const {masses}=modulePart('route_joint.cjs',
  '93f63a95556ad8039dfed13e6c7033a5465dea651dcbc3781a5e2954ce5f6b36','masses');
const field=JSON.parse(frozen('route_joint.json',
  'a52490d72f8604c8db96dc3b958248a0c82279d30fccba755007b1e8b27425bf'));
const old=JSON.parse(frozen('route_transfer.json',
  'dd422acb24efd305eb7be2527ce222a63a52afc82e4adc48cc3a71ddd20542a9'));

const rates={constant:[14n,0n],drift:[16n,4n],anti:[12n,16n],
  weak:[11n,1n],middle:[14n,0n],late3:[17n,0n]};
const names=Object.keys(rates);
const max=(x,y)=>x>y?x:y;
const den=d=>d?2n*20n**BigInt(2*d-1):2n;
const sum=a=>a.reduce((x,y)=>x+y,0n);
function pair(a,b) {
  let x=a,y=b;
  while(y)[x,y]=[y,x%y];
  return (a/x)+'/'+(b/x);
}
function update(state,key,sign,n,d) {
  let [a,b,count]=state;
  const [p,h]=rates[key];
  const flip=key==='middle'&&d===n/2||key==='late3'&&d===n-3;
  if(d){
    const t=flip?20n:h;
    [a,b]=[(20n-t)*a+t*b,t*a+(20n-t)*b];
  }
  a*=sign>0?p:20n-p;b*=sign<0?p:20n-p;
  if(h===0n){
    count=(flip?-count:count)+sign;
    const pos=BigInt((d+1+count)/2),neg=BigInt((d+1-count)/2);
    const f=20n**BigInt(d);
    check(a===f*p**pos*(20n-p)**neg&&b===f*p**neg*(20n-p)**pos,'signed counter');
  }
  return [a,b,count];
}
// Both signs have strictly positive mass under every admissible row.
function quotient(n,keys) {
  const layers=Array.from({length:n+1},()=>new Map());
  const buckets=new Map();
  let mass=0n,bayes=0n,witness=null,collisions=0;
  function visit(xs,z,count){
    const d=xs.length;
    let id,signature;
    const a=sum(z.map(v=>v[0])),b=sum(z.map(v=>v[1]));
    if(d===n){
      mass+=a+b;bayes+=max(a,b);
      signature=pair(a,b);
      const key=count+xs.at(-1);
      let v=buckets.get(key);
      if(!v){
        v={a:0n,b:0n,first:{xs,a,b},conflict:false};
        buckets.set(key,v);
      }else if(v.first.a*b!==v.first.b*a){
        if(!v.conflict)collisions++;
        v.conflict=true;
        if(!witness&&(v.first.a-v.first.b)*(a-b)<0n)
          witness={key,one:v.first,two:{xs,a,b}};
      }
      v.a+=a;v.b+=b;
    }else{
      const step=s=>visit(xs+(s>0?'+':'-'),z.map((v,j)=>update(v,keys[j],s,n,d)),count+s);
      const [l,r]=[step(-1),step(1)];
      check(l.mass+r.mass===(a+b)*(d?400n:20n),'edge normalization');
      signature=pair(r.mass,l.mass)+','+l.id+','+r.id;
    }
    id=layers[d].get(signature);
    if(id===undefined){id=layers[d].size;layers[d].set(signature,id)}
    return {mass:a+b,id};
  }
  visit('',keys.map(()=>[1n,1n,0]),0);
  check(mass===BigInt(keys.length)*den(n),'total');
  const counts=layers.map(t=>t.size);
  if(keys.length===1&&rates[keys[0]][1]===0n)
    check(counts.every((t,d)=>t===d+1),'static quotient');
  return {mass,bayes,counts,coarseClasses:buckets.size,collisions,witness,
          coarseBayes:sum([...buckets.values()].map(t=>max(t.a,t.b)))};
}
function law(n) {
  const byFamily=Object.fromEntries(names.map(k=>[k,quotient(n,[k])]));
  const hidden=quotient(n,names),oracle=sum(names.map(k=>byFamily[k].bayes));
  for(const k of names)check(String(byFamily[k].bayes)===old.laws[n][k].correct.oracle,'oracle');
  check(oracle>=hidden.bayes&&hidden.bayes>=hidden.coarseBayes);
  return {n,byFamily,hidden,oracle};
}

const reps=['hcsn','ewma'],ids=[0,2,7],cubes=triples(4,3);
const enabled=(j,t)=>j<24||!!(t&(1<<ids.indexOf((j-24)>>1)));
function train(rows,priors,reach) {
  return Object.fromEntries(reps.map(rep=>{
    const P=reach.probes[rep],H=rows.map(r=>[...r.features[rep],...masses(r.observations)]);
    const price=[...P.rms,...field.posterior_rms],w=[...priors[rep],...Array(24).fill(0)];
    const variants=Array.from({length:8},(_,mask)=>{
      const W=Array(48).fill(0);
      for(const [j,v] of field.probes[rep].positive_f32)if(enabled(j,mask))W[j]=v;
      return witness(H,rows,P,W,w,price);
    });
    for(const k of ['passed','statics','moved','cost_upper_e12','gap_lower_e12'])
      check(variants[7][k]===field.probes[rep][k],'reproduce '+k);
    return [rep,variants];
  }));
}
function classify(xs,priors) {
  const q=masses(xs),raw=primitives(xs),out={};
  const restricted=q.map((v,j)=>ids.includes(j>>1)?v:0);
  const den=restricted.reduce((s,v)=>s+v,0);
  for(const r of reps) {
    const u=raw[r],h=[...u,...cubes.map(([a,b,c])=>u[a]*u[b]*u[c]),...q];
    const signs=Array(8).fill(0);
    let three=0;
    for(const [j,v] of field.probes[r].positive_f32){
      check(j<24||ids.includes((j-24)>>1));
      const value=v*h[j];
      for(let mask=0;mask<8;mask++)if(enabled(j,mask))signs[mask]+=value;
      three+=j<24?value:v*(restricted[j-24]/den);
    }
    out[r]={prior:priors[r][0]*u[0]>0,three:three>0,positive:signs.map(a=>a>0),
            min:Math.min(...signs.map(a=>Math.abs(2*a)))};
  }
  return out;
}
function blank() {
  return {prior:0n,three:0n,scores:Array.from({length:8},()=>({
    correct:0n,repair:0n,damage:0n,changedFull:0n
  }))};
}
function shapley(t) {
  const w=t.scores.map(u=>u.correct);
  const phi=ids.map((_,j)=>{
    const b=1<<j;
    let value=0n;
    for(let m=0;m<8;m++)if(!(b&m))
      value+=(m===0||m+b===7?2n:1n)*(w[m+b]-w[m]);
    return value;
  });
  check(sum(phi)===6n*(w[7]-w[0]),'Shapley');
  return phi;
}
function attribution(n,priors) {
  const groups=Object.fromEntries(names.map(key=>[key,
    Object.fromEntries(reps.map(r=>[r,blank()]))]));
  let min=Infinity;
  function visit(xs,z){
    const d=xs.length;
    if(d<n) {
      for(const s of [-1,1])visit(xs+(s>0?'+':'-'),z.map((v,i)=>update(v,names[i],s,n,d)));
      return;
    }
    const c=classify(xs,priors);
    for(const r of reps) {
      const {prior,three,positive}=c[r];
      min=Math.min(min,c[r].min);
      for(let j=0;j<names.length;j++) {
        const [a,b]=z[j],g=groups[names[j]][r];
        g.prior+=prior?a:b;
        g.three+=three?a:b;
        for(let mask=0;mask<8;mask++){
          const v=g.scores[mask],p=positive[mask];
          v.correct+=p?a:b;
          if(p!==prior){v.repair+=p?a:b;v.damage+=p?b:a}
          if(p!==positive[7])v.changedFull+=a+b;
        }
      }
    }
  }
  visit('',names.map(()=>[1n,1n,0]));
  for(const name of names)for(const r of reps){
    const g=groups[name][r],prior=old.laws[n][name].correct;
    for(const [key,v] of [['prior',g.prior],['three_only',g.three],['no_post',g.scores[0].correct],
        ['base48',g.scores[7].correct]])
      check(String(v)===prior[r+'.'+key],'archived '+key);
    for(const v of g.scores)
      check(v.correct-g.prior===v.repair-v.damage&&v.changedFull<=den(n),'identity');
    g.phi6=shapley(g);
  }
  return {n,mass:den(n),min,groups};
}
function combine(laws,panels){
  const d=12n*den(16),g=Object.fromEntries(reps.map(k=>[k,blank()]));
  const model={known:0n,hidden:0n,coarse:0n};
  for(let j=0;j<panels.length;j++){
    const a=panels[j],b=laws[j],f=den(16)/a.mass;
    model.known+=b.oracle*f;
    model.hidden+=b.hidden.bayes*f;
    model.coarse+=b.hidden.coarseBayes*f;
    for(const name of names)for(const r of reps){
      const value=a.groups[name][r],z=g[r];
      z.prior+=value.prior*f;z.three+=value.three*f;
      for(let i=0;i<8;i++)for(const k of Object.keys(z.scores[i]))z.scores[i][k]+=value.scores[i][k]*f;
    }
  }
  for(const r of reps){
    g[r].phi6=shapley(g[r]);
    for(const u of g[r].scores)check(u.correct<=model.hidden,'mixture upper bound');
  }
  return {mass:d,model,representations:g};
}
function example() {
  // Row-major order ++, +-, -+, --. Denominator two.
  const aligned=[1,0,0,1],opposed=[0,1,1,0];
  const view=([a,b,c,d])=>({positive1:a+b,positive2:a+c,same:a+d});
  check(view(aligned).positive1===view(opposed).positive1&&
    view(aligned).positive2===view(opposed).positive2&&view(aligned).same!==view(opposed).same);
  return {denominator:2,aligned,opposed,moments:[view(aligned),view(opposed)]};
}

function run(rows,priors,reach){
  const training=train(rows,priors,reach);
  const laws=[law(10),law(16)];
  const panels=[attribution(10,priors),attribution(16,priors)];
  const combined=combine(laws,panels);
  return {schema:'hepta.hcsn.controlled-law.v1',protocol:'39fd846ae794ed3567ba96a087c0caf62abbe601',
    order:ids,example:example(),training,laws,panels,combined};
}
if(require.main===module){
  const result=run(...loadInputs(process.argv[2]||join(__dirname,'..')));
  process.stdout.write(JSON.stringify(result,(_,v)=>typeof v==='bigint'?String(v):v)+'\n');
}
