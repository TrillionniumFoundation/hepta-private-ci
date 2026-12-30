function lab(M,groups) {
    const rnd=x=>+x.toFixed(12);
    const ok=(v,m)=>{if(!v)throw Error(m)};
    const blank=()=>({n:0,brier:0,nll:0,err:0,events:0,bins:Array.from({length:10},()=>[0,0]),by:Array.from({length:8},()=>[0,0])});
    const metric=M.names.map(()=>[blank(),blank()]);
    let s=M.blank(),loss=0,regret=-Infinity,worstLocal=-Infinity,top=-Infinity;
    let steady=0,empty=0,minimum=1,checkpoints=[];
    for(const group of groups){
        const start=M.capital(s.cost), old=JSON.stringify(s);
        let total=0;
        for(const {c,past,x,y} of group) {
            const pred=M.forecast(s,c,past);
            for(let h=0;h<2;h++) {
                const t=h?y:x;
                for(let i=0;i<M.names.length;i++){
                    const p=pred[h][i],m=metric[i][h];
                    const l=-Math.log(t?p:1-p);
                    m.n++;m.nll+=l;m.brier+=(p-t)**2;m.events+=t;m.err+=Number(Number(p>=.5)!==t);
                    const bin=m.bins[Math.floor(p*10)];bin[0]++;bin[1]+=p-t;
                    m.by[c][0]++;m.by[c][1]+=p-t;
                    if(i===M.names.length-1)total+=l/(2*group.length);
                }
            }
        }
        const result=M.close(s,group);
        ok(old===JSON.stringify(s),"mutation");
        s=result.state;
        if(!group.length){empty++;continue}
        ok(Math.abs(result.loss.at(-1)-total)<1e-10,"leak");
        const bound=M.capital(s.cost);
        const delta=total-(bound-start);
        worstLocal=Math.max(worstLocal,delta);
        ok(delta<1e-10,"per dialog");
        loss+=total;
        const best=Math.min(...s.cost);
        regret=Math.max(regret,loss-best);top=Math.max(top,loss-bound);
        ok(loss-best<=Math.log(8)+1e-8&&loss<=bound+1e-8,"regret");
        const pi=M.normalize(s.cost);
        minimum=Math.min(minimum,...pi);
        steady+=Number(Math.max(...pi)>.99);
        if((s.dialogs&(s.dialogs-1))===0)checkpoints.push({n:s.dialogs,loss:rnd(loss),best:rnd(best),pi:pi.map(rnd)});
    }
    const summary=m=>({n:m.n,yes:m.events,nll:rnd(m.nll/m.n),brier:rnd(m.brier/m.n),error:rnd(m.err/m.n),
        ece:rnd(m.bins.reduce((z,v)=>z+Math.abs(v[1]),0)/m.n),
        byContext:rnd(m.by.reduce((z,v)=>z+Math.abs(v[1]),0)/m.n)});
    return {groups:groups.length,empty,metrics:Object.fromEntries(M.names.map((name,i)=>[name,metric[i].map(summary)])),
        macroLoss:[...s.cost,loss].map(rnd),maximumRegret:rnd(regret),finalRegret:rnd(loss-Math.min(...s.cost)),
        maximumStepExcess:rnd(worstLocal),maximumBudgetExcess:rnd(top),
        finalCapital:rnd(M.capital(s.cost)),minimum,steady,weights:M.normalize(s.cost).map(rnd),checkpoints,state:s};
}
if(typeof module!=="undefined")module.exports=lab;
