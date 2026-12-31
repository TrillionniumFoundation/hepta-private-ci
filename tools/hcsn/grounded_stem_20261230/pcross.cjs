"use strict";
const check=(b,m)=>{if(!b)throw Error(m)};
const range=n=>Array.from({length:n},(_,i)=>i), digits=range(10), levels=range(8);
const min=(a,b)=>a<b?a:b, pos=a=>a>0n?a:0n, sum=a=>a.reduce((x,y)=>x+y,0n);
const gcd=(a,b)=>b?gcd(b,a%b):a;
const lcm=a=>a.reduce((x,y)=>x/gcd(x,y)*y,1n);
const prob=(a,b)=>Number(a)/Number(b);
function source(plan,get){
 const D=get('margin_dev_results.json'),T=get('margin_transfer_results.json'),G=get('group_risk_gsc_results.json');
 function panel(f){
   let bins=plan.levels.map(k=>f(k).true_by_pred_then_reject.map(row=>{
     check(row.length===11&&row.every(x=>Number.isSafeInteger(x)&&x>=0),'shape');
     return row.map(BigInt);
   }));
   const totals=bins[0].map(sum), scale=lcm(totals);
   for(let k of levels)for(let i of digits){
     check(sum(bins[k][i])===totals[i]&&totals[i]>0n,'denominator');
     if(k)for(let j of digits)check(bins[k][i][j]<=bins[k-1][i][j],'nested');
   }
   return {bins,totals,scale};
 }
 return {USPS:panel(k=>D.routes[k].visual),UCI:panel(k=>T.routes[k].visual),
         A0:panel(k=>D.routes[k].audio),A1:panel(k=>T.routes[k].audio),GSC:panel(k=>G.audio[k])};
}
// The controller sees only [digit, unanimous (0/1), minimum gap (per mille)] from each reader.
function proposal(plan,table,img,sound){
 for(const x of [img,sound])check(Array.isArray(x)&&x.length===3&&x.every(Number.isSafeInteger)&&
   x[0]>=-1&&x[0]<=9&&x[1]>=0&&x[1]<=1&&x[2]>=0&&x[2]<=1000,'features');
 const d=img[0];
 if(d<0||sound[0]!==d)return -1;
 const [i,a]=table[d];
 const ok=(row,k,threshold)=>k===0||(row[1]===1&&row[2]>=threshold[k]);
 return levels.includes(i)&&levels.includes(a)&&ok(img,i,plan.image)&&ok(sound,a,plan.audio)?d:-1;
}
function scenario(v,a){
 const L=v.scale*a.scale;
 function column(d,u,w){
   let x=0n,y=0n,e=0n,g=0n,raw=[0n,0n,0n];
   const m=[],p=[],q=[];
   for(const i of digits){
     p.push(v.bins[u][i][d]*(L/v.totals[i]));
     q.push(a.bins[w][i][d]*(L/a.totals[i]));
     m.push(min(p[i],q[i]));
   }
   for(const i of digits)for(const j of digits){
     const hi=min(p[i],q[j]),z=p[i]*q[j]/L;
     raw[i!==j?2:i===d?0:1]+=v.bins[u][i][d]*a.bins[w][j][d];
     if(i!==j){e+=z;g+=hi;}
     else if(i!==d){x+=z;y+=hi;}
   }
   const c=p[d]*q[d]/L,h=p[d]+q[d]-L;
   m[d]=h;
   return {u,w,x,y,e,g,c,h,m,raw};
 }
 let B=digits.map(d=>levels.flatMap(u=>levels.map(w=>column(d,u,w))));
 return {L,B};
}
function payoff(scene,table,k,b,loss){
 const {B,L}=scene,cols=table.map(([u,w],d)=>B[d][8*u+w]);
 const agg=z=>sum(cols.map(c=>c[z]));
 const C=agg('c'),E=agg('e'),X=agg('x'),Y=agg('y'),G=agg('g');
 const H=sum(digits.map(i=>pos(sum(cols.map(col=>col.m[i])))));
 const F=sum(cols.map(c=>pos(c.h)));
 const score=(b-k)*(9n*C-loss*(9n*X+E))+k*(9n*H-loss*(9n*Y+G));
 return {score,show:{full_pairs:range(3).map(i=>Number(sum(cols.map(col=>col.raw[i])))),
    by_digit_milli:cols.map(c=>Math.round(prob(c.c*1000n,L))),
    supported:cols.filter(c=>c.c>0n).length,
    floor_min:prob(cols.map(c=>(b-k)*c.c+k*pos(c.h)).reduce(min),b*L),
    product:[prob(C,10n*L),prob(X,10n*L),prob(E,90n*L)],
    extreme:[prob(F,10n*L),prob(Y,10n*L),prob(G,90n*L)],
    utility:[prob(9n*C-loss*(9n*X+E),90n*L),prob(score,90n*L*b),prob(9n*H-loss*(9n*Y+G),90n*L)]}};
}
// max_mask max_table factorizes over proposed digits conditional on the mask.
function fit(scene,k,b,loss,floor,single=false){
 const {L,B}=scene;
 const eligible=B.map(cols=>cols.filter(c=>((b-k)*c.c+k*pos(c.h))*1000n>=floor*b*L));
 check(eligible.every(t=>t.length),'floor infeasible');
 let top=null,rule=null;
 if(single){
   for(const c of eligible[0]){
     if(!eligible.every(t=>t.some(x=>x.u===c.u&&x.w===c.w)))continue;
     const z=digits.map(()=>[c.u,c.w]),r=payoff(scene,z,k,b,loss).score;
     if(top===null||r>=top){top=r;rule=z;}
   }
 }else{
   for(let mask=0;mask<(k?1024:1);mask++){
     const on=digits.filter(i=>(mask>>i)&1);
     let total=0n,t=[];
     for(let cols of eligible){
       let seen=null,choice=null;
       for(let c of cols){
         let s=(b-k)*(9n*c.c-loss*(9n*c.x+c.e))+k*(9n*sum(on.map(i=>c.m[i]))-loss*(9n*c.y+c.g));
         if(seen===null||s>=seen){seen=s;choice=[c.u,c.w];}
       }
       total+=seen;t.push(choice);
     }
     if(top===null||total>top){top=total;rule=t;}
   }
 }
 check(rule&&payoff(scene,rule,k,b,loss).score===top,'optimizer');
 return rule;
}
function run(plan,get){
 const src=source(plan,get);
 const [k,b]=plan.contamination.map(BigInt),cost=BigInt(plan.loss),floor=BigInt(plan.coverage_per_thousand);
 const ref=scenario(src.USPS,src.A0);
 const table=level=>digits.map(()=>[level,level]);
 const weights={main:table(4),vote:table(1),medium:table(3),
    uniform:fit(ref,k,b,cost,floor,true),product:fit(ref,0n,b,cost,floor),
    unconstrained:fit(ref,k,b,cost,0n),robust:fit(ref,k,b,cost,floor)};
 const panels={};
 for(let v of ['USPS','UCI'])for(let a of ['A0','A1','GSC']){
    let sc=scenario(src[v],src[a]),scores={};
    for(let name of plan.variants)scores[name]=payoff(sc,weights[name],k,b,cost).show;
    panels[v+'_'+a]=scores;
 }
 const z=panels.UCI_A1;
 const checks=[z.robust.supported===10,z.robust.product[2]<z.vote.product[2],z.robust.utility[1]>z.main.utility[1]];
 return {schema:'pcross.v1',weights,checks,pass:checks.every(Boolean),panels};
}
module.exports={source,proposal,scenario,payoff,fit,run};
if(require.main===module){
 const fs=require('node:fs'),path=require('node:path');
 const get=n=>JSON.parse(fs.readFileSync(path.join(__dirname,n),'utf8'));
 console.log(JSON.stringify(run(get('pcross_plan.json'),get),null,2));
}
