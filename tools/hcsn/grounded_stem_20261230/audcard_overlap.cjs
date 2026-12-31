"use strict";
// Metadata-only historical exposure screen. Do not print per-file names or memberships.
function overlap(tree, panelRaw, previousRaw, sha){
    const need=(ok,why)=>{if(!ok)throw Error(why)};
    need(sha(panelRaw)==="6c3e1de14d2f3ef18744c06bdb494da952dabe322c6cc0f023de96a2a9a95a72"&&
        sha(previousRaw)==="09d3faf2d2b63914fad5bc85fa4684082bfe1b49d22eed7ba3207e3a6c6f2c40","manifests");
    const p=JSON.parse(panelRaw),prior=JSON.parse(previousRaw);
    need(tree.sha===p.audio.ref&&tree.sha===prior.commit&&!tree.truncated,"reference");
    const target=new Set(p.audio.rows.filter(r=>r.split==="test").map(r=>r.sha));
    const old=new Set(prior.rows.map(r=>r.sha)),groups=new Map();
    need(target.size===40&&old.size===180,"sample sizes");
    for(const entry of tree.tree){
        const match=/^recordings\/(([0-9])_([A-Za-z0-9]+)_([0-9]{1,2})\.wav)$/.exec(entry.path);
        if(!match)continue;
        const [,base,digit,g,take]=match;
        if(!groups.has(g))groups.set(g,[]);
        const rank=sha("hepta-fsdd-subset-v1:2961:"+g+":"+base);
        groups.get(g).push([rank,base,+digit,+take,entry.sha]);
    }
    need(groups.size===6,"groups");
    const official=[];
    let first=0,later=0,outside=0,manifestOverlap=0;
    [...groups.keys()].sort().forEach((k,g)=>{
        const rows=groups.get(k).sort(),counts=Array(10).fill(0);
        need(rows.length===500,"group size");
        rows.forEach(([,,digit,take,id],rank)=>{
            const excluded=rank<80||counts[digit]<12;
            if(take<5)official.push([id,digit,g,take,+!excluded]);
            if(rank>=80)counts[digit]++;
            if(!target.has(id))return;
            if(old.has(id))manifestOverlap++;
            if(rank<80)first++;
            else if(excluded)later++;
            else outside++;
        });
    });
    official.sort();
    const set=sha(official.map(x=>x[0]).join(""));
    const assignment=sha(official.map(([id,d,g,t,v])=>""+d+g+t+v+id).join(""));
    need(official.length===300&&set==="4832351b479f29af12edcb27a0cb83f0b57678e337f99e32a62b09cfd73b9cb8"
         &&assignment==="e9daa8992b1b451a70f459ce096e4aa378a4da062c7913b1a13424482468e716","voice_source.py");
    need(first+later+outside===target.size,"coverage");
    return {ref:tree.sha,officialSet:set,officialAssignment:assignment,
            fixedTest:target.size,humanDigit180:manifestOverlap,voice300:official.filter(r=>target.has(r[0])).length,
            conservativeExclusion:{first80:first,next12PerDigit:later,union:first+later,outside},
            allPreviouslyUnseenEstablished:false};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const read=n=>fs.readFileSync(path.join(__dirname,n),"utf8");
    const snapshot=JSON.parse(fs.readFileSync(0,"utf8"));
    console.log(JSON.stringify(overlap(snapshot,read("audcard_panel.json"),read("human_digit_manifest.json"),sha)));
}
