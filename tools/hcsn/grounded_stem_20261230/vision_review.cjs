"use strict";
// Independent replay audit of the published receipts. No pages or actuators.
const pins={
    "miniwob/visual-addition.html": "42fa2a627721582d2dae15716e59691ac1e87ade875dc2be21db167ccd935b4d",
    "miniwob/count-sides.html": "507646195382fb14bbdc7c18137bc6d16af4b58ee479cbdb5c0aaf371015503e",
    "core/core.css": "795f8e686125b71e89a21ffe9e03406c6498f1e135175ba63321f3051a720042",
    "core/core.js": "db8f489ab947a3194b99e718bce5e59ea9aaf0a3c35410d8c9c79e56e6123d14",
    "core/d3.v3.min.js": "8ca4da6691fb142cd76283014e887e7c3e61e3b63eff9ebb08eeb5c51d56aafb",
    "common/ui_utils.js": "65301ee11f483df7e9114f3fac2e2938e8b56933fecbed36bce310e2d8d90368"
};
const audit=(packet,sha,pins)=>{
const need=(b,msg)=>{if(!b)throw Error(msg)},same=(x,y)=>JSON.stringify(x)===JSON.stringify(y),config=packet.mode==="--smoke"?[11,4]:packet.schema==="vision.browser.1"||packet.mode==="--replay"?[8275460,32]:[9134560,48];
const [low,n]=config,seeds=Array.from({length:n},(_,j)=>j+low);
const model=packet.witness.model,groups=packet.results;
need(packet.upstream==="9817e4c9618092f2db8962e13690ed718d3f4db8"&&packet.viewport.width===400&&packet.viewport.height===360&&
     packet.crop.x===0&&packet.crop.y===50&&packet.crop.width===160&&packet.crop.height===160,"experiment");
need(["vision.browser.1","vision.browser.2"].includes(packet.schema)&&packet.witness.frames===n*6&&model.started===n*6&&model.returned===n*6,"frame totals");
need(model.compose.good===6*n*32&&model.decoder.good===6*n,"HIA calls");
need(packet.blank===sha(new Uint8Array(76800).fill(255)),"blank pin");
for(let [k,v] of Object.entries(pins))need(packet.files[k]===v,k);
const locks={"base":"fffdccae9f39f74f4de9a141ee5f59add458846deb0aaa1262e039e0bde358bf","parent":"cc08910940399acc3231a67b1ba6ea14628270762022bc9f982e5609f2193339","child":"7a2cf641a96d303496c3ebb20d8a50a0cc57aa88ffad2ae6d21b4c32a524aeba","rows":[3,4,6,8,13,29,39,49,51,58,68,72,77,101,110,113],"decode":"b74670fada6564e7c18697ff7ce36870edfa9591c4926d12d8172cd229b4c89d","compose":"e365dff10c37a36858a37863ecc28c5495c5ceb749fb941e9f0266d3dbffb236","physical":"0c91fc22172c44f820745a173b1ec3e62a92ea42c1ec8161feb9b2b7a2403a4f","worker":"2057947709df165c931307c3c4a643050482bfb11a1ad5b0e69a96555716079d"};
if(packet.schema==="vision.browser.2")locks.worker="d70240605174b6c96788477198493fe27ef509d0bca42783b2b45cfa4c8c1977";
need(["--smoke","--trial","--replay"].includes(packet.mode)&&packet.physical===locks.physical&&packet.worker===locks.worker,"implementation");
for(let key of ["base","parent","child","rows"])need(same(model[key],locks[key]),"model identity");
need(model.invalid===0&&model.compose.program===locks.compose&&model.decoder.program===locks.decode&&
     model.compose.denied===0&&model.decoder.denied===0&&model.compose.steps===419*192*n&&model.decoder.steps===35*6*n,
     "VM steps");
const stats=[],maps=new Map(),global=new Set();
for(const t of ["visual-addition","count-sides"]){
 const order=seeds.map(k=>[sha(JSON.stringify(["fixed-vision-shuffle-v1",t,k])),k]).sort().map(x=>x[1]);
 const donor=new Map(order.map((x,i)=>[x,order[(i+1)%order.length]]));
 const actual=new Map(groups.visible[t].rows.map(r=>[r[0],r[1]]));
 const success=new Map();
 for(const arm of ["visible","shuffle","blank"]){
   const summary=groups[arm][t],seen=new Set(),rows=summary.rows;
   need(summary.count===n&&rows.length===n,"coverage");
   let win=0,wrong=0,abstain=0,timeout=0,identical=0,sameClass=0,origKnown=0;
   for(const row of rows){
     const [seed,screen,from,frame,mask,evidence,proposal,layout,action,done,score,timed,ok,ms]=row;
     const source=arm==="visible"?seed:arm==="shuffle"?donor.get(seed):null;
     need(seeds.includes(seed)&&!seen.has(seed)&&actual.get(seed)===screen,"initial");
     seen.add(seed);
     need(source===from&&frame===(source===null?packet.blank:actual.get(source)),"input");
     const count=mask.toString(2).split("1").length-1;
     need(count===proposal&&Number.isInteger(mask)&&0<=mask&&mask<2**32,"count");
     if(maps.has(frame))need(same(maps.get(frame),[mask,evidence,proposal]),"repeat");
     maps.set(frame,[mask,evidence,proposal]);
     const visible=packet.layouts[layout];
     need(Array.isArray(visible)&&visible.every(([kind,label,x,y])=>Number.isInteger(x)&&x>=0&&x<160&&Number.isInteger(y)&&y>=50&&y<210),"visible");
     const controls=t==="visual-addition"?["button Submit","input "]:[3,4,5,6,7].map(x=>"button "+x);
     need(same(visible.map(([k,l])=>k+" "+l).sort(),controls),"layout");
     need(typeof evidence==="boolean"&&(evidence||mask===0)&&((source!==null)||!evidence),"evidence");
     const expected=evidence&&(t==="visual-addition"?proposal>=2&&proposal<=20:proposal>=3&&proposal<=7);
     if(action!=="expired")need(action===(expected?(t==="visual-addition"?"type-submit":"click"):"abstain"),"actuator");
     need(typeof done==="boolean"&&typeof timed==="boolean"&&Number.isInteger(ms)&&ms>=0&&
          (done?Number.isFinite(score):score===null)&&
          ok===(["type-submit","click"].includes(action)&&done&&!timed&&score===1),"result");
     win+=Number(ok);wrong+=Number(score===-1&&!timed);abstain+=Number(action==="abstain");timeout+=Number(timed);identical+=Number(screen===frame);
     if(arm==="visible"&&ok){success.set(seed,proposal);global.add(screen)}
     if(arm==="shuffle"&&success.has(seed)&&success.has(source)){origKnown++;const x=success.get(seed)===success.get(source);sameClass+=Number(x);if(!timed)need(x===ok,"native counterfactual")}
   }
   need(same([win,wrong,abstain,timeout,identical],[summary.ok,summary.wrong,summary.abstain,summary.timeout,summary.identical]),"counts");
   const durations=rows.map(x=>x[13]).sort((a,b)=>a-b);
   stats.push([t,arm,win,wrong,abstain,timeout,identical,origKnown,sameClass,
               durations[0],durations[Math.floor((n-1)/2)],durations[Math.ceil(.95*n)-1],durations[n-1]]);
 }
}
return {frames:6*n,stats,successScreens:global.size,allFrames:maps.size,compose:model.compose.good,decode:model.decoder.good}
};
const cycles=classes=>{
 const n=classes.reduce((x,y)=>x+y,0);
 if(classes.some(v=>!Number.isInteger(v)||v<1)||n<2)throw Error("classes");
 const f=[1n];for(let i=1;i<=n;i++)f[i]=f[i-1]*BigInt(i);
 const choose=(a,b)=>f[a]/(f[b]*f[a-b]);
 let poly=[1n];
 for(const c of classes){
   const next=Array(poly.length+c-1).fill(0n);
   for(let r=0;r<c;r++){
     const a=choose(c-1,r)*f[c]/f[c-r];
     for(let j=0;j<poly.length;j++)next[j+r]+=poly[j]*a;
   }
   poly=next;
 }
 const hist=Array(n+1).fill(0n);
 if(classes.length===1)hist[n]=f[n-1];
 else for(let r=0;r<poly.length;r++)for(let k=0;k<=r;k++)
    hist[k]+=(r-k&1?-1n:1n)*choose(r,k)*poly[r]*f[n-r-1];
 if(hist.some(x=>x<0n)||hist.reduce((a,b)=>a+b)!==f[n-1])throw Error("normalization");
 const mean=hist.reduce((a,x,i)=>a+x*BigInt(i),0n);
 if(mean!==f[n-2]*BigInt(classes.reduce((s,c)=>s+c*(c-1),0)))throw Error("mean");
 return {hist:hist.map(String),cycles:String(f[n-1]),mean:Number(mean)/Number(f[n-1]),zero:Number(hist[0])/Number(f[n-1])}
};
const exactTest=cycles=>{
 let checked=0,examined=0;
 function verify(classes){
   const a=classes.flatMap((c,i)=>Array(c).fill(i)),n=a.length,h=Array(n+1).fill(0);
   const recur=(last,mask,k)=>{
     if(mask===0){h[k+Number(a[0]===a[last])]++;examined++;return}
     for(let j=1;j<n;j++)if(mask>>j&1)recur(j,mask^(1<<j),k+Number(a[last]===a[j]));
   };
   recur(0,(1<<n)-2,0);
   const r=cycles(classes);
   if(!h.every((x,j)=>String(x)===r.hist[j]))throw Error("partition "+classes);
   checked++
 }
 function parts(rem,list,top){
   if(!rem)return verify(list);
   for(let i=1;i<=Math.min(rem,top);i++)parts(rem-i,[...list,i],i)
 }
 for(let n=2;n<=9;n++)parts(n,[],n);
 return {sizes:[2,9],partitions:checked,cycles:examined};
};
const compare=(list,sha)=>{
 const slots=[["vision.browser.1","--smoke"],["vision.browser.1","--trial"],
              ["vision.browser.2","--smoke"],["vision.browser.2","--replay"],["vision.browser.2","--trial"]];
 const seen=new Set(),original=new Map(),fixed=new Map(),screens={};
 const cohorts=[],tasks=["visual-addition","count-sides"];
 const need=(ok,k)=>{if(!ok)throw Error(k)};
 need(list.length===5,"panels");
 for(const [index,packet] of list.entries()){
    const [schema,mode]=slots[index];
    need(packet.schema===schema&&packet.mode===mode,"panel order");
    const witness=audit(packet,sha,pins);
    const byTask={};
    for(const task of tasks){
        const rows=packet.results.visible[task].rows,prior=new Set(seen);
        const local=new Set(),old=new Set(),newHits=new Set(),hits=new Set();
        let repeated=0,first=0;
        const all=index<2?original:fixed;
        for(const row of rows){
            const [id,screen,,frame,mask,evidence,proposal]=row;
            const key=task+"/"+id;
            need(/^[a-f0-9]{64}$/.test(screen)&&screen===frame,"hash");
            if(index===2||index===3)need(screens[key]===screen,"replay");
            else need(!(key in screens),"overlapping seed");
            screens[key]=screen;
            const value=JSON.stringify([mask,evidence,proposal]);
            if(all.has(screen))need(all.get(screen)===value,"same frame changed proposal");
            all.set(screen,value);
            local.add(screen);
            const earlier=prior.has(screen);
            if(earlier){old.add(screen);repeated++}
            else if(row[12]){newHits.add(screen);first++}
            if(row[12])hits.add(screen);
            seen.add(screen);
        }
        const summary={drawn:rows.length,images:local.size,alreadySeen:old.size,repeatDraws:repeated,
           newDraws:rows.length-repeated,newDrawHits:first,newImages:local.size-old.size,newImageHits:newHits.size,
           imagesWithAnySuccess:hits.size};
        if(rows.every(r=>r[12])&&!packet.results.shuffle[task].timeout){
            const counts={};
            for(const r of rows)counts[r[6]]=(counts[r[6]]||0)+1;
            const {hist,cycles:total,mean}=cycles(Object.values(counts)),k=packet.results.shuffle[task].ok;
            summary.matchReference={classes:counts,uniformCycleMean:mean,cycles:total,actualShuffle:k,
               cyclesWithSameMatchCount:hist[k],zeroMatchCycles:hist[0],
               sameMatchProportion:Number(hist[k])/Number(total),perTrialMean:mean/rows.length};
        }
        byTask[task]=summary;
    }
    cohorts.push({schema,mode,witness,byTask});
 }
 return {uniqueScreens:seen.size,cohorts};
};
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    if(process.argv[2]==="--selftest")console.log(JSON.stringify(exactTest(cycles)));
    else{
        const panels=process.argv.slice(2).map(k=>JSON.parse(fs.readFileSync(k,"utf8")));
        console.log(JSON.stringify(compare(panels,sha)));
    }
}
