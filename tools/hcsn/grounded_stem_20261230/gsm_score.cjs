'use strict';
// Open only after the public trial commitment. No access to trainer or editor call sites.
const {sha,digest,H}=require('./gsm_edit.cjs');
const {check,info,apply,forms}=require('./gsm_front.cjs');
const {predict,methods,langs}=require('./gsm_predict.cjs');
const {strip,seal,lines,flat}=require('./gsm_strip.cjs');
const fit=require('./gsm_fit.json');
function answers(raw) {
  return lines(raw).map(line=>{
    const fields=line.split('\t');
    check(fields.length===2&&/^[+-]?\d[\d,]*(?:\.0+)?$/.test(fields[1].trim()),'target syntax');
    const y=Number(fields[1].trim().replace(/,/g,''));
    check(Number.isSafeInteger(y),'target range');return y;
  });
}
function zero(){return {right:0,wrong:0,skip:0}}
function totals(){
  return {en:zero(),zh:zero(),both:0,enOnly:0,zhOnly:0,neither:0,answeredBoth:0,
    equalNonempty:0,equalWrongBoth:0};
}
function add(o,p,y){
  const s=p.map((v,i)=>v===null?'skip':v===y[i]?'right':'wrong');
  langs.forEach((l,i)=>o[l][s[i]]++);
  const [u,v]=s.map(t=>t==='right');
  o[u?(v?'both':'enOnly'):(v?'zhOnly':'neither')]++;
  o.answeredBoth+=p.every(v=>v!==null);
  o.equalNonempty+=p[0]!==null&&p[0]===p[1];
  o.equalWrongBoth+=p[0]===p[1]&&s.every(t=>t==='wrong');
}
function pairs(){return {gain:0,loss:0,tiedRight:0,tiedFail:0}}
function bound(stats,answers){
  const groups=new Map();
  let covered=0;
  for(let i=0;i<stats.length;i++){
    const x=stats[i];if(!x)continue;
    const hits=x.values.map((v,k)=>Number(apply(x,k)===answers[i]));
    covered+=hits.some(Boolean);
    const addr=16*x.row+x.col;
    if(!groups.has(addr))groups.set(addr,Array(16).fill(0));
    const a=groups.get(addr);hits.forEach((u,j)=>a[j]+=u);
  }
  const oracle=[...groups.values()].reduce((a,r)=>a+Math.max(...r),0);
  return {covered,oracle,addresses:groups.size};
}
function measure(q,z,y,audit){
  const scores=Object.fromEntries(methods.map(k=>[k,totals()]));
  const vs=Object.fromEntries(methods.filter(k=>k!=='stream').map(k=>[k,{en:pairs(),zh:pairs(),both:pairs()}]));
  const data=langs.map(l=>q[l].map(info));
  const front=langs.map(()=>({parsed:0,branches:0,events:0,forms:0,ops:0,backoffs:0,
    rawEditedChoice:0,answerChanges:0}));
  const reach={};
  for(const [a,l] of langs.entries()){
    reach[l]=bound(data[a],y[l]);
    for(const [i,{obs:x,out}] of z[l].entries()){
      if(!x)continue;
      const f=front[a];
      f.parsed++;f.events+=x.events.length;f.forms+=16;f.branches++;
      f.ops+=forms[x.row-4].reduce((sum,p)=>sum+p.replace(/[^+*/-]/g,'').length,0);
      f.backoffs+=x.j!==x.k;f.rawEditedChoice+=fit.init[x.row][x.col]!==x.k;
      f.answerChanges+=out[1]!==out[4];
    }
  }
  reach.pooled=bound([...data[0],...data[1]],[...y.en,...y.zh]);
  let mismatch=0,rawBoth=0,compatibleBoth=0;
  for(let i=0;i<250;i++){
    const y0=langs.map(l=>y[l][i]);
    mismatch+=y0[0]!==y0[1];
    const [x0,x1]=data.map(a=>a[i]);
    if(x0&&x1&&x0.values.includes(y0[0])&&x1.values.includes(y0[1])){
      rawBoth++;
      compatibleBoth+=x0.row!==x1.row||x0.col!==x1.col||
        x0.values.some((_,k)=>apply(x0,k)===y0[0]&&apply(x1,k)===y0[1]);
    }
    const hist=methods.map((m,k)=>{
      const pair=langs.map(l=>z[l][i].out[k]);
      add(scores[m],pair,y0);
      const flags=pair.map((u,j)=>u===y0[j]);
      return [...flags,flags.every(Boolean)];
    });
    for(const [k,m] of methods.entries())if(m!=='stream')for(const [j,l] of ['en','zh','both'].entries()){
      const a=hist[4][j],b=hist[k][j];vs[m][l][a?(b?'tiedRight':'gain'):(b?'loss':'tiedFail')]++;
    }
  }
  reach.rawBoth=rawBoth;reach.compatibleBoth=compatibleBoth;
  reach.bothUpper=Math.min(compatibleBoth,reach.en.oracle,reach.zh.oracle,Math.floor(reach.pooled.oracle/2));
  const edits=fit.changes,child=fit.stream.flat(),parent=fit.init.flat();
  const cost={training:fit.cost,writes:edits.length,changedBits:edits.reduce((a,b)=>a+H(b.to,b.from),0),
    finalNibbles:parent.filter((v,i)=>v!==child[i]).length,
    finalBits:parent.reduce((a,v,i)=>a+H(v,child[i]),0),
    oneShot:fit.joint.flat().filter((v,i)=>v!==parent[i]).length,en:front[0],zh:front[1]};
  const ok=k=>scores.stream.both>scores[k].both&&langs.every(l=>scores.stream[l].right>=scores[k][l].right
    &&scores.stream[l].wrong<=scores[k][l].wrong);
  check(digest(scores.direct)===digest(scores.stream),'same-knowledge control');
  check(scores.stream.both<=reach.bothUpper,'ceiling');
  const isolation=audit.overlap===0&&mismatch===0;
  const gate={isolation,vsSimple:ok('simple'),vsFixed:ok('fixed'),vsPool:ok('pool'),vsJoint:ok('joint'),
    primary:isolation&&ok('fixed')&&ok('simple'),beyondBatch:isolation&&ok('joint')&&ok('pool')};
  return {N:250,mismatch,scores,vs,reach,cost,gate};
}
function score(train,raw,trial,commit){
  const {out:q,source}=strip(raw);
  check(flat(commit)===flat(seal(train,q,source,trial)),'receipt mismatch');
  check(flat(predict(q))===trial,'prediction recomputation');
  const y={en:answers(raw.en),zh:answers(raw.zh)};
  return {commit:sha(flat(commit)),...measure(q,JSON.parse(trial),y,commit.audit)};
}
module.exports={score,measure,answers};
if(require.main===module){
  const read=p=>require('node:fs').readFileSync(p,'utf8');
  const [train,en,zh,trial,commit]=process.argv.slice(2).map(read);
  process.stdout.write(flat(score(train,{en,zh},trial,JSON.parse(commit))));
}
