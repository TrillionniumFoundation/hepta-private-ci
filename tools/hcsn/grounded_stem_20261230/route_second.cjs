#!/usr/bin/env node
'use strict';
const {join}=require('node:path');
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
function source(path,sha) {
  const b=readFileSync(path);
  if(createHash('sha256').update(b).digest('hex')!==sha)throw Error(path);
  return b.toString('utf8');
}
function pinned(name,sha,symbols){
  const src=source(join(__dirname,name),sha);
  return Function('require','module','__dirname',src.slice(src.indexOf('\n'))+
    '\nreturn {'+symbols+'};')(require,Object.freeze({}),__dirname);
}
const {score,audit,check,cost,SEED,mid,WEIGHTS,tol,SOURCE}=pinned('route_extend.cjs',
  '0c7708d37724dd43940e8df7641352505f8e9f89a00ba342ad682a6307c281c3',
  'score,audit,check,cost,SEED,mid,WEIGHTS,tol,SOURCE');
const {compact,prepare,fp,rounded,prediction}=pinned('route_compact.cjs',
  '8f9e7ea01666efd420908ce3594e713871780f3e1fc112ae1964fe234d8b85cb',
  'compact,prepare,fp,rounded,prediction');
const frozen=JSON.parse(source(join(__dirname,'route_compact.json'),
  '2dfb3f2a4bfc2b8dca5fba58ae692b7b2d4a0b8ddb5e244db3cee6385b0531c5'));
const first=JSON.parse(source(join(__dirname,'route_extend.json'),
  '7788d4e4e3e8f2ef2154beb3920614b06e942b13198cc5bf47a292e0aa93068c'));
check(frozen.field===WEIGHTS&&frozen.operator==='d-compact-c1');
check(SEED===first.seal&&tol===1e-12);
const SEAL='388824f28694cba2f5591b4aa7177259132c757c';
const names=['original','shift','pair','robust','xonly','compact'];
const offsets=[-1e-3,-1e-7,1e-7,1e-3];
function evaluate(u,stress=false){
  const {upper:{x,d},target,group,models}=score(u);
  const X=fp(x),D=fp(d),c=compact(X,D),Xonly=prepare(WEIGHTS,X,D,1);
  for(const [name,k] of [['xonly',Xonly],['compact',c]]){
    const a=rounded(k.a),mu=rounded(k.m);
    const valid=x>=.25&&x<=1.25&&a>=.5&&a<=1.25&&Math.abs(mu)<.6;
    const value=valid?prediction(X,fp(a),fp(mu),true).map(mid):null;
    models.push({name,a,mu,value,loss:value?cost(value,target):1,
                 distortion:value?cost(value,models[0].value):1});
  }
  const l=models[4],r=models[5];
  if(!c.inside)check(l.a===r.a&&l.mu===r.mu&&JSON.stringify(l.value)===JSON.stringify(r.value));
  for(const model of models){
    model.pairDistortion=model.value&&models[2].value?cost(model.value,models[2].value):1;
    if(stress){
      model.fixed=model.value?cost(model.value,[.43,.16]):1;
      model.fixedPass=[.43,.16].map((t,i)=>!!model.value&&Math.abs(model.value[i]-t)<=1e-10);
    }
  }
  return {u,x,d,insideSupport:c.inside,group,target,models};
}
function summary(rows){
  const moments=(v,k)=>v.length?{
    mean:v.reduce((x,r)=>x+r[k],0)/v.length,max:Math.max(...v.map(r=>r[k]))}:null;
  return names.map((name,i)=>{
    const r=rows.map(t=>t.models[i]),valid=r.filter(t=>t.value),n=rows.length;
    const changes=rows.map(v=>v.models[5].loss-v.models[i].loss);
    const wins=changes.filter(v=>v< -tol).length,losses=changes.filter(v=>v>tol).length;
    return {name,count:n,rejections:n-valid.length,loss:moments(r,'loss'),
      validLoss:moments(valid,'loss'),distortion:moments(r,'distortion'),
      pairDistortion:moments(r,'pairDistortion'),
      compactComparison:{wins,losses,unresolved:n-wins-losses}};
  });
}
function panel(seal,shift){
  const bytes=seal.slice(0,32).match(/../g).map(x=>parseInt(x,16));
  const rows=bytes.map((b,i)=>evaluate(-1+(i+(b+shift)/256)/8));
  const summaries={all:summary(rows)};
  for(const label of ['inside','left','right'])
    summaries[label]=summary(rows.filter(t=>t.group===label));
  const s=summaries.all,v=s[5];
  const deltas=[2,3,4].map(i=>v.loss.mean-s[i].loss.mean);
  return {seal,rows,summaries,deltas,support:rows.filter(t=>t.insideSupport).length};
}
function run(doc){
  const prior=audit(doc),old=panel(SEED,.5),fresh=panel(SEAL,.25);
  const points=[...old.rows,...fresh.rows,...prior].map(t=>t.u);
  check(new Set(points).size===37,'overlap');
  for(let i=0;i<16;i++){
    check((fresh.rows[i].u*8192)%2!==0&&old.rows[i].u===first.rows[i].u);
    for(let k=0;k<4;k++)
      check(Math.abs(old.rows[i].models[k].loss-first.rows[i].models[k].loss)<=tol);
  }
  const pressure=offsets.map(e=>evaluate(.2+e,true));
  const pass=fresh.summaries.all[5].rejections===0&&fresh.deltas.slice(0,2).every(t=>t< -tol);
  return {schema:'hepta.hcsn.compact-panel.v1',protocol:frozen.protocol,source:SOURCE,
    operator:frozen.operator,tol,prior,old,fresh,pressure,pass};
}
if(require.main===module){
  const path=process.argv[2]||join(__dirname,'..','window_task_edit_20261230_r3','RESULTS.json');
  process.stdout.write(JSON.stringify(run(JSON.parse(source(path,SOURCE))))+'\n');
}
