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
const {check,fields,decode,prepare,rounded,fp,archive,physical,series,SOURCE,B}=
  Function('require','module','__dirname',kernel.slice(kernel.indexOf('\n'))+
   '\nreturn {check,fields,decode,prepare,rounded,fp,archive,physical,series,SOURCE,B};')
  (require,Object.freeze({}),__dirname);
const sealed=JSON.parse(source(join(__dirname,'route_robust.json'),
  '81c9234bc7f3aa1a7597d6a92ba2ff9862de023d3e2f07ad5970f74451bd3def'));
const SEED='2bfbb4068c46f23629c73a22b2a0e1d7d780bdcd';
const WEIGHTS=sealed.solved.field;
check(WEIGHTS.slice(0,64)===archive.result.field,'prefix');
const PROTOCOL='c05d62e444d330b4b966cc85e95240096a0b023a';
const BASE=[.08,.02,.23,.6,.27,.01,1,6.39,61.68];
const HX='1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6';
const NETWORK='7abc3efaac89f36c60213bca7476bba758da236fd7b7f0e56c5957ed8772150f';
const {abs,sqrt,exp,log,tanh,expm1}=Math;
const invsqrt=1/Math.sqrt(2*Math.PI);
function normal(x) {
  // Compute the smaller tail. Positive central series and continued fraction
  // for the Mills ratio are checked against a separate erfc implementation.
  const z=Math.abs(x);
  let tail;
  if(z>=38)tail=0;
  else if(z>=2.5) {
    let d=0;
    for(let k=z>=6?16:64;k>0;k--) d=k/(z+d);
    tail=invsqrt*Math.exp(-.5*z*z)/(z+d);
  }else {
    let t=z,s=t;
    for(let k=1;k<=36;k++){
      t*=z*z/(2*k+1);
      s+=t;
      if(t<=1e-18)break;
    }
    tail=.5-invsqrt*Math.exp(-.5*z*z)*s;
  }
  return x<0?tail:1-tail;
}


function activeBase(){
  // Scalar value path of FullHX, fixed BASE and away from all blend/singular branches.
  const [r,delta,sigma,alpha,tax,liquidity,m,C,P]=BASE;
  const s2=sigma*sigma,R=r+liquidity,a=(r-delta-s2/2)/s2;
  const z=sqrt(a*a+2*r/s2),zt=sqrt(a*a+2*R/s2);
  const eta=2*r/(s2*(z+a)),gamma=2*r/(s2*eta),s=sigma*sqrt(m),c=C/m,p=P/m;
  const q=p-c/R,discount=exp(-R*m),cost=(1-tax)*C-expm1(-R*m)*q;
  const H=(e,v)=>exp(e)*normal(v);
  function term(y){
    check(abs(z+y)>=.001*(1+z));
    return (normal(y*s)-H(.5*(z-y)*(z+y)*s*s,-z*s))/(z+y);
  }
  const bs=term(-zt)+term(zt),b=(cost/eta+q*discount*(term(-a)+term(a))+(c/R)*bs)
    /(.5*s2*(gamma+1)+alpha/m*bs);
  check(a>=0&&b>0&&delta*b-(1-tax)*C+(alpha*b-P)/m<0&&P>alpha*b&&C>R*alpha*b);
  function A(x,y){
    let result=0;
    for(const u of [y,-y]){
      check(abs(z-u)>=.01*(1+z));
      const e=.5*(z*z-u*u)*s*s;
      const common=H(e+eta*x,-x/s-z*s)-exp(e-gamma*x)*(normal(z*s)-normal(z*s-x/s));
      const pos=H(-(a+u)*x,-x/s+u*s),neg=H(-(a-u)*x,-x/s-u*s);
      result+=(H(-gamma*x,u*s)+common-pos-neg)/(z-u);
    }
    return result;
  }
  function layer(signal,ref){
    const asset=b*exp(ref)*exp(.08*tanh(signal)),x=log(asset/b);
    check(x>=.36&&x<.60,'fixed continuation');
    let equity=b*exp(x)-delta*b/(z*s2)*exp(-gamma*x)/(gamma+1);
    equity-=cost/(z*s2)*(1/eta-expm1(-gamma*x)/gamma);
    equity+=(discount*q*A(x,a)-(alpha*b/m-c/R)*A(x,zt))/(z*s2);
    const risk=H((-a+zt)*x,-x/s-zt*s)+H((-a-zt)*x,-x/s+zt*s);
    const hit=normal(-x/s-a*s)+H(-2*a*x,-x/s+a*s);
    const call=equity/(equity+b),d=.5*(call-risk)-.1;
    check(equity>=0&&risk>=0&&risk<=1&&hit>=0&&hit<=1&&d>=0,'physical');
    return {asset,boundary:b,x,d,equity,call,risk,hit};
  }
  return layer;
}
const layer=activeBase();
const mid=q=>Number(q[0]+q[1])/(2*Number(B));
function project(u){
  const lower=layer(u,.45);
  const [M,J]=physical(...[lower.x,.85,lower.d,.8,.2,1.2].map(fp)).map(mid);
  const signal=.6*u+(.4*M+.25*J+.2*lower.x)-.35;
  return {u,lower,M,J,signal,upper:layer(signal,.5)};
}
function audit(doc){
  return [doc.baseline_before,...doc.controls_before].map((v,i)=>{
    const p=project(v.input),[a,b]=v.contexts;
    check(a.financial_parameters.join(',')===BASE.join(',')&&b.financial_parameters.join(',')===BASE.join(','));
    const errors=[p.lower.x-a.parameters[0],p.lower.d-a.parameters[2],
                  p.M-a.renewal.outputs.m,p.J-a.renewal.outputs.j,
                  p.upper.x-b.parameters[0],p.upper.d-b.parameters[2]];
    check(errors.every(r=>abs(r)<=1e-10)&&p.u===fields.inputs[i].input,'old projection');
    return {u:p.u,errors};
  });
}
const names=['original','shift','pair','robust'],tol=1e-12;
const cost=(a,b)=>((a[0]-b[0])**2+(a[1]-b[1])**2)/2;
function result({x,d},name){
  let a=.85,mu=d;
  if(name==='shift'){
    const [reset,m,s,r]=decode(fields.methods[0].f64le);
    a=reset;mu=m+s*(d-r);
  }else if(name==='pair'||name==='robust'){
    const p=prepare(WEIGHTS,fp(x),fp(d),name==='pair'?0:3);
    a=rounded(p.a);mu=rounded(p.m);
  }
  if(!(x>=.25&&x<=1.25&&a>=.5&&a<=1.25&&abs(mu)<.6))return {a,mu,value:null};
  const tail=[.8,.2,1.2].map(fp);
  if(name==='original'||name==='shift'){
    check(mu>=0,'constant range');
    return {a,mu,value:physical(fp(x),fp(a),fp(mu),...tail).map(mid)};
  }
  const v=series(fp(x),fp(a),...tail);
  return {a,mu,value:v.evaluate(v.match(fp(mu))).value.map(mid)};
}
function score(u,center=false){
  const p=project(u),{x,d}=p.upper;
  const target=center?[.43,.16]:[.43+.10*(u-.2),.16+.05*(u-.2)];
  const models=names.map(name=>({name,...result(p.upper,name)}));
  check(models[0].value!==null);
  for(const r of models){
    r.loss=r.value?cost(r.value,target):1;
    r.distortion=r.value?cost(r.value,models[0].value):1;
    if(center)r.pass=target.map((v,i)=>r.value!==null&&abs(r.value[i]-v)<=1e-10);
  }
  const group=center?'center':u<-.6?'left':u>.8?'right':'inside';
  const out={...p,group,target,models};
  if(center){
    const [,,s,dr,xr]=decode(WEIGHTS);
    check(s===-8);
    out.offset=[x-xr,d-dr];
    out.inBox=out.offset.every(t=>abs(t)<=1e-8);
  }
  return out;
}
function summary(rows){
  const average=(a,k)=>a.reduce((z,r)=>z+r[k],0)/a.length;
  const moments=(a,k)=>a.length?{mean:average(a,k),max:Math.max(...a.map(t=>t[k]))}:null;
  return names.map((name,i)=>{
    const results=rows.map(v=>v.models[i]),valid=results.filter(r=>r.value);
    const changes=rows.map(v=>v.models[3].loss-v.models[i].loss);
    const wins=changes.filter(t=>t< -tol).length,losses=changes.filter(t=>t>tol).length;
    return {name,count:rows.length,rejections:rows.length-valid.length,
      validLoss:moments(valid,'loss'),validDistortion:moments(valid,'distortion'),
      loss:moments(results,'loss'),distortion:moments(results,'distortion'),
      robustComparison:{wins,losses,unresolved:rows.length-wins-losses}};
  });
}
function run(doc){
  const prior=audit(doc);
  const bytes=SEED.slice(0,32).match(/../g).map(x=>parseInt(x,16));
  const rows=bytes.map((b,i)=>score(-1+(i+(b+.5)/256)/8));
  check(rows.length===16&&rows.every(t=>!prior.some(p=>p.u===t.u)));
  const pressure=[-.0000001,0,.0000001].map(x=>score(.2+x,true));
  const summaries={all:summary(rows)};
  for(const label of ['inside','left','right']){
    summaries[label]=summary(rows.filter(t=>t.group===label));
  }
  const [,,pair,robust]=summaries.all;
  const delta=robust.loss.mean-pair.loss.mean;
  return {schema:'hepta.hcsn.compensation-panel.v1',protocol:PROTOCOL,source:SOURCE,
    seal:SEED,base:BASE,financial:HX,network:NETWORK,tol,prior,rows,pressure,summaries,delta,
    pass:robust.rejections===0&&delta< -tol};
}
if(require.main===module){
  const path=process.argv[2]||join(__dirname,'..','window_task_edit_20261230_r3','RESULTS.json');
  process.stdout.write(JSON.stringify(run(JSON.parse(source(path,SOURCE))))+'\n');
}
