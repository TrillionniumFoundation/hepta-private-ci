'use strict';
// First-result attribution only. No assignments are returned or persisted.
const {info,apply,check}=require('./gsm_front.cjs');
const {answers}=require('./gsm_score.cjs');
const {strip,flat}=require('./gsm_strip.cjs');
const {digest}=require('./gsm_edit.cjs');
const seal=require('./gsm_seal.json'),base=require('./gsm_results.json');
const range=n=>Array.from({length:n},(_,i)=>i);
const len=(keys,D)=>keys.reduce((m,k)=>m*D.get(k).length,1);
function domain(patterns) {
  // Each occurrence records which codes satisfy this side of the conjunction.
  // Remove equivalent and strictly dominated codes, preserving the optimum.
  const array=range(16).map(code=>patterns.reduce((bits,mask,i)=>
    mask&(1<<code)?bits|(1n<<BigInt(i)):bits,0n));
  return range(16).filter(k=>!array.some((b,j)=>
    (array[k]|b)===b&&(b!==array[k]||j<k)));
}
function address(x,d,lang,independent){
  const key=d===0?'':d===-1?x.events.join(''):Array(d).fill(0).concat(x.events).slice(-d).join('');
  return (independent?lang+'|':'')+x.row+'|'+key;
}
function width(keys,D){return len(keys,D)}
function assignments(keys,D,fn) {
  const n=width(keys,D);check(n<=1048576,'state budget');
  for(let j=0;j<n;j++){
    const a=new Map();
    let m=j;
    for(const k of keys){const size=D.get(k).length;a.set(k,m%size);m=Math.floor(m/size)}
    fn(a,j);
  }
}
function val(f,a,D){
  let k=0,base=1;
  for(const v of f.keys){k+=a.get(v)*base;base*=D.get(v).length}
  return f.cost[k];
}
function optimum(edges){
  const signs=new Map();
  for(const e of edges)for(const [v,mask] of e){
    if(!signs.has(v))signs.set(v,[]);
    signs.get(v).push(mask);
  }
  const D=new Map([...signs].map(([v,m])=>[v,domain(m)]));
  let factors=edges.map(edge=>{
    const keys=[...new Set(edge.map(([k])=>k))];
    const cost=[];
    assignments(keys,D,a=>cost.push(Number(edge.every(([key,m])=>m&(1<<D.get(key)[a.get(key)])))));
    return {keys,cost};
  });
  const active=new Set(D.keys());
  let peak=0,work=0,arity=0;
  while(active.size){
    const choices=[...active].map(key=>{
      const local=factors.filter(f=>f.keys.includes(key));
      const vars=[...new Set(local.flatMap(f=>f.keys))];
      return {key,local,vars,weight:width(vars,D)};
    });
    choices.sort((a,b)=>a.weight-b.weight||a.vars.length-b.vars.length);
    const {key,local,vars,weight}=choices[0];
    const keys=vars.filter(x=>x!==key),cost=Array(width(keys,D)).fill(-1);
    peak=Math.max(peak,weight);work+=weight;arity=Math.max(arity,vars.length);
    assignments(keys,D,(a,i)=>{
      for(let k=0;k<D.get(key).length;k++){
        a.set(key,k);
        const t=local.reduce((s,f)=>s+val(f,a,D),0);
        cost[i]=Math.max(cost[i],t);
      }
    });
    factors=factors.filter(f=>!f.keys.includes(key));factors.push({keys,cost});
    active.delete(key);
  }
  check(factors.every(f=>f.keys.length===0&&f.cost.length===1),'elimination');
  const maximum=factors.reduce((s,f)=>s+f.cost[0],0);
  return {maximum,variables:D.size,free:[...D.values()].filter(a=>a.length>1).length,peak,work,arity};
}
function validate(){
  let seed=9731;
  function rnd(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed}
  for(let r=0;r<128;r++){
    const edges=range(10).map(()=>range(2).map(()=>[rnd()%3,1+rnd()%65535]));
    let best=-1;
    for(let j=0;j<4096;j++){
      let count=0;
      for(const e of edges)count+=e.every(([k,m])=>m&(1<<((j>>(4*k))&15)));
      best=Math.max(best,count);
    }
    check(best===optimum(edges).maximum,'exhaustive disagreement');
  }
  check(optimum([]).maximum===0&&optimum([[[0,1],[0,2]]]).maximum===0,'collision');
  return {seed:9731,systems:128,codesPerSystem:4096};
}
function rebuild(raw){
  const {out:q,source}=strip(raw);
  check(digest(source)===digest(seal.source),'changed inputs');
  const records=[];
  for(const l of ['en','zh']){
    const y=answers(raw[l]);
    records.push(q[l].map((t,i)=>{
      const x=info(t),m=x?range(16).reduce((n,k)=>apply(x,k)===y[i]?n|(1<<k):n,0):0;
      return {x,m,y:y[i]};
    }));
  }
  return range(250).map(i=>records.map(r=>r[i]));
}
function analyze(rows){
  const pairs=rows.filter(([a,b])=>a.m&&b.m);
  check(pairs.length===base.reach.rawBoth,'coverage');
  const out={validation:validate(),pairs:pairs.length};
  for(const [name,d] of Object.entries({arity:0,one:1,frozen:2,three:3,all:-1})){
    const run=sep=>optimum(pairs.map(pair=>pair.map(({x,m},j)=>[address(x,d,j,sep),m])));
    out[name]={shared:run(false),byLanguage:run(true)};
  }
  const z=out.frozen.shared.maximum;
  check(z>=base.scores.stream.both&&z<=base.reach.bothUpper,'bound');
  return out;
}
module.exports={domain,optimum,rebuild,analyze,validate};
if(require.main===module){
  const [en,zh]=process.argv.slice(2).map(f=>require('node:fs').readFileSync(f,'utf8'));
  process.stdout.write(flat(analyze(rebuild({en,zh}))));
}
