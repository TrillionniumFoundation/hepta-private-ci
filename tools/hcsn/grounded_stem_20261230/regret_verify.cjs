"use strict";
// Verifier with its own integer reconstruction of all four expert tables.
// Does not invoke the selector, logarithms, exponentials or the progress scoring routine.
const {certificate}=require("./regret_integer.cjs");
const donor=require("./lifetime_results.json"),base=require("./dogo_first.json");
const previous=require("./dogo_scores.json").domains,panels=require("./progress_first.json");
const report=require("./regret_results.json"),released=require("./regret_q32.json");
const check=x=>{if(!x)throw Error("certificate mismatch")};
function table(v){
    return v.map((r,i)=>{
        const c=i>>2,bucket=v.slice(4*c,4*c+4);
        const sum=k=>bucket.reduce((s,r)=>s+BigInt(r[k]),0n);
        return [0,1].map(h=>{
            const k=16*h+2*c,a=BigInt(donor.prior[k]+donor.patch[k]);
            const d=BigInt(12+donor.patch[k]+donor.patch[k+1]);
            const innerNumerator=16n*a+d*sum(h+1),innerDenominator=(16n+sum(0))*d;
            const N=24n*innerNumerator+BigInt(r[h+1])*innerDenominator;
            const D=(24n+BigInt(r[0]))*innerDenominator;
            const p=(N<<32n)/D;
            return Number(p||1n);
        });
    });
}
function verify(){
    let count=0,maximum=0n,changed=0;
    for(const name of Object.keys(base).sort()){
        const hold=base[name].train.state.position;
        let bank=[hold,hold,hold],last=previous[name].by;
        const checkPrefix=certificate();
        for(let t=0;t<3;t++){
            bank=bank.map((w,rule)=>w.map((row,i)=>row.map((n,k)=>
                last[i][k]+(rule===0?0:rule===1?n>>1:n))));
            const q=released[name][t];
            check(q.length===32&&q.every(r=>r.length===2&&r.every(x=>Number.isInteger(x)&&x>=1&&x<=4294967295)&&r[0]>=r[1]));
            const experts=[hold,...bank].map(table);
            last=panels[name].outcomes[t].actual;
            const v=checkPrefix(q,experts,last),r=report.domains[name].prefixes[t].integer;
            check(v.withinOne&&v.upper===r.upper&&v.denominator===r.denominator);
            maximum=maximum>BigInt(v.upper)?maximum:BigInt(v.upper);
            if(t===0){
                const bad=q.map(()=>[1,1]);
                // Replacing all outputs with a near-zero forecast is observable.
                check(!certificate()(bad,experts,last).withinOne);
                changed++;
            }
            count++;
        }
    }
    check(count===15&&changed===5);
    return {count,negative:changed,maximum:String(maximum),denominator:String(1n<<64n)};
}
module.exports=verify;
if(require.main===module)console.log(JSON.stringify(verify()));
