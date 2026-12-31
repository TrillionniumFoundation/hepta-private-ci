"use strict";
// Acoustic replication of the fixed 3/6-speaker factorial. Read anonymous inputs only.
const {features,distances,nearest,even,seq,line,getInputs}=require("./sayroute_echo.cjs");
const heads=["static","nearest","balanced3","balanced6","pos3","veto3","pos6","veto6"];
function vote(costs,speakers){
    return seq(14,i=>{
        const values=seq(speakers,p=>{
            const a=i<10?20*p+2*i:120+8*p+2*(i-10);
            return Math.min(costs[a],costs[a+1]);
        }).sort((x,y)=>x-y);
        return even(16777216*(2*values[0]+values[1])/3);
    });
}
function read(sample,references,study){
    const x=features(sample,false);
    if(study)study.push(x?{all:x.all,voiced:x.voiced}:null);
    if(!x)return null;
    const values=references.map(v=>distances(x,v));
    const staticWinner=nearest(values.slice(0,60).map(v=>v[0]));
    const dynamic=values.map(v=>v[1]);
    return [staticWinner,nearest(dynamic.slice(0,60)),vote(dynamic,3),vote(dynamic,6)];
}
function digit(values){
    const costs=values.slice(0,10),d=nearest(costs);
    const [m,n]=costs.slice().sort((x,y)=>x-y),u=Math.min(...values.slice(10));
    const pass=m<=11408507&&1000*(n-m)>35*(m+n);
    return [d,pass?d:10,pass&&1000*(u-m)>35*(u+m)?d:10];
}
function action(record){
    if(!record)return Array(8).fill(10);
    const [a,b,u,v]=record,[r,s,t]=digit(u),[x,y,z]=digit(v);
    return [Math.floor(a/2)%10,Math.floor(b/2)%10,r,x,s,t,y,z];
}
function complexity(bank,exam){
    // Logical work if each head ran alone. Five test warps share one reference table.
    const inputs=exam.filter(Boolean),counts={};
    for(const [k,speakers,veto] of [["pos3",3,0],["veto3",3,1],["pos6",6,0],["veto6",6,1]]){
        const refs=bank.slice(0,20*speakers);
        if(veto)refs.push(...bank.slice(120,120+8*speakers));
        const frames=(x,f)=>x.reduce((s,v)=>s+v[f].length,0);
        const ref=frames(refs,"all"),core=frames(refs,"voiced");
        const full=5*ref*frames(inputs,"all"),voiced=5*core*frames(inputs,"voiced");
        counts[k]={templates:refs.length,comparisons:inputs.length*refs.length,
                   descriptorFrames:ref,descriptorBytes:ref*27*8,
                   full,voiced,total:full+voiced,rankCalls:exam.length*(1+veto)};
    }
    return counts;
}

function replay168(templates,queries,meta,sha,decode){
    const [source,exam]=getInputs(templates,queries,meta,sha,decode,[168,108]);
    const bank=source.map(x=>features(x,true));
    if(bank.some(x=>!x))throw Error("inactive");
    const study=[];
    const evidence=exam.map(x=>read(x,bank,study)),rows=evidence.map(action),valid=evidence.filter(Boolean).length;
    const p={signal:meta.queries.sha256,source:meta.files["saycomp_infer.py"],weights:meta.bank.sha256,
             vm:meta.vm,heads,rows,evidence,valid,comparisons:168*valid,
             per_head:{static:60,nearest:60,balanced3:60,balanced6:120,pos3:60,veto3:84,pos6:120,veto6:168},
             prior:meta.prior};
    const body=line(p),anchor=sha(body),offer=sha(line({anchor,heads,rows}));
    if(body.length!==meta.prediction.bytes||anchor!==meta.prediction.sha256||offer!==meta.offer.sha256)
        throw Error("reconstruction differs");
    return {templates:168,inputs:rows.length,active:valid,distances:p.comparisons,nearestIndices:2*valid,
            q24:28*valid,proposals:8*rows.length,work:complexity(bank,study),evidence:sha(line(evidence)),offer,anchor,vmMetadataCopied:true};
}
if(typeof module!=="undefined")module.exports={action,vote};
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const meta=JSON.parse(fs.readFileSync(path.join(__dirname,"saycomp_seal.json"),"utf8"));
    if(process.argv.length!==4)throw Error("provide templates queries");
    const [cal,exam]=process.argv.slice(2).map(p=>fs.readFileSync(p,"ascii"));
    console.log(JSON.stringify(replay168(cal,exam,meta,sha,x=>Buffer.from(x,"base64"))));
}
