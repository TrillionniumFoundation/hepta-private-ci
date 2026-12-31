"use strict";
function panel(tree,oldRaw,trialRaw,sha){
    const need=(ok,why)=>{if(!ok)throw Error(why)};
    const first=JSON.parse(trialRaw),older=JSON.parse(oldRaw);
    need(sha(oldRaw)==="09d3faf2d2b63914fad5bc85fa4684082bfe1b49d22eed7ba3207e3a6c6f2c40"&&
         sha(trialRaw)==="6c3e1de14d2f3ef18744c06bdb494da952dabe322c6cc0f023de96a2a9a95a72","previous");
    need(tree.sha===first.audio.ref&&!tree.truncated,"source");
    const groups=new Map(),byId=new Map();
    for(const {path,sha:id,size} of tree.tree){
        const m=/^recordings\/(([0-9])_([A-Za-z0-9]+)_([0-9]{1,2})\.wav)$/.exec(path);
        if(!m)continue;
        const [,base,digit,g,take]=m;
        if(!groups.has(g))groups.set(g,[]);
        groups.get(g).push([sha("hepta-fsdd-subset-v1:2961:"+g+":"+base),id,+digit,+take,size]);
        byId.set(id,size);
    }
    need(groups.size===6&&byId.size===3000,"tree coverage");
    const prior=new Set(older.rows.concat(first.audio.rows).map(x=>x.sha));
    const cal=first.audio.rows.filter(x=>x.split==="cal");
    need(cal.length===60&&cal.every(x=>byId.get(x.sha)===x.size),"calibration");
    const chosen=[],eligible=[];
    for(const group of [5,6]){
        const sorted=groups.get([...groups.keys()].sort()[group-1]).sort();
        const counts=Array(10).fill(0),bins=Array.from({length:10},()=>[]);
        need(sorted.length===500,"speaker");
        sorted.forEach(([,id,d,t,s],i)=>{
            if(i<80||counts[d]++<12||t<35||t>49||prior.has(id))return;
            bins[d].push([sha("semcard.v1/select/"+id),id,t,s]);
        });
        for(const [digit,bin] of bins.entries()){
            need(bin.length>=2,"pool");
            eligible.push(bin.length);
            for(const [,sha,take,size] of bin.sort().slice(0,2))
                chosen.push({split:"test",group,digit,take,sha,size});
        }
    }
    const order={audio:"semcard.v1/audio/",image:"semcard.v1/image/"};
    const rows=cal.concat(chosen);
    need(new Set(rows.map(x=>x.sha)).size===100,"distinct samples");
    return {schema:"semcard.panel.1",audio:{...first.audio,rows},eligible,
            image:{repo:"dmalaminos/semeion-digits",ref:"54a3d4346916ccf18ff44b9835f94101bdd19d61",
                   path:"semeion.data",sha:"b0b2d77bfc1d82c1b127306dc5f917479c65bd4b",size:2889702,rows:1593,
                   lfSha:"e43fe7a18c5be1ce2d6e99cd698f331689411ebb",lfSize:2888109,
                   torchvision:"cb545d371d2ce14ec121470795a77432"},order};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const read=n=>fs.readFileSync(path.join(__dirname,n),"utf8");
    console.log(JSON.stringify(panel(JSON.parse(fs.readFileSync(0,"utf8")),
                                     read("human_digit_manifest.json"),read("audcard_panel.json"),sha)));
}
