"use strict";
function check(d,run,raw,base) {
    const need=(v,m)=>{if(!v)throw Error(m)};
    need(d.writes.length===4&&run.calls===32&&run.reads.length===4&&run.steps===44128&&
        run.graph==="ca93b05d2193dafde7d430cfd00957d050909a1e37988daa0b1d0b44bee2331b","VM");
    need(d.layers===24&&d.events===7377&&d.act.count===129&&d.logical.join(",")==="1017,983","physical");
    const evidence={};
    for(const [k,n] of [["one",12],["both",23]]) {
        const a=Object.values(d[k]);
        const sum=f=>a.reduce((z,q)=>z+q[f],0);
        need(a.length===4&&sum("steps")===2395&&sum("outside")===2395*(1024-n)&&sum("owner")===2395*n,"shape");
        for(const f of ["wide","rows","small","late_drift"])need(a.every(q=>q[f]===0),f);
        for(const f of ["whole","rows","small","direct"])
            need(d[k].cold[f+"_wrong"]===0&&d[k].cold[f+"_error"]<.25,"cold");
        evidence[k]={direct:sum("direct_drift"),late:sum("late_drift"),target:sum("owner"),outside:sum("outside")};
    }
    const probabilities=[];
    for(let i=0;i<4;i++){
        const a=d.writes[i],b=run.reads[i];
        need(a.raw===b.digest&&a.name===b.name&&a.error<.25&&a.nonzero===(i%2?90:32)&&
            a.delta===(i%2?58:0)&&b.responses.length===8&&a.ratios.length===16,"stage");
        need(a.raw===d.writes[i%2].raw,"redo");
        for(let c=0;c<8;c++)for(let h=0;h<2;h++){
            const k=8*h+c,j=k*2;
            const p=raw.prior[j]+(i%2?raw.patch[j]:0),n=raw.prior[j+1]+(i%2?raw.patch[j+1]:0);
            const r=b.responses[c],offset=4*h+1;
            const q=Number((BigInt(p)<<32n)/BigInt(p+n));
            need(r[0]===c&&r[offset]===p&&r[offset+1]===n&&r[offset+2]===p+n&&r[offset+3]===q,"step");
            need(a.ratios[k].join(",")===[p,p+n].join(","),"counts");
            if(i===1)probabilities[k]=r[offset+3]/2**32;
        }
    }
    need(d.writes[0].raw!==d.writes[1].raw,"intervention");
    const results={};
    for(const id of ["music","woz"]){
        const s=raw[id];
        results[id]=[0,1].map(h=>{
            let n=0,loss=0,bs=0,err=0,bins=Array(10).fill(0),flips=0,changes=0,maxError=0;
            for(let c=0;c<8;c++){
                const m=s.by[c][0],yes=s.by[c][1+h],p=probabilities[h*8+c];
                const reference=base.prob(raw.patch,c,h),delta=reference-p;
                need(delta>=-1e-15&&delta<2**-32,"round");
                maxError=Math.max(maxError,delta);
                if((p>=.5)!==(reference>=.5))flips+=m;
                if(Math.floor(10*p)!==Math.floor(10*reference))changes+=m;
                n+=m;loss-=yes*Math.log(p)+(m-yes)*Math.log1p(-p);
                bs+=yes*(1-p)**2+(m-yes)*p*p;
                err+=p>=.5?m-yes:yes;
                bins[Math.floor(10*p)]+=m*p-yes;
            }
            const y={n,nll:loss/n,brier:bs/n,error:err/n,ece:bins.reduce((z,v)=>z+Math.abs(v),0)/n,flips,changes,maxError};
            const m=s.m.edit[h];
            need(n===m.n,"events");
            for(const k of ["nll","brier","error","ece"])need(Math.abs(y[k]-m[k])<1e-7,"metric "+k);
            return y;
        });
    }
    return {evidence,results,eligibility:raw.eligible,productionActions:0};
}
if(typeof module!=="undefined")module.exports=check;
if(typeof require!=="undefined"&&require.main===module){
    const out=check(require("./late_pred.json"),require("./late_consumed.json"),
        require("./lifetime_results.json"),require("./lifetime_model.cjs")());
    console.log(JSON.stringify(out));
}
