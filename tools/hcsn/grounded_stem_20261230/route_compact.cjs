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
const kernel=source(join(__dirname,'route_robust.cjs'),
  'dce51f164810f7425fd5e64252c3b6e1ba1e0ae4e1a1fd8666387b990d6fd4fd');
const {check,fields,decode,prepare,rounded,fp,archive,prediction,derivatives,inputs,
       add,sub,times,div,square,bounds,absUpper,scale,SOURCE,B,RADIUS,ROUND,widen,
       ONE,residual,upper,passes,loss}=
  Function('require','module','__dirname',kernel.slice(kernel.indexOf('\n'))+
   '\nreturn {check,fields,decode,prepare,rounded,fp,archive,prediction,derivatives,inputs,'+
   'add,sub,times,div,square,bounds,absUpper,scale,SOURCE,B,RADIUS,ROUND,widen,'+
   'ONE,residual,upper,passes,loss};')(require,Object.freeze({}),__dirname);
const prior=JSON.parse(source(join(__dirname,'route_robust.json'),
  '81c9234bc7f3aa1a7597d6a92ba2ff9862de023d3e2f07ad5970f74451bd3def'));
const FIELD=prior.solved.field;
check(FIELD.slice(0,64)===archive.result.field,'prefix');
const [A0,M0,SLOPE,DREF,XREF,Q,BA,BM]=decode(FIELD).map(fp);
function compact(X,D){
  const t=sub(D,DREF),u=square(t),p=square(Q);
  if(u[0]>=p[1])return {...prepare(FIELD,X,D,1),inside:false};
  check(u[1]<=p[0],'split at support edge');
  const z=div(u,p),shape=times(t,sub(times(fp(2),z),square(z)));
  const slope=sub(times(fp(6),z),times(fp(5),square(z)));
  const base=prepare(FIELD,X,DREF,1);
  return {...base,m:add(base.m,times(SLOPE,shape)),md:times(SLOPE,slope),inside:true};
}
function center(row){
  const {x,d}=inputs(row),X=widen(fp(x),RADIUS),D=widen(fp(d),RADIUS);
  const initial=residual(prediction(fp(x),A0,M0,true),row.target);
  const p=compact(X,D);
  check(p.inside&&x===prior.solved.values[4]&&d===prior.solved.values[3]);
  const A=widen(p.a,ROUND),M=widen(p.m,ROUND);
  const J=derivatives(X,A,M);
  const dx=J.map(([gx,ga,gm])=>add(gx,add(times(ga,p.ax),times(gm,p.mx))));
  const dd=J.map(([gx,ga,gm])=>times(gm,p.md));
  const error=J.map(([,ga,gm],i)=>initial[i]+
    (RADIUS*(absUpper(dx[i])+absUpper(dd[i]))+
      ROUND*(absUpper(ga)+absUpper(gm))+B-1n)/B);
  return {A:bounds(A),M:bounds(M),dx:dx.map(bounds),dd:dd.map(bounds),
          error:upper(error),pass:passes(error)};
}
const hull=([a,b],[c,d])=>[a<c?a:c,b>d?b:d];
function sameContextDelta(row,X,D,c){
  const pair=prepare(FIELD,X,D,0);
  const t=sub(X,XREF),p=square(Q),r=div(times(p,t),add(p,square(t)));
  const da=widen(times(BA,r),ROUND),dm=widen(times(BM,r),2n*ROUND);
  const A=hull(A0,widen(c.a,ROUND)),M=widen(hull(pair.m,c.m),ROUND);
  const J=derivatives(X,A,M),Y=prediction(X,A,M,true);
  const terms=J.map(([,ga,gm],i)=>
    times(sub(Y[i],fp(row.target[i])),add(times(ga,da),times(gm,dm))));
  return add(...terms);
}
function control(row,index){
  const {x,d,a,reset,m,s,ref}=inputs(row),X=widen(fp(x),RADIUS),D=widen(fp(d),RADIUS);
  const p=compact(X,D),q=compact(fp(x),fp(d));
  check(!p.inside&&!q.inside,'control entered support');
  const nominal=[rounded(q.a),rounded(q.m)];
  const oldX=prior.tests[index].cases[1];
  check(nominal[0]===oldX.a&&nominal[1]===oldX.m,'X-only replay');
  const costs=(a,m,feedback)=>loss(prediction(X,a,m,feedback),row.target);
  const old=costs(fp(a),D,false);
  const shift=costs(fp(reset),widen(add(fp(m),times(fp(s),sub(D,fp(ref)))),ROUND),false);
  const pair=prepare(FIELD,X,D,0);
  const before=costs(A0,widen(pair.m,ROUND),true);
  const now=costs(widen(p.a,ROUND),widen(p.m,ROUND),true);
  const nominalPair=prepare(FIELD,fp(x),fp(d),0);
  const point=(a,m)=>loss(prediction(fp(x),fp(a),fp(m),true),row.target);
  const change=sub(point(...nominal),point(rounded(nominalPair.a),rounded(nominalPair.m)));
  const matched=sameContextDelta(row,X,D,p);
  check(matched[0]<=change[0]&&matched[1]>=change[1],'point in box');
  return {u:row.input,nominal,pointDelta:bounds(change),sameInputDelta:bounds(matched),
    costs:[old,shift,before,now].map(bounds),overlap:before[1]>=now[0]&&before[0]<=now[1],
    pass:now[1]<old[0]&&now[1]<shift[0],strict:matched[1]<0n};
}
function edges(){
  return [-1,1].flatMap(sign=>[1-2**-16,1,1+2**-16].map(z=>{
    const D=add(DREF,times(fp(sign*z),Q));
    const p=compact(XREF,D),base=prepare(FIELD,XREF,D,1);
    const delta=sub(p.m,base.m),slope=sub(p.md,base.md);
    check(p.inside===(z<1));
    if(z>=1)check(absUpper(delta)===0n&&absUpper(slope)===0n,'edge');
    return {sign,z,inside:p.inside,delta:bounds(delta),slope:bounds(slope)};
  }));
}
function run(doc){
  const known=[doc.baseline_before,...doc.controls_before];
  check(known.length===fields.inputs.length&&known.length===5);
  for(const [i,row] of fields.inputs.entries()){
    const target=i?doc.control_targets[i-1]:doc.point_target;
    check(known[i].input===row.input&&known[i].contexts[1].parameters.join(',')===row.parameters.join(','));
    check(row.target.join(',')===target.join(','));
  }
  const base=center(fields.inputs[0]),boxes=fields.inputs.slice(1).map(control);
  return {schema:'hepta.hcsn.compact-drift.v1',protocol:'8180af436724336a4e3561a940ff030883657031',
    source:SOURCE,operator:'d-compact-c1',field:FIELD,scale:String(scale),
    base,boxes,edges:edges(),pass:base.pass&&boxes.every(b=>b.pass),beatsPair:boxes.every(b=>b.strict)};
}
if(require.main===module){
  const path=process.argv[2]||join(__dirname,'..','window_task_edit_20261230_r3','RESULTS.json');
  process.stdout.write(JSON.stringify(run(JSON.parse(source(path,SOURCE))))+'\n');
}
