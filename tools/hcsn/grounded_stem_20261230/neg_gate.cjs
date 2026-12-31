'use strict';
const {plan,read,split,check,good,vote,init}=require('./sv_form.cjs');
const {sha,pin,digest}=require('./gsm_edit.cjs');
const fit=require('./sv_fit.json');
const guards=['pooled','plug','one','robust','confidence','every'];
const codes=['base','stream',...guards,...guards.map(k=>'global_'+k)];
const choose=(i,w)=>w[4+(i>>4)][i%16],addr=x=>16*(x.row-4)+x.col;
const cell=()=>Array.from({length:64},()=>new Map());
function tag(x){
  const [[a,b],[c,d]]=x.ops,A=BigInt(a)*BigInt(d),B=BigInt(c)*BigInt(b);
  const integer=x.ops.every(t=>t[1]===1),order=A>=B,div=A>0n&&B>0n&&(A%B===0n||B%A===0n);
  return 4*Number(integer)+2*Number(order)+Number(div);
}
function training(raw){
  check(sha(raw)===pin,'source');
  return raw.trimEnd().split('\n').map(l=>{
    const {question,answer}=JSON.parse(l);
    return [plan(...split(question)),Number(answer.split('####').at(-1).replace(/,/g,''))];
  });
}
function observations(xs,table){
  const T=cell();
  for(const x of xs){
    if(!x||vote(x,table)===vote(x,init))continue;
    const i=addr(x),t=tag(x);
    T[i].set(t,(T[i].get(t)||0)+1);
  }
  return T;
}
function feedback(examples,table){
  const source=cell();
  for(const [x,y] of examples){
    if(!x||vote(x,table)===vote(x,init))continue;
    const i=addr(x),t=tag(x);
    if(!source[i].has(t))source[i].set(t,{n:0,win:0,loss:0});
    const g=source[i].get(t);
    g.n++;g.win+=vote(x,table)===y;g.loss+=vote(x,init)===y;
  }
  return source;
}
function stats(s,t,d){
  let n=0,miss=0,plug=0,one=0,variance=0,total=0,gain=0,worst=1;
  for(const g of s.values()){total+=g.n;gain+=g.win-g.loss}
  for(const [key,m] of t){
    n+=m;
    const g=s.get(key);
    if(!g){miss+=m;worst=-1;continue}
    const z=g.win-g.loss,e=z/g.n;
    plug+=m*e;
    const diff=g.win?2:g.n>g.loss?1:0;
    one+=m*((z-diff)/g.n);
    variance+=m*m/g.n;
    worst=Math.min(worst,e);
  }
  const rad=Math.sqrt(2*Math.log(64*15*d/0.05)*variance);
  const supported=n-miss;
  return {n,miss,pooled:total?n*gain/total:-n,plug:plug-miss,one:one-miss,
    robust:(31*plug-supported)/32-miss,confidence:Math.max(-supported,plug-rad)-miss,every:n*worst};
}
function gate(sources,xs,table=fit.stream){
  check(good(table),'candidate');
  const scores=observations(xs,table),models={base:init,stream:table};
  const S=sources.map(x=>feedback(x,table));
  const report={sources:S.length,changed:0,missing:0,cells:0,accepted:{},active:{}};
  const sum=S.map(()=>Object.fromEntries(guards.map(k=>[k,0])));
  for(const m of guards){
    models[m]=init.map(r=>r.slice());report.accepted[m]=0;report.active[m]=0;
  }
  for(const [i,t] of scores.entries()){
    if(!t.size)continue;
    const z=S.map(s=>stats(s[i],t,S.length));
    report.cells++;report.changed+=z[0].n;
    for(const [key,m] of t)if(S.some(s=>!s[i].has(key)))report.missing+=m;
    for(const m of guards){
      for(const [j,r] of z.entries())sum[j][m]+=r[m];
      if(z.every(a=>a[m]>1e-9)){
        models[m][4+(i>>4)][i%16]=choose(i,table);
        report.accepted[m]++;report.active[m]+=z[0].n;
      }
    }
  }
  report.global={};
  for(const m of guards){
    const keep=sum.every(s=>s[m]>1e-9);
    models['global_'+m]=keep?table:init;
    report.global[m]=keep;
  }
  check(Object.values(models).every(good),'domain');
  const pred=xs.map(x=>codes.map(m=>vote(x,models[m])));
  return {models,report,pred,hash:digest({models,report,pred})};
}
module.exports={training,gate,stats,codes,guards,observations,feedback,tag};
