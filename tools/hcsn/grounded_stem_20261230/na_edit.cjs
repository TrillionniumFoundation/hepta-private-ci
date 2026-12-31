'use strict';
const {sha,digest,norm}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {strip,parse}=require('./nl_strip.cjs');
const {label}=require('./nl_score.cjs');
const {build,deploy}=require('./br_scene.cjs');
const {label:answer}=require('./bc_score.cjs');
const {one}=require('./bc_model.cjs');
const {candidates,alternatives,choices,address}=require('./na_model.cjs');
const seal=require('./nl_seal.json'),bc=require('./bc_seal.json');
function partition(text){
  const k=parseInt(sha(norm(text)).slice(0,8),16)%5;
  return k<2?'A':k<4?'B':'V';
}
function margin(rows,id,old){
  const groups=new Map();
  let hit=0,gain=0,win=0,loss=0;
  for(const {v,y,key} of rows){
    const good=v[id]===y,prev=v[old]===y;
    const d=Number(good)-Number(prev);
    groups.set(key,(groups.get(key)||0)+d);
    hit+=good;gain+=d;win+=d>0;loss+=d<0;
  }
  const z=[...groups.values()];
  return {id,hit,gain,win,loss,groupWin:z.filter(t=>t>0).length,groupLoss:z.filter(t=>t<0).length,
          worst:gain-Math.max(0,...z)};
}
function choose(rows,old,ids,retain=[]){
  const audit=ids.map(id=>{
    const m=margin(rows,id,old),kept=margin(retain,id,old).gain;
    return {...m,kept,eligible:id!==old&&m.worst>=2&&m.groupWin>=3&&m.groupWin>m.groupLoss&&kept>=0};
  });
  const sorted=audit.filter(e=>e.eligible).sort((a,b)=>b.worst-a.worst||b.gain-a.gain||a.loss-b.loss||a.id-b.id);
  return {old,id:sorted[0]?.id??old,audit};
}
function write(a,b){
  const out=[],w=candidates[a].map(t=>t.slice());
  for(const j of [12,15]){
    const from=w[7][j],to=candidates[b][7][j];
    if(from!==to){w[7][j]=to;out.push([7,j,from,to])}
  }
  check(digest(w)===digest(candidates[b]),'unauthorized delta');
  return out;
}
function train(rows){
  const A=rows.filter(t=>t.batch==='A'),B=rows.filter(t=>t.batch==='B');
  const first=choose(A,0,[0,4]);
  const second=choose(B,first.id,[0,1,2,3].map(j=>j+first.id),A);
  const joint=choose(A.concat(B),0,candidates.map((_,j)=>j));
  const ids=[0,first.id,second.id,joint.id,4,7];
  const methods=['still','first','second','joint','prior','allHand'];
  const history=['A','B','V'].map(batch=>{
    const panel=rows.filter(t=>t.batch===batch);
    return {batch,n:panel.length,groups:new Set(panel.map(t=>t.key)).size,
            correct:ids.map(id=>margin(panel,id,0).hit)};
  });
  const log=[write(0,ids[1]),write(ids[1],ids[2])];
  check(log.every(q=>q.length<=1),'one slot per stage');
  const back=candidates[ids[2]].map(t=>t.slice());
  for(const [r,j,a,b] of log.flat().reverse()){
    check(back[r][j]===b,'stale');back[r][j]=a;
  }
  check(digest(back)===digest(candidates[0]),'inverse');
  return {methods,ids,first,second,joint,history,log,banks:ids.map(id=>candidates[id]),
          addresses:ids.map(id=>address(candidates[id]))};
}
function retain(C,R,D){
  check(sha(C)===bc.meta.source[0].sha256&&sha(R)===bc.meta.source[1].sha256&&sha(D)===bc.prediction,'older');
  const p=JSON.parse(D).items;
  let cleaned=0;
  for(const [i,e] of JSON.parse(C).examples.entries()){
    const y=answer(e.target,0),f=one(e.input).out[1];
    check(f===p[i].out[1]&&!build(e.input,f),'inventory replay');
    cleaned+=f===y;
  }
  const scores=candidates.map(()=>0);
  for(const [i,e] of JSON.parse(R).examples.entries()){
    const y=answer(e.target,1),f=one(e.input).out[1];
    check(f===p[i+250].out[1],'scene replay');
    const x=build(e.input,f);
    for(const [j,w] of candidates.entries())scores[j]+=(x?deploy(x,w):f)===y;
  }
  check(cleaned===250&&scores.every(h=>h===250),'old drift');
  return {cleaned,scores};
}
function fit(N,P,C,R,D){
  check(sha(N)===seal.meta.sha256&&sha(P)===seal.prediction,'source');
  const {q}=strip(N),items=JSON.parse(P).items;
  const rows=q.map(t=>({...alternatives(t),key:norm(t.text),batch:partition(t.text)}));
  const y=parse(N).map(t=>label(t.label));
  for(const [i,row] of rows.entries()){
    check(row.v[0]===items[i].out[1]&&row.v[4]===items[i].out[0],'frozen forecasts');
    row.y=y[i];
  }
  const result=train(rows);
  return {...result,choices,retain:retain(C,R,D)};
}
module.exports={partition,margin,choose,train,fit,write};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(fit(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
