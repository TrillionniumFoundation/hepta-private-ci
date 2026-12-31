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
       absUpper,bounds,scale,B,V,ONE,SOURCE,decode,sqrt,cdf,expNeg,densityAtZero}=Function('require','module','__dirname',
   kernel.slice(kernel.indexOf('\n'))+
   '\nreturn {check,series,physical,fields,load,fp,add,sub,times,square,div,'+
   'absUpper,bounds,scale,B,V,ONE,SOURCE,decode,sqrt,cdf,expNeg,densityAtZero};')(require,Object.freeze({}),__dirname);
const archive=JSON.parse(source('route_pair.json',
  '17cab2e21b635f6c42fb6756702d6315802c8bd2485cb602fdd3c75fa785797b'));
function encode(values){
  const bytes=new Uint8Array(values.length*8),v=new DataView(bytes.buffer);
  values.forEach((x,j)=>v.setFloat64(8*j,x,true));
  return Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('');
}
const loss=(q,t)=>div(add(...q.map((v,j)=>square(sub(v,fp(t[j]))))),fp(2));
const residual=(q,t)=>q.map((w,i)=>absUpper(sub(w,fp(t[i]))));
const passes=errors=>errors.every(v=>v*10n**10n<=B);
const upper=e=>e.map(v=>String((v*scale+B-1n)/B));
const ZERO=fp(0),TWO=fp(2),SIGMA=fp(.8),H=fp(.2),T=fp(1.2),Q=1e-4;
const neg=x=>sub(ZERO,x),comp=x=>sub(ONE,x);
const quotient=(x,d)=>d[0]>0n?div(x,d):div(neg(x),neg(d));
const roundMid=v=>Number(v[0]+v[1])/2**225;
const rounded=v=>{
  check(Number(v[0])===Number(v[1]),'rounding ambiguity');
  return roundMid(v);
};
const within=(x,a,m)=>x[0]>=B/4n&&x[1]<=5n*B/4n&&a[0]>=B/2n&&a[1]<=5n*B/4n&&absUpper(m)<V[0];
const widen=(v,eps)=>[v[0]-eps,v[1]+eps];
const RADIUS=(B+99999999n)/100000000n,ROUND=B>>50n;
function derivatives(x,a,m){
  check(within(x,a,m),'outside');
  const s2=square(SIGMA),K=div(times(TWO,V),s2);
  const tilt=y=>expNeg(times(K,y)),ex=tilt(x),ea=tilt(a);
  const w=div(add(m,V),times(TWO,V)),wx=times(w,ex),den=add(wx,comp(w));
  const alpha=div(wx,den);
  const dX=neg(times(K,times(alpha,comp(alpha))));
  const dM=div(ex,times(times(TWO,V),square(den)));
  const c=e=>div(ONE,add(alpha,times(comp(alpha),e)));
  const cx=c(ex),ca=c(ea);
  const px=times(K,comp(times(alpha,cx))),pa=times(K,comp(times(alpha,ca)));
  const ax=times(comp(ex),cx),aa=times(comp(ea),ca);
  let C=cx;
  const rows=[[ZERO,ZERO,ZERO],[ZERO,ZERO,ZERO]];
  for(let j=0;j<6;j++){
    const n=fp(j),y=add(x,times(n,a)),t=sub(T,times(H,n)),r=times(SIGMA,sqrt(t));
    const vt=times(V,t),z=div(add(y,vt),r);
    const d=times(densityAtZero,expNeg(div(square(z),TWO)));
    const second=times(tilt(y),cdf(div(sub(vt,y),r)));
    const F=add(cdf(neg(z)),second),f=div(times(y,d),times(r,t));
    const Fy=neg(add(div(times(TWO,d),r),times(K,second)));
    const fy=times(f,sub(div(ONE,y),div(add(y,vt),times(s2,t))));
    const zeta=add(ax,times(n,aa));
    for(const [i,g,yPart] of [[0,F,Fy],[1,f,fy]]){
      const u=rows[i];
      u[0]=add(u[0],times(C,add(yPart,times(g,px))));
      u[1]=add(u[1],times(times(n,C),add(yPart,times(g,pa))));
      u[2]=sub(u[2],times(times(C,g),zeta));
    }
    C=times(C,ca);
  }
  return rows.map(([gx,ga,gm])=>[add(gx,times(gm,dX)),ga,times(gm,dM)]);
}
function solve(){
  const prior=decode(archive.result.field),[a,m,s,d]=prior;
  const [x,,ref]=fields.inputs[0].parameters;
  check(d===ref&&s===-8);
  const J=derivatives(fp(x),fp(a),fp(m)),[[mx,ma,md],[jx,ja,jd]]=J;
  const det=sub(times(ma,jd),times(ja,md));
  check(det[0]>0n||det[1]<0n,'singular');
  const b=[quotient(sub(times(md,jx),times(jd,mx)),det),
           quotient(sub(times(ja,mx),times(ma,jx)),det)];
  const field=encode([...prior,x,Q,...b.map(roundMid)]);
  return {field,values:decode(field),J:J.map(row=>row.map(bounds)),
          det:bounds(det),slopes:b.map(bounds)};
}
const names=['legacy','xonly','donly','both'];
function prepare(field,x,d,mask){
  const [a,m,s,dr,xr,q,ba,bm]=decode(field).map(fp);
  const r=sub(x,xr),t=sub(d,dr),p=square(q),r2=square(r),t2=square(t);
  const R=mask&1?div(times(p,r),add(p,r2)):ZERO;
  const S=mask&2?div(times(t2,t),add(p,t2)):t;
  const RP=mask&1?div(times(p,sub(p,r2)),square(add(p,r2))):ZERO;
  const SP=mask&2?div(times(t2,add(times(fp(3),p),t2)),square(add(p,t2))):ONE;
  return {a:add(a,times(ba,R)),m:add(add(m,times(bm,R)),times(s,S)),
          ax:times(ba,RP),mx:times(bm,RP),md:times(s,SP)};
}
function prediction(x,a,m,feedback){
  check(within(x,a,m),'domain');
  if(!feedback)return physical(x,a,m,SIGMA,H,T);
  const k=series(x,a,SIGMA,H,T);
  return k.evaluate(k.match(m)).value;
}
function report(row,x,d,mask,field){
  const prep=prepare(field,fp(x),fp(d),mask);
  const a=rounded(prep.a),m=rounded(prep.m);
  const value=prediction(fp(x),fp(a),fp(m),true);
  const now=loss(value,row.target),err=residual(value,row.target);
  return {x,d,a,m,value:value.map(bounds),loss:bounds(now),
          residuals:upper(err),passed:err.map(r=>passes([r]))};
}
function inputs(row){
  const [x,a,d]=row.parameters;
  const [reset,m,s,ref]=decode(fields.methods[0].f64le);
  return {x,a,d,reset,shift:m+s*(d-ref),m,s,ref};
}
function controls(row,field){
  const {x,a,d,reset,shift}=inputs(row);
  const original=prediction(fp(x),fp(a),fp(d),false);
  const prior=prediction(fp(x),fp(reset),fp(shift),false);
  const baseline=[original,prior].map(v=>loss(v,row.target));
  const cases=names.map((name,i)=>{
    const record=report(row,x,d,i,field);
    const v=prediction(fp(x),fp(record.a),fp(record.m),true);
    return {record,L:loss(v,row.target)};
  });
  const refs=[...baseline,cases[0].L];
  return {u:row.input,refLoss:refs.map(bounds),cases:cases.map(({record,L},i)=>({
    name:names[i],...record,deltas:refs.map(r=>bounds(sub(L,r))),
    wins:refs.map(r=>L[1]<r[0])}))};
}
function controlBox(row,field){
  const {x,a,d,reset,m,s,ref}=inputs(row);
  const X=widen(fp(x),RADIUS),D=widen(fp(d),RADIUS);
  const k=prepare(field,X,D,3),l=prepare(field,X,D,0);
  const mu=add(fp(m),times(fp(s),sub(D,fp(ref))));
  const predict=(a,m,kind)=>loss(prediction(X,a,m,kind),row.target);
  const old=predict(fp(a),D,false);
  const shift=predict(fp(reset),widen(mu,ROUND),false);
  const pair=predict(l.a,widen(l.m,ROUND),true);
  const both=predict(widen(k.a,ROUND),widen(k.m,ROUND),true);
  const wins=[old,shift,pair].map(t=>both[1]<t[0]);
  return {u:row.input,loss:[old,shift,pair,both].map(bounds),wins,pass:wins[0]&&wins[1]};
}
function centerBox(row,field){
  const {x,d}=inputs(row);
  const X=widen(fp(x),RADIUS),D=widen(fp(d),RADIUS);
  const [a,m]=decode(field).map(fp);
  const anchor=residual(prediction(fp(x),a,m,true),row.target);
  const p=prepare(field,X,D,3),A=widen(p.a,ROUND),M=widen(p.m,ROUND);
  const J=derivatives(X,A,M);
  const plus=(a,b,c)=>add(add(a,b),c);
  const dx=J.map(([gx,ga,gm])=>plus(gx,times(ga,p.ax),times(gm,p.mx)));
  const dd=J.map(([gx,ga,gm])=>times(gm,p.md));
  const err=J.map(([,ga,gm],i)=>anchor[i]+
    (RADIUS*(absUpper(dx[i])+absUpper(dd[i]))+
      ROUND*(absUpper(ga)+absUpper(gm))+B-1n)/B);
  return {a:bounds(A),mu:bounds(M),J:J.map(r=>r.map(bounds)),
          dx:dx.map(bounds),dd:dd.map(bounds),anchor:upper(anchor),
          error:upper(err),passed:err.map(r=>passes([r]))};
}
function run(doc){
  const prior=[doc.baseline_before,...doc.controls_before];
  for(let i=0;i<5;i++){
    const x=fields.inputs[i],p=prior[i];
    check(JSON.stringify(x.parameters)===JSON.stringify(p.contexts[1].parameters));
    check(x.input===p.input&&JSON.stringify(x.target)===JSON.stringify(i?doc.control_targets[i-1]:doc.point_target));
    check(x.parameters.slice(3).join(',')==='0.8,0.2,1.2');
  }
  const solved=solve(),field=solved.field;
  const [base,...rest]=fields.inputs,{x,d}=inputs(base),e=2**-27;
  const steps=names.map((name,i)=>({name,points:[[x,d],[x+e,d],[x,d+e],[x+e,d+e]]
    .map(([u,v])=>report(base,u,v,i,field))}));
  const tests=rest.map(r=>controls(r,field));
  const center=centerBox(base,field);
  const boxes=rest.map(r=>controlBox(r,field));
  const legacy=[steps[0].points[0],...tests.map(t=>t.cases[0])];
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const reproduced=legacy.every((r,i)=>same(r.value,archive.cross[3].rows[i].value))
      &&same(steps[0].points[1].value,archive.shifted.value);
  check(reproduced,'previous F64');
  return {schema:'hepta.hcsn.feedback-robust.v1',protocol:'c05d62e444d330b4b966cc85e95240096a0b023a',
    source:SOURCE,scale:String(scale),solved,steps,tests,center,boxes,reproduced,
    pass:center.passed.every(Boolean)&&boxes.every(b=>b.pass)};
}
if(require.main===module){
  const path=process.argv[2]||join(__dirname,'..','window_task_edit_20261230_r3','RESULTS.json');
  process.stdout.write(JSON.stringify(run(JSON.parse(load(path,SOURCE))))+'\n');
}
