"use strict";
// Archived per-window replay. Each learner is independent across domains.
const {game,choose,losses,U,seq,sum,need}=require("./regret_game.cjs");
const P=require("./lifetime_model.cjs")();
const L=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch);
const start=require("./dogo_first.json"),last=require("./dogo_scores.json").domains;
const archived=require("./progress_first.json");
const hash=v=>require("node:crypto").createHash("sha256").update(JSON.stringify(v)).digest("hex");
const names=["hold","reset","half","carry","uniform","joint"];
const round=v=>+v.toFixed(12);
const average=v=>round(sum(v)/v.length);
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const max=a=>Math.max(...a);
function test(){
    const probes={};
    // A lower near-horizon optimum forces pooling. Label pair 01 is infeasible.
    const w=[[[.5,0,0,0],[0,0,0,0]],[[0,.5,0,0],[0,0,0,0]]];
    const fix=choose([[U/4,U/8],[7*U/8,3*U/4],[1,1],[U-1,U-1]],w);
    need(fix.crossed&&eq(fix.q,[U/2,U/2])&&max(fix.valid)<=1+1e-12&&fix.excluded>1,"pool");
    probes.crossing=fix;
    const tiny=seq(32,()=>[1,1]),high=seq(32,()=>[U-1,U-1]);
    const g=game(),denials=[];
    function reject(label,fn){
        try{fn()}catch(e){need(e.message===label,"wrong rejection");denials.push(label);return}
        throw Error("missed "+label);
    }
    const rows=L.blank();rows[0]=[1,0,0];
    reject("expert table",()=>g.next([seq(32,()=>[1,2]),tiny,tiny,tiny]));
    const a=g.next([tiny,high,tiny,high]);
    reject("phase",()=>g.next([tiny,tiny,tiny,tiny]));
    reject("labels",()=>a.close(rows.map(()=>[1,0,1])));
    reject("size",()=>a.close(L.blank()));
    const actual=a.q[0].slice();
    a.q[0][0]=0;
    const result=a.close(rows);
    reject("reuse",()=>a.close(rows));
    need(actual[0]>0&&actual[1]<=actual[0]&&result.delta.flat(3).every(Number.isFinite),"edge");
    need(result.delta.every(v=>v.every(x=>x.slice(1).flat().every(y=>y===0))),"empty contexts");
    const b=g.next([tiny,tiny,tiny,tiny]);need(eq(b.q,tiny),"low");
    b.close(rows);
    const c=g.next([high,high,high,high]);need(eq(c.q,high),"high");c.close(rows);
    reject("phase",()=>g.next([tiny,tiny,tiny,tiny]));
    probes.bounds={actual,denials};
    const corpus=[];
    for(let c=0;c<2;c++)for(let i=0;i<4;i++){
        const t=[["U","ok "+c+" "+i],["S",c?"ok?":"ok"]];
        if(i<1+2*c)t.push(["U","ok"]);
        corpus.push(P.project(t));
    }
    const v=L.build(corpus),q1=seq(32,()=>[U/2,U/8]);
    const q2=seq(32,i=>[(i<4?3:5)*U/8,U/16]);
    const prior=L.measure(q1,v),candidate=L.measure(q2,v);
    need(candidate.every((s,h)=>s.nll<prior[h].nll&&s.brier<prior[h].brier)&&
         prior[0].ece===0&&candidate[0].ece===.125,"ECE example");
    probes.ece={prior,candidate};
    // Three adaptive synthetic windows. The comparator switches without a charge.
    const adversary=game(),eps=1/8;
    const small=seq(32,()=>[U*eps,U*eps]),large=seq(32,()=>[U*(1-eps),U*eps]);
    probes.lower=seq(3,()=>{
        const event=[["U","ok"],["S","ok"]];
        const baseline=L.build([P.project(event)]);
        const addr=baseline.findIndex(r=>r[0]===1);
        const pred=adversary.next([small,large,small,large]);
        const p=pred.q[addr][0]/U,y=+(p<.5);
        if(y)event.push(["U","ok"]);
        const actual=L.build([P.project(event)]);
        need(eq(actual[addr],[1,y,0]),"adversarial label");
        const delta=pred.close(actual).delta[0];
        const nll=sum(delta[0].map(r=>r[y])),brier=sum(delta[1].map(r=>r[y]));
        need(nll>=Math.log(2*(1-eps))-1e-12&&brier>=.25-eps*eps-1e-12,"lower bound");
        return {p,y,nll,brier};
    });
    return probes;
}
function paths(d,eta){
    const T=d.length,items=4**T,all=[];
    for(let index=0;index<items;index++){
        const path=seq(T,i=>(index>>(2*i))&3);
        let prior=.25;
        for(let i=1;i<T;i++)prior*=path[i]===path[i-1] ? .75 : 1/12;
        const regret=sum(d.map((row,i)=>row[path[i]]));
        all.push({prior,regret,weighted:eta*regret+Math.log(prior)});
    }
    need(Math.abs(sum(all.map(x=>x.prior))-1)<1e-12,"prior");
    return {best:max(all.map(x=>x.regret)),worstCode:max(all.map(x=>x.weighted)),
            exp:sum(all.map(x=>Math.exp(x.weighted)))};
}
function audit(records){
    let potential=0,largest=-Infinity;
    const charges=sum(records.map(x=>x.info.charge));
    const channels=seq(2,h=>seq(2,k=>{
        const eta=k+1;
        const local=seq(8,c=>paths(records.map(t=>t.delta[h][k][c]),eta));
        const d=records.map(t=>seq(4,i=>sum(t.delta[h][k].map(v=>v[i]))));
        const fixed=seq(4,i=>sum(d.map(row=>row[i])));
        const global=paths(d,eta);
        potential+=Math.exp(eta*fixed[0])/8+global.exp/16+local.reduce((z,y)=>z*y.exp,1)/16;
        const code=max([eta*fixed[0]-Math.log(8),global.worstCode-Math.log(16),
                        sum(local.map(x=>x.worstCode))-Math.log(16)]);
        need(code<=charges+1e-11,"path bound");largest=Math.max(largest,code);
        return {hold:round(fixed[0]),fixed:round(max(fixed)),global:round(global.best),
                context:round(sum(local.map(x=>x.best))),code:round(code)};
    }));
    const reported=records.at(-1).after;
    need(Math.abs(reported-potential)<1e-11&&largest<=Math.log(potential)+1e-11,"factorization");
    return {channels,potential:round(potential),largest:round(largest),charges,
            rounding:sum(records.map(x=>x.info.rounding)),paths:4**records.length};
}
function metric(q,v){
    const result=L.measure(q,v),test=losses(q,v);
    result.forEach((m,h)=>["nll","brier"].forEach((n,k)=>{
        need(Math.abs(m[n]-sum(test[h][k]))<1e-11,"score mismatch");
    }));
    return result.map(m=>[m.nll,m.brier,m.ece]);
}
function better(x,y){
    return x.every(([l,b,e],h)=>l<y[h][0]&&b<y[h][1]&&e<=y[h][2]);
}
function run(){
    const probes=test(),domains={},summary={actual:0,unique:0,passed:0,windows:0,crossed:0,rootEvaluations:0};
    const all=[],released={};
    for(const name of Object.keys(start).sort()){
        released[name]=[];
        const base=start[name].train.state.position;
        let feedback=last[name].by,branches=[base,base,base];
        const records=[],windows=[],prefixes=[],tests=[];
        const learner=game(),verify=require("./regret_integer.cjs").certificate();
        for(let t=0;t<3;t++){
            branches=branches.map((v,i)=>L.merge(v,feedback,i));
            const advice=[base,...branches].map(L.table);
            const uniform=seq(32,j=>seq(2,h=>Math.round(sum(advice.map(q=>q[j][h]))/4)));
            const proposal=learner.next(advice);
            const bundle=[...advice,uniform,proposal.q],seal=hash(bundle);
            // No next-window input is passed to the proposal.
            released[name].push(proposal.q);
            const staticQ=game().next(advice).q;
            const affected=staticQ.flat().filter((v,i)=>v!==proposal.q.flat()[i]).length;
            const panel=archived[name].outcomes[t];
            need(panel.phase===t+1&&panel.from===2048+512*t,"order");
            const v=L.verify(panel.actual),u=L.verify(panel.unique);
            const score=[v,u].map(w=>bundle.map(q=>metric(q,w)));
            for(let i=0;i<4;i++){
                const z=i===0?panel.original:panel.arms[names[i]].after;
                need(eq(score[0][i],z.map(s=>[s.nll,s.brier,s.ece])),"frozen experts");
            }
            const pass=score.every(x=>better(x[5],x[0]));
            const record=proposal.close(v);
            need(hash(bundle)===seal,"mutation");
            records.push(record);feedback=v;
            const proof=audit(records);
            proof.integer=verify(proposal.q,advice,v);
            need(proof.integer.withinOne&&Number(proof.integer.upper)/Number(proof.integer.denominator)>=proof.potential-1e-11,"integer bound");
            prefixes.push(proof);
            const n=sum(v.map(x=>x[0])),m=sum(u.map(x=>x[0]));
            summary.actual+=n;summary.unique+=m;
            summary.passed+=+pass;summary.windows++;
            summary.crossed+=record.info.crossed;summary.rootEvaluations+=record.info.evaluations;
            windows.push({phase:t+1,n,m,seal,pass,affected,scores:summarize([score]),info:record.info,logPotential:round(Math.log(record.after))});
            tests.push(score);all.push(score);
        }
        domains[name]={windows,prefixes,mean:summarize(tests)};
    }
    const violations=[0,1].map(p=>seq(2,h=>seq(3,k=>sum(all.map(row=>
        +(row[p][5][h][k]>row[p][0][h][k]))))));
    return {released,result:{summary,mean:summarize(all),violations,domains,probes,productionWrites:0}};
}
function summarize(rows){
    return Object.fromEntries(["actual","unique"].map((v,p)=>[v,Object.fromEntries(names.map((name,i)=>
        [name,seq(2,h=>seq(3,k=>average(rows.map(x=>x[p][i][h][k]))))]))]));
}
module.exports={run};
if(require.main===module){
    const x=run();
    console.log(JSON.stringify(process.argv[2]==="--q32"?x.released:x.result));
}
