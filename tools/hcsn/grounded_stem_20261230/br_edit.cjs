'use strict';
// Offline edits, fitted after release of old color errors.
const {build,deploy,defaults,packed}=require('./br_scene.cjs');
const {one}=require('./bc_model.cjs');
const {label}=require('./bc_score.cjs');
const {compact,battery}=require('./bp_logic.cjs');
const {sha,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const seal=require('./bc_seal.json');
const roles=['exist','subtract','side','extreme'];
function pack(c){
  check(c.length===4&&c.every(k=>Number.isInteger(k)&&k>=0&&k<=12),'domain');
  const w=packed.map(t=>t.slice());
  for(let j=0;j<4;j++)w[7][12+j]=c[j];
  return w;
}
function train(obs,prior=true){
  return roles.map((role,r)=>{
    const selected=obs.filter(z=>z.x?.r===r);
    const scores=Array.from({length:13},(_,k)=>{
      let hit=0,loss=0,skip=0;
      for(const {x,y} of selected){
        const a=x.answers[k];
        hit+=a===y;skip+=a===null;loss+=a!==y&&x.answers[0]===y;
      }
      return {k,hit,loss,skip};
    });
    const base=scores[0];
    const best=scores.filter(t=>!t.loss&&t.skip<=base.skip&&t.hit-base.hit>2);
    const max=Math.max(base.hit,...best.map(x=>x.hit));
    const options=max===base.hit?[0]:best.filter(z=>z.hit===max).map(z=>z.k);
    const pick=prior&&options.includes(defaults[r])?defaults[r]:options[0];
    return {role,n:selected.length,hits:scores.map(v=>v.hit),options,pick};
  });
}
const code=s=>s.map(v=>v.pick);
function evaluate(rows,w){
  let correct=0,wrong=0,skip=0,changes=0,wins=0,losses=0;
  for(const {x,y,f} of rows){
    const ans=x?deploy(x,w):f;
    correct+=ans===y;wrong+=ans!==y&&ans!==null;skip+=ans===null;changes+=ans!==f;
    wins+=ans===y&&f!==y;losses+=ans!==y&&f===y;
  }
  return {correct,wrong,skip,changes,wins,losses};
}
function fit(raw,p){
  check(sha(raw)===seal.meta.source[1].sha256&&sha(p)===seal.prediction,'source');
  const items=JSON.parse(p).items.slice(250);
  const rows=JSON.parse(raw).examples.map((z,i)=>{
    const f=one(z.input).out[1];
    check(f===items[i].out[1],'frozen replay');
    return {f,x:build(z.input,f),y:label(z.target,1)};
  });
  const report=train(rows),target=pack(code(report)),lex=pack(code(train(rows,false))),hand=pack(defaults);
  const prefix=[];
  for(let i=0;i<rows.length;i+=50){
    const c=code(train(rows.slice(0,i)));
    prefix.push({i,c,...evaluate(rows.slice(i,i+50),pack(c))});
  }
  let same=0,correct=0;
  for(const [i,z] of rows.entries()){
    const v=pack(code(train(rows.filter((_,j)=>i!==j))));
    same+=digest(v)===digest(target);
    correct+=evaluate([z],v).correct;
  }
  const changes=[],without=[];
  const baseline=battery(compact(packed)),restored=target.map(t=>t.slice());
  check(digest(baseline)===digest(battery(compact(target))),'old logic');
  for(let j=12;j<16;j++){
    if(packed[7][j]===target[7][j])continue;
    changes.push([7,j,packed[7][j],target[7][j]]);
    const v=target.map(t=>t.slice());v[7][j]=restored[7][j]=packed[7][j];
    without.push({column:j,...evaluate(rows,v)});
  }
  check(digest(restored)===digest(packed),'inverse');
  const results={};
  for(const [k,w] of Object.entries({packed,hand,lex,target,restored}))results[k]=evaluate(rows,w);
  return {n:rows.length,report,changes,without,prefix,loo:{same,correct},target,lex,defaults,results,
          legacyCalls:baseline.length,legacyDigest:digest(baseline)};
}
module.exports={fit,train,pack,evaluate,roles};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(fit(...process.argv.slice(2).map(p=>fs.readFileSync(p,'utf8'))))+'\n');
}
