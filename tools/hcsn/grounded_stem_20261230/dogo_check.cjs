"use strict";
function verify(all){
    const check=(v,m)=>{if(!v)throw Error(m)};
    const expected=["airline","fastfood","finance","insurance","media"];
    check(Object.keys(all).sort().join()===expected.join(),"domains");
    let events=0,fit=0,records=0,quality=[],better=0,higher=0,comparisons=0,ties=0,overlap=0;
    const tally=[];
    for(const k of expected) {
        const r=all[k], s=r.train.state;
        check(r.conversations===2048&&r.train.groups===1024&&r.nonempty+r.empty===1024,"split");
        check(s.events===r.train.metrics.mix[0].n&&s.events<=65536&&s.total[0][0]===s.events,"events");
        check(r.train.maximumRegret<Math.log(8)+1e-9&&r.train.maximumStepExcess<1e-9,"bound");
        for(let i=0;i<8;i++)for(let j=0;j<3;j++){
            const n=s.position.slice(i*4,4*i+4).reduce((v,x)=>v+x[j],0);
            check(n===s.context[i][j],"bucket sum");
        }
        const fails=[];
        for(const h of [0,1]){
            const v=r.metrics.position[h];
            check(v.n===r.events&&r.metrics.mix[h].n===r.events,"n");
            const base=["prior","transfer","global"];
            for(const b of base){
                const a=r.metrics[b][h];comparisons++;
                if(v.nll<a.nll&&v.brier<a.brier)better++;
                else fails.push([h,b,"loss"]);
                if(v.ece>a.ece)fails.push([h,b,"calibration"]);
            }
            if(v.ece>r.metrics.global[h].ece)higher++;
        }
        const gate=!r.overlap&&!fails.length;
        check(gate===r.positionGate,"quality");
        if(gate)quality.push(k);
        if(r.interval.every(x=>x===0)&&r.macro.position===r.macro.mix)ties++;
        check(r.mixedGate===(r.mixedQuality&&r.interval[1]<0),"increment");
        records+=r.records;events+=r.events;fit+=s.events;overlap+=r.overlap;
        tally.push({k,quality:gate,violations:fails,overlap:r.overlap});
    }
    return {events,fit,records,better,comparisons,higher,quality,overlap,ties,tally,
        acceptPosition:quality.length===5,acceptMixture:expected.every(k=>all[k].mixedGate)};
}
if(typeof module!=="undefined")module.exports=verify;
if(typeof require!=="undefined"&&require.main===module)console.log(JSON.stringify(verify(require("./dogo_first.json"))));
