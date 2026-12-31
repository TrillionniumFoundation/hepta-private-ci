#!/usr/bin/env node
'use strict';
const {join}=require('node:path');
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
function source(name,sha) {
  const b=readFileSync(join(__dirname,name));
  if(createHash('sha256').update(b).digest('hex')!==sha)throw Error(name);
  return b.toString('utf8');
}
const kernel=source('route_feedback.cjs',
  '53d89ef544f64ffa28fa79700833a9f7a1845bfdc22f3194e350793be003b155');
const {check,series,physical,fields,load,fp,add,sub,times,square,div,
       absUpper,bounds,scale,B,V,ONE,SOURCE,decode}=Function('require','module','__dirname',
   kernel.slice(kernel.indexOf('\n'))+
   '\nreturn {check,series,physical,fields,load,fp,add,sub,times,square,div,'+
   'absUpper,bounds,scale,B,V,ONE,SOURCE,decode};')(require,Object.freeze({}),__dirname);
const old=JSON.parse(source('route_feedback.json',
  '59478e6a968121b399cb596c941e8d6b9096f60b4c482ad6d975608eaf4ab401'));
function encode(values){
  const bytes=new Uint8Array(32),v=new DataView(bytes.buffer);
  values.forEach((x,j)=>v.setFloat64(8*j,x,true));
  return Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('');
}
function neighbor(x,ulp){
  const a=new DataView(new ArrayBuffer(8));
  a.setFloat64(0,x,true);
  a.setBigUint64(0,a.getBigUint64(0,true)+BigInt(ulp),true);
  const y=a.getFloat64(0,true);
  check(y>0&&y<.6,'neighbor');
  return y;
}
const higher=(v,t)=>v[0]+v[1]>2n*t[0];
const loss=(q,t)=>div(add(...q.map((v,j)=>square(sub(v,fp(t[j]))))),fp(2));
const residual=(q,t)=>q.map((w,i)=>absUpper(sub(w,fp(t[i]))));
const passes=errors=>errors.every(v=>v*10n**10n<=B);
const upper=e=>e.map(v=>String((v*scale+B-1n)/B));
function solve(row){
  const [x,_,anchor,sigma,h,T]=row.parameters,[tm,tj]=row.target.map(fp);
  let kernels=0,queries=0;
  function prepare(a) {
    kernels++;
    const v=series(...[x,a,sigma,h,T].map(fp));
    return alpha=>{queries++;return v.evaluate(fp(alpha))};
  }
  function inner(a) {
    const evaluate=prepare(a);
    let l=0,r=1;
    for(let i=0;i<54;i++){
      const c=(l+r)/2;
      if(c===l||c===r)break;
      if(higher(evaluate(c).value[0],tm))l=c;else r=c;
    }
    const alpha=(l+r)/2;
    return {a,alpha,evaluate,at:evaluate(alpha)};
  }
  const low=prepare(1.25)(0).value[0],high=prepare(.5)(1).value[0];
  const corners=low[0]>tm[1]&&high[1]<tm[0];
  const endpoints=[.5,1.25].map((a,i)=>{
    const {alpha,evaluate}=inner(a),left=alpha-1e-9,right=alpha+1e-9;
    const L=evaluate(left).value,R=evaluate(right).value;
    const ok=left>0&&right<1&&L[0][0]>tm[1]&&R[0][1]<tm[0]&&
      (i===0?R[1][0]>tj[1]:L[1][1]<tj[0]);
    return {a,left,right,L:L.map(bounds),R:R.map(bounds),ok};
  });
  let l=.5,r=1.25;
  for(let i=0;i<54;i++) {
    const x=(l+r)/2;
    if(l===x||r===x)break;
    if(higher(inner(x).at.value[1],tj))l=x;else r=x;
  }
  const {at,alpha,a}=inner((l+r)/2);
  const d=times(V,sub(times(fp(2),at.wx),ONE));
  const d0=Number(d[0]+d[1])/2**225;
  return {minimum:bounds(low),maximum:bounds(high),corners,endpoints,
    exists:corners&&endpoints.every(z=>z.ok),alpha,a,d0,drift:bounds(d),
    field:encode([a,d0,-8,anchor]),kernels,queries};
}
function panel(row,bytes,kind,offset=0) {
  const [a,d0,slope,anchor]=decode(bytes);
  const [x0,a0,d,sigma,h,T]=row.parameters,x=x0+offset,mu=d0+slope*(d-anchor);
  check(Math.abs(mu)<.6&&a>=.5&&a<=1.25&&x>=.25&&x<=1.25,'domain');
  const kernel=series(...[x,a,sigma,h,T].map(fp)),alpha=kernel.match(fp(mu));
  const value=kind==='constant'?physical(...[x,a,mu,sigma,h,T].map(fp)):
                                kernel.evaluate(alpha).value;
  const before=physical(...[x,a0,d,sigma,h,T].map(fp));
  return {value,old:loss(before,row.target),now:loss(value,row.target),mu,alpha};
}
function archive(row,result) {
  const err=residual(result.value,row.target);
  return {input:row.input,mu:result.mu,alpha:bounds(result.alpha),value:result.value.map(bounds),
      loss:bounds(result.now),old:bounds(result.old),improved:result.now[1]<result.old[0],
      residuals:upper(err),point:passes(err)};
}
function evaluate(bytes,kind) {
  const rows=fields.inputs.map(row=>archive(row,panel(row,bytes,kind)));
  const controls=rows.slice(1).filter(z=>z.improved).length;
  return {bytes,kind,rows,controls,pass:rows[0].point&&controls===4};
}
function run(doc){
  const initial=fields.methods[0].f64le;
  const prior=[doc.baseline_before,...doc.controls_before];
  for(let i=0;i<5;i++){
    const x=fields.inputs[i],p=prior[i];
    check(JSON.stringify(x.parameters)===JSON.stringify(p.contexts[1].parameters));
    check(x.input===p.input&&JSON.stringify(x.target)===JSON.stringify(i?doc.control_targets[i-1]:doc.point_target));
  }
  const result=solve(fields.inputs[0]);
  const cross=[initial,result.field].flatMap(bytes=>['constant','feedback'].map(k=>evaluate(bytes,k)));
  for(let i=0;i<5;i++)for(const set of cross.slice(0,2)){
    const archived=old.comparison[1].rows[i][set.kind];
    check(JSON.stringify(set.rows[i].value)===JSON.stringify(archived.value)&&
          JSON.stringify(set.rows[i].loss)===JSON.stringify(archived.loss),'prior reproduction');
  }
  const primary=cross[3],wins=[];
  for(const t of fields.inputs.slice(1)) {
    const current=panel(t,result.field,'feedback'),old=panel(t,initial,'constant');
    wins.push(current.now[1]<old.now[0]);
  }
  const [a,d0,slope,anchor]=decode(result.field);
  const neighbors=[-2,-1,1,2].map(diff=>{
    const bytes=encode([a,neighbor(d0,diff),slope,anchor]);
    return {diff,...evaluate(bytes,'feedback')};
  });
  const base=fields.inputs[0];
  const shifted=archive(base,panel(base,result.field,'feedback',2**-27));
  return {schema:'hepta.hcsn.feedback-pair.v1',protocol:'9c2f187d36ed28979353fd0e41aca617c156aaa9',
    source:SOURCE,scale:String(scale),result,cross,neighbors,shifted,wins,
    prior_reproduced:true,pass:result.exists&&primary.pass};
}
if(require.main===module) {
  const path=process.argv[2]||join(__dirname,'..','window_task_edit_20261230_r3','RESULTS.json');
  process.stdout.write(JSON.stringify(run(JSON.parse(load(path,SOURCE))))+'\n');
}
