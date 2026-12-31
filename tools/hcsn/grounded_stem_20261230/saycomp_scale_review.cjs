"use strict";
// Open-class analysis after retaining the complete anonymous kernel output.
const {line}=require("./sayroute_echo.cjs");
const {action}=require("./saycomp_echo.cjs");
const {analyze,contrast}=require("./saycomp_structure.cjs");
function need(ok,msg){if(!ok)throw Error(msg)}
function review(run,evidence,panel,sha){
    const base="00a949d723179e060c3df33aae583165ca02ba54cd1ee9be1f78e678f6f7b7a0";
    const ground="9fb4d15c9b8ccd03c89012c5c1279bbbb67c6a9e0d2a4d4fbb9ae1129a71f179";
    need(run.anchor===base&&sha(line(evidence))===ground,"binding");
    need(sha(panel)==="5f10e85659ee1cb36b17c71e104d4a70367748697372bdae62c9d2ccc7558d0a","manifest");
    const {pairs,runs,alternative,metrics}=run;
    const target=sha(line(alternative));
    need(runs.map(t=>t.arm).join("")==="ABCCBA"&&pairs===18144,"schedule");
    for(const {arm,matchNs,full,voiced,pairs:n,means,stamp} of runs){
        const small=arm==="C";
        need(0<matchNs&&Number.isSafeInteger(matchNs)&&n===pairs&&means===5*pairs,"time and work");
        need(full===53590342*(small?3:5)&&voiced===21632134*(small?3:5),"cell count");
        need(stamp===(small?target:ground),"evidence hash");
    }
    const total=k=>runs.filter(t=>t.arm===k).reduce((s,t)=>s+t.matchNs,0);
    need(run.BoverA===total("B")/total("A")&&run.CoverA===total("C")/total("A")&&
         run.CoverB===total("C")/total("B"),"timing ratios");
    const tally=v=>v.reduce((x,y)=>x+y,0);
    need(metrics.changed<=metrics.missing&&metrics.missing<=pairs&&
         tally(metrics.missedByIndex)>=metrics.missing&&tally(metrics.bestByIndex)>=pairs&&
         tally(metrics.chosenByIndex)===3*pairs,"scale accounting");
    const heads=["static","nearest","balanced3","balanced6","pos3","veto3","pos6","veto6"];
    const m=JSON.parse(panel),items=m.exam.map(v=>[sha(m.order+v.sha),v]).sort().map(t=>t[1]);
    const ids=items.map((_,i)=>i);
    const project=a=>({heads,evidence:a,rows:a.map(action),comparisons:pairs,valid:items.length});
    const p=project(evidence),q=project(alternative);
    const a=analyze(m,p,sha),b=analyze(m,q,sha);
    let changedNearest=0,higher=0,maximum=0,sum=0;
    const byWord=Array(14).fill(0);
    for(const [i,v] of evidence.entries()){
        const w=alternative[i];
        need(w[0]===v[0],"static invariant");
        changedNearest+=Number(w[1]!==v[1]);
        for(const j of [2,3])for(let k=0;k<14;k++){
            const delta=w[j][k]-v[j][k];
            need(Number.isInteger(delta)&&delta>=0,"monotone restrictions");
            higher+=Number(delta>0);byWord[k]+=Number(delta>0);
            maximum=Math.max(maximum,delta);sum+=delta;
        }
    }
    const contrasts={};
    for(const [j,name] of heads.entries()){
        const left=p.rows.map(r=>r[j]),right=q.rows.map(r=>r[j]);
        contrasts[name]={changed:left.filter((v,i)=>v!==right[i]).length,...contrast(ids,left,right,items)};
    }
    const values=items.length*28;
    return {fixed:ground,reduced:target,pairs,metrics,changedNearest,
            q24:{values,higher,maximum,mean:sum/values,byWord},
            proposalsChanged:tally(heads.map(k=>contrasts[k].changed)),contrasts,
            original:a.overall,reducedScores:b.overall,bySpeaker:b.bySpeaker,
            zeroFalse:{original:a.frontier6,reduced:b.frontier6},
            work:{full:runs[0].full+runs[0].voiced,reduced:runs[2].full+runs[2].voiced},
            pairedTime:{BoverA:run.BoverA,CoverA:run.CoverA,CoverB:run.CoverB}};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const read=k=>fs.readFileSync(path.join(__dirname,k),"utf8");
    if(process.argv.length!==3)throw Error("input the archived trial");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    console.log(JSON.stringify(review(JSON.parse(fs.readFileSync(process.argv[2],"utf8")),
               JSON.parse(read("saycomp_evidence.json")),read("saycomp_panel.json"),sha)));
}
