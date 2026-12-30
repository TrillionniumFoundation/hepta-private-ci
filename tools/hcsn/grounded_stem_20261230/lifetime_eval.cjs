"use strict";
function evaluate(P,read,hash,files){
    const assert=(v,msg)=>{if(!v)throw Error(msg)};
    const inputs={},ids=new Set(),seen=new Set(), learned=new Set();
    const rounded=z=>Number(z.toFixed(12));
    const global=(w,h)=>{
        let s=P.prior[h*16], n=12;
        for(let i=h*16;i<h*16+16;i+=2){s+=w[i];n+=w[i]+w[i+1]}
        return s/n;
    };
    function get(id) {
        const cfg=files[id], src=read(id);
        const bytes=unescape(encodeURIComponent(src)).length;
        assert(bytes===cfg.size,"wrong file size "+id);
        const dialogs=JSON.parse(src), tm=id==="food"||id==="music";
        assert(Array.isArray(dialogs)&&dialogs.length>0,"empty");
        const result=[];
        let sameId=0,sameTranscript=0,seenFood=0;
        for(const d of dialogs) {
            const name=d[tm?"conversation_id":"dialogue_id"];
            assert(typeof name==="string","id");
            if(ids.has(name))sameId++;
            ids.add(name);
            const turns=d[tm?"utterances":"turns"].map(t=>{
                const role=t.speaker==="USER"?"U":t.speaker===(tm?"ASSISTANT":"SYSTEM")?"S":"?";
                return [role,t[tm?"text":"utterance"]];
            });
            const k=hash(JSON.stringify(turns));
            if(seen.has(k))sameTranscript++;
            if(learned.has(k))seenFood++;
            seen.add(k);
            if(id==="food")learned.add(k);
            result.push(P.project(turns));
        }
        inputs[id]={size:bytes,sha256:hash(src),dialogs:result.length,sameId,sameTranscript,seenFood};
        return result;
    }
    function stats() {
        return {n:0,yes:0,nll:0,bs:0,mis:0,bins:Array.from({length:10},()=>[0,0,0])};
    }
    const loss=(p,y)=>-Math.log(y?p:1-p);
    function add(s,p,y) {
        assert(0<p&&p<1,"probability");
        s.n++;s.yes+=y;s.nll+=loss(p,y);s.bs+=(p-y)**2;
        s.mis+=Number(Number(p>=.5)!==y);
        const b=s.bins[Math.floor(p*10)];b[0]++;b[1]+=y;b[2]+=p;
    }
    function summary(s){
        assert(s.n>0,"no events");
        const ece=s.bins.reduce((a,[,y,p])=>a+Math.abs(y-p),0)/s.n;
        return {n:s.n,yes:s.yes,nll:rounded(s.nll/s.n),brier:rounded(s.bs/s.n),
            error:rounded(s.mis/s.n),ece:rounded(ece),bins:s.bins.map(([n,y,p])=>[n,y,rounded(p)])};
    }
    function paired(rows) {
        let state=15338537;
        const draw=()=>{state=(Math.imul(state,1664525)+1013904223)>>>0;return state/4294967296;};
        const delta=[[],[]];
        for(let b=0;b<2048;b++){
            let n=0,a=0,v=0;
            for(let i=0;i<rows.length;i++){
                const r=rows[Math.floor(draw()*rows.length)];n+=r[0];a+=r[1];v+=r[2];
            }
            assert(n>0,"resampling");delta[0].push(a/n);delta[1].push(v/n);
        }
        return delta.map(x=>{x.sort((a,b)=>a-b);return [rounded(x[51]),rounded(x[1996])];});
    }
    const arms=["flat","prior","global","edit","slow","forget","attention"];
    let w=P.empty(),zero=P.empty(),edits=0,changed=0,checkpoints=[];
    function run(dialogs,train) {
        const metrics=Object.fromEntries(arms.map(k=>[k,[stats(),stats()]]));
        const by=Array.from({length:8},()=>[0,0,0]),pair=[],pairGlobal=[];
        let attentionMatches=0,slowChanges=0,miss=0;
        const before=JSON.stringify(w);
        for(const dialog of dialogs) {
            const rows=[],d=[dialog.length,0,0],g=d.slice();
            for(const {c,slow,forget,masked,x,y} of dialog){
                by[c][0]++;by[c][1]+=x;by[c][2]+=y;
                rows.push([c,x,y]);attentionMatches+=Number(masked===c);
                slowChanges+=Number(slow!==c);miss+=Number(w[2*c]+w[2*c+1]===0);
                for(let h=0;h<2;h++) {
                    const truth=h?y:x, preds={flat:.5,prior:P.prob(zero,c,h),global:global(w,h),
                        edit:P.prob(w,c,h),slow:P.prob(w,slow,h),forget:P.prob(w,forget,h),
                        attention:P.prob(w,masked,h)};
                    for(const k of arms)add(metrics[k][h],preds[k],truth);
                    d[1+h]+=loss(preds.edit,truth)-loss(preds.prior,truth);
                    g[1+h]+=loss(preds.edit,truth)-loss(preds.global,truth);
                }
            }
            pair.push(d);pairGlobal.push(g);
            if(train) {
                const original=JSON.stringify(w),child=P.patch(w,rows);
                assert(original===JSON.stringify(w),"parent drift");
                changed+=child.reduce((n,x,i)=>n+Number(x!==w[i]),0);
                w=child;edits++;
                if(edits%128===0)checkpoints.push({edits,state:w.slice()});
            }
        }
        if(!train)assert(before===JSON.stringify(w),"test write");
        const m=Object.fromEntries(arms.map(k=>[k,metrics[k].map(summary)]));
        const vsPrior=train?null:paired(pair), vsGlobal=train?null:paired(pairGlobal);
        const eligible=!train&&[0,1].every(h=>vsPrior[h][1]<0 && vsGlobal[h][1]<0 &&
            ["prior","global"].every(b=>m.edit[h].brier<m[b][h].brier&&m.edit[h].ece<=m[b][h].ece));
        return {nDialogs:dialogs.length,by,attentionMatches,slowChanges,unseenContext:miss,m,vsPrior,vsGlobal,eligible};
    }
    const food=run(get("food"),true);
    const patch=w.slice(), music=run(get("music"),false);
    const woz=run(get("woz1").concat(get("woz2")),false);
    assert(JSON.stringify(w)===JSON.stringify(patch),"hold mutation");
    const controls=[];
    for(const [id,call] of [
        ["fraction",()=>P.patch(w,[[.5,1,0]])],
        ["context",()=>P.patch(w,[[8,1,1]])],
        ["nest",()=>P.patch(w,[[0,0,1]])],
        ["malformed",()=>P.patch(w,[[0,1,-1]])],
        ["shape",()=>P.patch(w.slice(1),[])],
        ["over",()=>{const a=P.empty();a[0]=a[16]=65536;P.patch(a,[[0,1,1]])}],
        ["speaker",()=>P.stream()("X","")],
        ["invalid_text",()=>P.stream()("U",null)]
    ]){let denied=false;try{call()}catch{denied=true}assert(denied,id);controls.push(id)}
    const cross=inputs.music.seenFood+inputs.woz1.seenFood+inputs.woz2.seenFood;
    const eligible=!cross&&music.eligible&&woz.eligible;
    w=zero;
    assert(w.every(v=>v===0)&&JSON.stringify(patch)===JSON.stringify(P.patch(zero,
        food.by.flatMap(([n,x,y],c)=>Array.from({length:n},(_,i)=>[c,Number(i<x),Number(i<y)])))),"rollback");
    return {schema:"conversation_lifetime.1",inputs,prior:P.prior,weights:P.weights,edits,changed,
        checkpoints,patch,rollback:w,controls,food,music,woz,eligible,realActions:0,modelPromotion:false};
}
if(typeof module!=="undefined")module.exports=evaluate;
if(typeof require!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const sources=require("./lifetime_sources.json"),P=require("./lifetime_model.cjs")();
    const data=process.argv[2];
    const res=evaluate(P,k=>fs.readFileSync(path.join(data,k+".json"),"utf8"),
        s=>crypto.createHash("sha256").update(s).digest("hex"),sources);
    console.log(JSON.stringify(res));
}
