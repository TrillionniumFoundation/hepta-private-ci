"use strict";
const {L,A,B,F,need,seq,size,U}=require("./unknown_bound.cjs");
const cut=Math.sqrt(Math.log(1920/.05)/2);
const sum=x=>x.reduce((s,v)=>s+v,0);
function tv(v,w){
    const freq=a=>a.flatMap(([n,x,y])=>[n-x,x-y,y].map(z=>z/size(a)));
    const q=freq(w);
    return .5*sum(freq(v).map((x,i)=>Math.abs(x-q[i])));
}
function lossGain(p,q,y,k){
    return k?(p-q)*(p+q-2*y):(y?Math.log(q)-Math.log(p):Math.log1p(-q)-Math.log1p(-p));
}
function local(q,v,c){
    let a=0,z=0,e=0;
    for(let j=1;j<=3;j++){
        let low=Infinity,eff=Infinity;
        for(const w of v)for(let h=0;h<2;h++)for(let k=0;k<2;k++){
            let g=0,s=0,t=0;
            for(let i=4*c;i<4*c+4;i++){
                const p=q[0][i][h]/U,r=q[j][i][h]/U;
                const b=lossGain(p,r,0,k),d=lossGain(p,r,1,k)-b,n=w[i][0];
                g+=n*b+w[i][h+1]*d;s+=n*Math.abs(d);t+=n*d*d;
            }
            low=Math.min(low,t?g/Math.sqrt(t):0);
            eff=Math.min(eff,t?s*s/t:0);
        }
        if(low>z){a=j;z=low;e=eff}
    }
    return {a,z,e};
}
function score(q,v,seed,plan){
    const prior=q[0],next=seq(32,i=>q[plan[i>>2]][i]);
    const base=L.measure(prior,seed),ret=L.measure(next,seed);
    if(!ret.every((x,h)=>x.brier-base[h].brier<=.001))return null;
    const ranges=seq(2,h=>seq(2,k=>{
        const g=prior.flatMap((r,i)=>[0,1].map(y=>lossGain(r[h]/U,next[i][h]/U,y,k)));
        return Math.max(...g)-Math.min(...g);
    }));
    const radii=[];
    for(const w of v){
        const p=L.measure(prior,w),r=L.measure(next,w);
        let radius=1;
        for(let h=0;h<2;h++){
            const gain=["nll","brier","ece"].map(k=>p[h][k]-r[h][k]);
            if(!(gain[0]>0&&gain[1]>0&&gain[2]>=0))return null;
            for(let i=0;i<3;i++)radius=Math.min(radius,Math.max(gain[i]-1e-10,0)/(i===2?4:ranges[h][i]));
        }
        radii.push(radius);
    }
    return {plan,radii,radius:Math.min(...radii)};
}
// All arguments were frozen or settled before the target window.
function decide(q,v,prev,seed){
    const picks=seq(8,c=>local(q,v,c));
    function best(directions){
        let best=null;
        const active=seq(8,i=>i).filter(i=>directions[i]);
        for(let mask=1;mask<2**active.length;mask++){
            const plan=Array(8).fill(0);
            active.forEach((c,i)=>{if((mask>>i)&1)plan[c]=directions[c]});
            const r=score(q,v,seed,plan);
            if(r&&(!best||r.radius>best.radius))best=r;
        }
        return best;
    }
    const pool=[1,2,3].map(i=>best(Array(8).fill(i))).filter(Boolean);
    const common=pool.sort((a,b)=>b.radius-a.radius)[0]??null;
    const mixed=best(picks.map(t=>t.a));
    const sensitivity=best(picks.map(t=>t.z>cut?t.a:0));
    const last=v.map((w,i)=>tv(w,prev[i]));
    const via=bound=>common&&common.radii.every((r,i)=>r>bound[i])?common:null;
    return {picks,last,plans:{common,mixed,sensitivity,one:via(v.map(w=>1/size(w))),historical:via(last)}};
}
function checkOne(q,exits,plan){
    const old=q[0],newer=seq(32,i=>q[plan[i>>2]][i]);
    let replacements=0;
    // Try every single observation substitution, including a change of address.
    const row=(x,j)=>[x,+(j>0)*x,+(j===2)*x];
    for(const w of exits){
        for(let i=0;i<96;i++){
            const [n,x,y]=w[Math.floor(i/3)];
            if(![n-x,x-y,y][i%3])continue;
            for(let j=0;j<96;j++){
                if(i===j)continue;
                const a=Math.floor(i/3),b=Math.floor(j/3);
                const shift=w.slice();
                for(const [t,id,d] of [[a,i,-1],[b,j,1]]){
                    const r=row(d,id%3);shift[t]=shift[t].map((v,k)=>v+r[k]);
                }
                const p=L.measure(old,shift),r=L.measure(newer,shift);
                need(r.every((v,h)=>v.nll<p[h].nll&&v.brier<p[h].brier&&v.ece<=p[h].ece),"witness");
                replacements++;
            }
        }
    }
    return replacements;
}
function run(){
    const totals={},records=[];let n=0,first=0,replacements=0;
    for(const name of Object.keys(A).sort()){
        const seed=A[name].train.state.position;
        let feedback=B[name].by,prev=[feedback,feedback],arms=[seed,seed,seed],v=null;
        for(let t=0;t<3;t++){
            const q=[seed,...arms].map(L.table);
            const chosen=t?decide(q,v,prev,seed):null;
            if(chosen?.plans.one)replacements+=checkOne(q,v,chosen.plans.one.plan);
            const next=arms.map((w,j)=>L.merge(w,feedback,j));
            // Only here is the target panel supplied.
            const panel=F[name].outcomes[t],future=[panel.actual,panel.unique];
            n+=size(panel.actual);
            if(!chosen)first+=size(panel.actual);
            else{
                const drift=v.map((w,i)=>tv(w,future[i]));
                const actual={};
                for(const [k,x] of Object.entries(chosen.plans)){
                    const r=totals[k]??={offered:0,passed:0,failed:0,inside:0};
                    if(!x)continue;
                    const pass=!!score(q,future,seed,x.plan);
                    const inside=x.radii.every((z,i)=>z>drift[i]);
                    need(!inside||pass,"bound");
                    r.offered++;r.passed+=+pass;r.failed+=+!pass;r.inside+=+inside;
                    actual[k]=pass;
                }
                records.push({name,phase:t+1,chosen,drift,actual});
            }
            prev=v??prev;v=future;feedback=panel.actual;arms=next;
        }
    }
    return {n,first,eligible:n-first,replacements,cut,totals,records,productionWrites:0};
}
module.exports={run,decide};
if(require.main===module)console.log(JSON.stringify(run()));
