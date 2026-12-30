"use strict";
function audit(R,F,V) {
    const check=(v,m)=>{if(!v)throw Error(m)};
    const Q=1n<<32n;
    const abs=x=>x<0n?-x:x;
    const fmt=(n,d)=>Number(n)/Number(d);
    const rows={};
    let fails=0,hard=0,conditionalBetter=0;
    for(const [name,s] of Object.entries(R)){
        const tag=V.domains[name],test=tag.by,pred=F.q32[name],all=s.train.state.total[0];
        rows[name]=[0,1].map(h=>{
            const G=BigInt(all[0]+12),g=BigInt(all[1+h]+(h?6:10));
            const bins=Array(10).fill(0n),cells=Array(32).fill(0n),global=Array(32).fill(0n);
            let n=0n,y=0n;
            for(let i=0;i<32;i++){
                const x=BigInt(test[i][0]),a=BigInt(test[i][h+1]),q=BigInt(pred[i][h]);
                n+=x;y+=a;
                cells[i]=x*q-a*Q;global[i]=x*g-a*G;
                bins[Number(10n*q/Q)]+=cells[i];
            }
            const sum=a=>a.reduce((z,v)=>z+v,0n);
            const mass=sum(cells),den=n*Q,baseline=abs(n*g-y*G),baselineDen=n*G;
            const pos=sum(bins.filter(v=>v>0n)),neg=-sum(bins.filter(v=>v<0n));
            const ece=pos+neg;
            const gap=abs(mass)*G-baseline*Q,needed=gap>0n?gap:0n;
            const miss=ece*G>baseline*Q;
            const observed=tag.output[h];
            check(pos-neg===mass&&ece===abs(mass)+2n*(pos<neg?pos:neg),"partition");
            check(n===BigInt(observed.n)&&Math.abs(fmt(ece,den)-observed.ece)<1e-13,"ECE");
            check(Math.abs(fmt(baseline,baselineDen)-s.metrics.global[h].ece)<1e-11,"constant");
            const cond=sum(cells.map(abs)),condG=sum(global.map(abs));
            if(cond*G<condG*Q)conditionalBetter++;
            if(needed>0n)hard++;
            if(miss)fails++;
            return {h:h?3:1,n:Number(n),y:Number(y),signedQ32:mass.toString(),positive:pos.toString(),negative:neg.toString(),
                signedMean:fmt(mass,den),ece:fmt(ece,den),global:fmt(baseline,baselineDen),
                conditional:fmt(cond,den),globalConditional:fmt(condG,baselineDen),
                minMeanMove:fmt(needed,G*den),fixedBinsMove:fmt(miss?ece*G-baseline*Q:0n,G*den),
                q32UnitsToClearMean:((needed+G-1n)/G).toString(),miss,impossibleByRebinning:needed>0n};
        });
    }
    return {fails,hard,conditionalBetter,rows};
}
if(typeof module!=="undefined")module.exports=audit;
if(typeof require!=="undefined"&&require.main===module){
    console.log(JSON.stringify(audit(require("./dogo_first.json"),require("./dogo_native.json"),require("./dogo_scores.json"))));
}
