'use strict';
const {check,observe,read}=require('./ap_form.cjs');
const {mask,strip,seal,lines}=require('./ap_strip.cjs');
const {methods}=require('./ap_predict.cjs');
const idx=m=>methods.indexOf(m);
function decimal(v){
  check((typeof v==='number'&&Number.isFinite(v))||typeof v==='string','solution');
  const a=String(v).trim().replace(/(?<=\d),(?=\d{3}\b)/g,'').match(/^([+-]?)(\d+)(?:\.(\d+))?(?:[eE]([+-]?\d+))?$/);
  check(!!a,'decimal');
  const k=(a[3]||'').length-Number(a[4]||0);
  check(Math.abs(k)<=150,'precision range');
  return [BigInt(a[2]+(a[3]||''))*(a[1]==='-'?-1n:1n)*10n**BigInt(Math.max(0,-k)),10n**BigInt(Math.max(0,k))];
}
function scaled([a,b],d){
  const n=(a<0n?-a:a)*10n**BigInt(d);
  return (a<0n?-1n:1n)*((2n*n+b)/(2n*b));
}
function label(s){
  const {metadata:m}=JSON.parse(s),v=decimal(m.solution);
  const d=m.decimals==null&&m.discrete===true?0:Number(m.decimals);
  check((m.decimals!=null||m.discrete===true)&&Number.isInteger(d)&&d>=0&&d<=100,'decimal places');
  const units=scaled(v,d);
  const domain=typeof m.domain==='string'&&/^[\w &.-]{1,48}$/.test(m.domain)?m.domain:'other';
  const type=m.discrete===true?'discrete':m.discrete===false?'continuous':'unknown';
  const steps=Array.isArray(m.operators)?String(m.operators.length):'unknown';
  return {d,units,domain,type,steps};
}
const hit=(p,y)=>p!==null&&scaled(p.split('/').map(BigInt),y.d)===y.units;
function tally(P,Y,rows){
  const out={};
  for(const [j,m] of methods.entries()){
    let correct=0,skip=0,win=0,loss=0,change=0;
    for(const i of rows){
      const a=P[i][j],b=P[i][idx('target')],x=hit(a,Y[i]),z=hit(b,Y[i]);
      correct+=x;skip+=a===null;win+=z&&!x;loss+=x&&!z;change+=a!==b;
    }
    out[m]={correct,wrong:rows.length-skip-correct,skip,win,loss,change};
  }
  return out;
}
function group(rows,key){
  const g=new Map();
  for(const i of rows){
    const k=key(i);if(!g.has(k))g.set(k,[]);g.get(k).push(i);
  }
  return g;
}
function evaluate(q,P,Y){
  const rows=q.map((_,i)=>i),all=tally(P,Y,rows),slices={};
  for(const attr of ['type','steps','domain','d']){
    slices[attr]=[];
    for(const [key,r] of group(rows,i=>Y[i][attr])){
      const v=tally(P,Y,r);
      slices[attr].push({key,n:r.length,correct:methods.map(m=>v[m].correct),
        skip:methods.map(m=>v[m].skip)});
    }
  }
  const templates={multi:0,n:0,mixed:0,mixedN:0,all:methods.map(()=>0),mixedAll:methods.map(()=>0)};
  for(const g of group(rows,i=>mask(q[i])).values()){
    if(g.length<2)continue;
    templates.multi++;templates.n+=g.length;
    const y=Y[g[0]],mixed=g.some(i=>Y[i].units*10n**BigInt(y.d)!==y.units*10n**BigInt(Y[i].d));
    if(mixed){templates.mixed++;templates.mixedN+=g.length}
    for(let j=0;j<methods.length;j++){
      const ok=g.every(i=>hit(P[i][j],Y[i]));
      templates.all[j]+=ok;templates.mixedAll[j]+=ok&&mixed;
    }
  }
  const cells=new Map();
  let parsed=0,reachable=0,protectedRows=0;
  for(const [i,t] of q.entries()){
    const x=observe(t);if(!x)continue;
    parsed++;
    if(x.locks.some(Boolean)){
      protectedRows++;
      check(P[i].slice(0,6).every(v=>v===P[i][0]),'protected');
    }
    const a=x.row*16+x.col;
    if(!cells.has(a))cells.set(a,Array(16).fill(0));
    const cell=cells.get(a);
    for(let k=0;k<16;k++)cell[k]+=hit(read(x,k),Y[i]);
    reachable+=x.values.some(p=>hit(p,Y[i]));
  }
  const capacity=[...cells.values()].reduce((s,g)=>s+Math.max(...g),0);
  check(capacity<=reachable&&methods.slice(0,6).every(m=>all[m].correct<=capacity),'capacity');
  check(!all.direct.change&&all.target.correct+all.target.wrong===parsed,'trace');
  return {all,slices,templates,parsed,protectedRows,addresses:cells.size,capacity,reachable};
}
function run(gsm,sv,raw,p,s){
  const {q,meta}=strip(raw),receipt=seal(gsm,sv,q,meta,p);
  check(JSON.stringify(receipt)+'\n'===s,'unsealed');
  const Y=lines(raw).map(label),P=JSON.parse(p).items.map(x=>x.out);
  const result=evaluate(q,P,Y),a=result.all;
  const primary=['init','svBase','svStream'];
  const clean=receipt.counts.every(x=>!x.exact&&!x.masked);
  const wins=(m,b)=>a[m].correct>a[b].correct&&a[m].wrong<=a[b].wrong;
  const passed=clean&&primary.every(b=>wins('target',b));
  const guardPassed=clean&&['svBase','svStream'].every(b=>wins('local',b));
  return {receipt,primary,clean,passed,guardPassed,...result};
}
module.exports={run,evaluate,hit,decimal,scaled,label};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(run(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
