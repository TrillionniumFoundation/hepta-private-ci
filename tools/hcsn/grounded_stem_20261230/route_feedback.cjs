#!/usr/bin/env node
'use strict';
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
function load(path,digest) {
  const b=readFileSync(path);
  if(createHash('sha256').update(b).digest('hex')!==digest)throw Error(path);
  return b.toString('utf8');
}
const src=load(join(__dirname,'route_shift.cjs'),
  '03218a978c211b063ea61f69c81a37603495533d96294458b0ef7799284bcdb5');
const {check,fp,add,sub,times,div,expNeg,square,sqrt,cdf,physical,scale,
       bounds,absUpper,densityAtZero,decode,SOURCE,B}=Function('require','module',
  src.slice(src.indexOf('\n'))+
  '\nreturn {check,fp,add,sub,times,div,expNeg,square,sqrt,cdf,physical,scale,'+
  'bounds,absUpper,densityAtZero,decode,SOURCE,B};')(require,Object.freeze({}));
const fields=JSON.parse(load(join(__dirname,'route_shift.json'),
  '48f5f745307d1a72aa17c090e4ac7c7c8c35b058ed67b905a02e71a1988a6bdf'));
const V=fp(.6),ONE=fp(1),ZERO=fp(0);
const complement=w=>sub(ONE,w);
const midpoint=w=>Number(w[0]+w[1])/(2*Number(B));
function series(x,a,sigma,h,T) {
  const s2=square(sigma);
  const E=y=>expNeg(div(times(times(fp(2),V),y),s2));
  const terms=[];
  for(let j=0;j<6;j++){
    const y=add(x,times(a,fp(j))),t=sub(T,times(h,fp(j))),d=times(sigma,sqrt(t));
    const p=div(add(y,times(V,t)),d),r=div(sub(times(V,t),y),d);
    const e=E(y);
    const m=add(cdf(sub(ZERO,p)),times(e,cdf(r)));
    const f=div(times(times(y,densityAtZero),expNeg(div(square(p),fp(2)))),times(t,d));
    terms.push({e,m,f});
  }
  check(sub(T,times(fp(6),h))[1]<=0n);
  const ex=E(x),ea=E(a);
  function evaluate(alpha) {
    const inverse=e=>div(ONE,add(alpha,times(complement(alpha),e)));
    const initial=inverse(ex),reset=inverse(ea);
    const wx=times(alpha,initial),wa=times(alpha,reset);
    let c=initial,m=ZERO,j=ZERO,mm=ZERO,jj=ZERO,dm=ZERO,dj=ZERO;
    const dx=times(complement(ex),initial),da=times(complement(ea),reset);
    for(let k=0;k<terms.length;k++){
      const z=terms[k],G=times(c,z.m),F=times(c,z.f);
      m=add(m,G);j=add(j,F);
      const deriv=add(dx,times(fp(k),da));
      dm=sub(dm,times(G,deriv));dj=sub(dj,times(F,deriv));
      const held=add(wx,div(complement(wx),z.e));
      mm=add(mm,times(held,z.m));jj=add(jj,times(held,z.f));
      c=times(c,reset);
    }
    return {value:[m,j],derivative:[dm,dj],held:[mm,jj],wx,wa};
  }
  function match(d){
    check(d[0]>-V[0]&&d[1]<V[0]);
    const w=div(add(V,d),times(fp(2),V)),z=times(w,ex);
    return div(z,add(z,complement(w)));
  }
  return {evaluate,match};
}
function targetRoot(inputs){
  const row=inputs[0],p=row.parameters;
  const kernel=series(...[p[0],p[1],...p.slice(3)].map(fp));
  const [target,other]=row.target.map(fp);
  const evalPoint=x=>kernel.evaluate(fp(x)).value;
  const endpoints=[0,1].map(evalPoint);
  const possible=endpoints[0][0][0]>target[1]&&endpoints[1][0][1]<target[0];
  const out={possible,endpoints:endpoints.map(t=>t.map(bounds)),steps:0};
  if(!possible)return out;
  let l=0,r=1;
  for(let i=0;i<54;i++){
    const a=(l+r)/2;
    if(a===l||a===r)break;
    const m=evalPoint(a)[0];
    if(m[0]>target[1])l=a;
    else if(m[1]<target[0])r=a;
    else if(midpoint(m)>row.target[0])l=a;
    else r=a;
    out.steps++;
  }
  const alpha=(l+r)/2,left=alpha-1e-9,right=alpha+1e-9;
  check(left>0&&right<1);
  const L=evalPoint(left),R=evalPoint(right),chosen=evalPoint(alpha);
  const bracket=L[0][0]>target[1]&&R[0][1]<target[0];
  return {...out,alpha,left,right,L:L.map(bounds),R:R.map(bounds),
    stored:chosen.map(bounds),bracket,
    excludes_current:bracket&&(R[1][0]>other[1]||L[1][1]<other[0])};
}

function run(doc){
  check(fields.source_sha256===SOURCE);
  const [reset,d0,slope,anchor]=decode(fields.methods[0].f64le);
  const contexts=[doc.baseline_before,...doc.controls_before];
  const comparison=['prior','shift'].map(mode=>{
    const rows=fields.inputs.map(({parameters,input,target},i)=>{
      const p=contexts[i].contexts[1].parameters;
      check(JSON.stringify(parameters)===JSON.stringify(p)&&input===contexts[i].input);
      check(JSON.stringify(target)===JSON.stringify(i?doc.control_targets[i-1]:doc.point_target));
      const [x,a,d,sigma,h,T]=p;
      const m=mode==='prior'?d:d0+slope*(d-anchor),dist=mode==='prior'?a:reset;
      const fixed=[sigma,h,T].map(fp);
      const kernel=series(fp(x),fp(dist),...fixed);
      const alpha=kernel.match(fp(m));
      check(alpha[0]>0n&&alpha[1]<B,'mixture');
      const {value,derivative,held,wx,wa}=kernel.evaluate(alpha);
      const drift=times(V,sub(times(fp(2),wx),ONE));
      check(drift[0]<=fp(m)[0]&&fp(m)[0]<=drift[1],'drift match');
      const ref=physical(fp(x),fp(dist),fp(m),...fixed);
      const old=physical(...p.map(fp));
      const loss=q=>div(add(...q.map((v,j)=>square(sub(v,fp(target[j]))))),fp(2));
      const change=value.map((t,j)=>sub(t,ref[j]));
      const before=loss(old);
      function score(q){
        const after=loss(q);
        const pass=i?after[1]<before[0]:q.every((v,j)=>absUpper(sub(v,fp(target[j])))*10n**10n<=B);
        return {value:q.map(bounds),loss:bounds(after),pass};
      }
      const held_higher=value.every((t,j)=>held[j][0]>t[1]);
      const decreasing=derivative.every(t=>t[1]<0n);
      return {input,dist,m,alpha:bounds(alpha),wx:bounds(wx),wa:bounds(wa),
        old:score(old),constant:score(ref),feedback:score(value),held:score(held),
        derivative:derivative.map(bounds),change:change.map(bounds),held_higher,decreasing};
    });
    const summary={};
    for(const label of ['constant','feedback','held']){
      summary[label]={point:rows[0][label].pass,controls:rows.slice(1).filter(r=>r[label].pass).length};
    }
    return {mode,rows,summary,negative_control:rows.every(r=>r.held_higher&&r.decreasing)};
  });
  return {schema:'hepta.hcsn.feedback.v1',protocol:'d81a2e1c887c39bb70ffe2189027cf828d6f3b7f',
    source:SOURCE,scale:String(scale),v:.6,comparison,root:targetRoot(fields.inputs)};
}
if(require.main===module){
  const path=process.argv[2]||join(__dirname,'..','window_task_edit_20261230_r3','RESULTS.json');
  process.stdout.write(JSON.stringify(run(JSON.parse(load(path,SOURCE))))+'\n');
}
