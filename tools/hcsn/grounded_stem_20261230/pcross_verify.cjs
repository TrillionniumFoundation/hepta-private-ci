"use strict";
const D=Array.from({length:10},(_,i)=>i),K=D.slice(0,8),S=x=>x.reduce((a,b)=>a+b,0);
function ok(t,s){if(!t)throw Error(s);}
function small(){
 // All integral size-four marginals in four bins. 0=correct; 1,2=wrong; 3=reject.
 let rows=[],A=new Map();
 for(let t=0;t<256;t++){
   const z=[0,1,2,3].map(i=>(t>>(2*i))&3),key=[...z].sort().join('');
   if(!A.has(key))A.set(key,[...z].sort());
   rows.push({z,key});
 }
 let pairs=0;
 for(const [ka,a] of A){
   const best=new Map();
   for(const {z,key} of rows){
     const same=S(z.map((v,i)=>+(v===0&&a[i]===0))),bad=S(z.map((v,i)=>+(v===a[i]&&v>0&&v<3)));
     best.set(key,Math.min(best.get(key)??Infinity,same-10*bad));
   }
   for(const [kb,b] of A){
     let w=S([1,2].map(x=>Math.min(a.filter(t=>t===x).length,b.filter(t=>t===x).length)));
     let c=Math.max(0,a.filter(t=>t===0).length+b.filter(t=>t===0).length+w-4);
     ok(best.get(kb)===c-10*w,"transport");pairs++;
   }
 }
 return pairs;
}
function run(p,get,L,R,E,H){
 const src=L.source(p,get),out={pair_tables:small(),exact_grid:0,old_counts:0,states:0,third:0,ood:{}};
 const uniform=k=>D.map(()=>[k,k]);
 for(const [i,j,n] of [["USPS","A0","margin_dev_results.json"],["UCI","A1","margin_transfer_results.json"]]){
   const scene=L.scenario(src[i],src[j]),old=get(n);
   for(let k of K){
     const r=old.routes[p.levels[k]],a=L.payoff(scene,uniform(k),1n,4n,10n).show.full_pairs;
     ok(a.join(',')===[r.same.correct,r.same.wrong,r.conflict.false_release].join(','),"legacy");out.old_counts++;
   }
 }
 const ref=L.scenario(src.USPS,src.A0);
 const restricted={L:ref.L,B:ref.B.map((cols,i)=>cols.slice(0,i<8?2:1))};
 const optimum=L.fit(restricted,1n,4n,10n,0n);
 const top=L.payoff(ref,optimum,1n,4n,10n).score;
 for(let j=0;j<256;j++){
   const rule=D.map((_,i)=>[0,(j>>i)&1]);
   ok(L.payoff(ref,rule,1n,4n,10n).score<=top,"global selection");out.exact_grid++;
 }
 const gsc=get("group_risk_gsc_results.json");
 for(let name of ["USPS","UCI"]){
   const s=L.scenario(src[name],src.GSC);
   const mass=p.levels.map(t=>gsc.audio[t].other_accepted);
   const bins=mass.map((x,k)=>x-(mass[k+1]||0));
   ok(bins.every(x=>x>=0),"other");
   for(let k of K){
     const a=L.payoff(s,uniform(k),1n,4n,10n).show.full_pairs;
     const z=gsc.panels[name.toLowerCase()][p.levels[k]];
     ok(a.join(',')===[z.matched_correct,z.matched_wrong,z.false_release].join(','),"GSC");out.old_counts++;
   }
   out.ood[name]={};
   for(let [rule,t] of Object.entries(R.weights)){
     let lo=0,hi=0;
     for(let k of K){
       const counts=t.map(([v,a],d)=>k<a?0:S(src[name].bins[v].map(row=>Number(row[d]))));
       lo+=Math.min(...counts)*bins[k];
       hi+=Math.max(...counts)*bins[k];
     }
     out.ood[name][rule]=[lo,hi];
   }
   const q=gsc.panels[name.toLowerCase()].main;
   ok(q.unknown_false>=out.ood[name].main[0]&&q.unknown_false<=out.ood[name].main[1],"OOD bounds");
 }
 const levels=(den,values)=>[...D,-1].flatMap(d=>K.map(i=>[d,+(i>0),Math.max(0,values[i])]));
 const vis=levels(0,p.image),sound=levels(0,p.audio),table=R.weights.robust;
 for(let x of vis)for(let y of sound){
   const d=x[0];
   const a=p.image.indexOf(x[1]?x[2]:-1),b=p.audio.indexOf(y[1]?y[2]:-1);
   let expected=d>=0&&y[0]===d&&a>=table[d][0]&&b>=table[d][1]?d:-1;
   ok(L.proposal(p,table,x,y)===expected,"readout");
   out.states++;
   if(d===y[0])for(let z of sound){
     const c=p.audio.indexOf(z[1]?z[2]:-1),t=E.weights;
     const w=d>=0&&a>=t[d][0]&&b>=t[d][1]&&c>=t[d][2]&&z[0]===(d+5)%10?d:-1;
     ok(H.challenge(p,L,t,x,y,z)===w,"extra");out.third++;
   }
 }
 for(let v of ["USPS","UCI"])for(let a of ["A0","A1","GSC"]){
   let acc=[0,0,0],t=E.weights;
   for(let d of D)for(let i of D)for(let j of D){
     const [b,c,h]=t[d];
     const k=(j+5)%10;
     acc[i!==j?2:i===d?0:1]+=Number(src[v].bins[b][i][d]*src[a].bins[c][j][d]*src[a].bins[h][k][(d+5)%10])/Number(src[a].totals[k]);
   }
   ok(acc.every((n,i)=>Math.abs(n-E.panels[v+"_"+a].shift5.normalized[i])<1e-7),"triple product");
 }
 return out;
}
module.exports={run};
if(require.main===module){
 const fs=require("node:fs"),path=require("node:path"),get=n=>JSON.parse(fs.readFileSync(path.join(__dirname,n),"utf8"));
 console.log(JSON.stringify(run(get("pcross_plan.json"),get,require("./pcross.cjs"),
    get("pcross_results.json"),get("pcross_extra.json"),require("./pcross_extra.cjs")),null,2));
}
