function shape(pos,bad,axis,byClass,maxErrors){
    // A positive costs the set of negatives forced by monotonicity.
    const pop=z=>{let i=0;for(;z;z&=z-1n)i++;return i};
    const cost=pos.map(b=>bad.reduce((bits,a,i)=>
        dominates(a,b,axis,byClass)?bits|(1n<<BigInt(i)):bits,0n));
    const masks=new Set([0n]);
    for(const fee of new Set(cost)){
        if(!fee||pop(fee)>maxErrors)continue;
        for(const old of masks){
            const next=old|fee;
            if(pop(next)<=maxErrors)masks.add(next);
        }
        need(masks.size<=500000,"too many unions");
    }
    const best=Array(maxErrors+1).fill(0);
    for(const mask of masks){
        const k=pop(mask),value=cost.filter(x=>(x&mask)===x).length;
        if(value>best[k])best[k]=value;
    }
    for(let j=1;j<best.length;j++)best[j]=Math.max(best[j],best[j-1]);
    return {unions:masks.size,best};
}
"use strict";
// Post-seal checks only. This file does not make or tune predictions.
function need(ok,label){if(!ok)throw Error(label)}
function dominates(a,b,axis,byClass){
    if(a.m>b.m||byClass&&a.d!==b.d)return false;
    const ratio=(m,n,u,v)=>BigInt(n-m)*BigInt(Math.max(1,u+v))>=BigInt(v-u)*BigInt(Math.max(1,m+n));
    const larger=(x,y)=>ratio(a.m,x,b.m,y);
    if(axis==="min")return larger(Math.min(a.n,a.u),Math.min(b.n,b.u));
    if(axis==="separate")return larger(a.n,b.n)&&larger(a.u,b.u);
    if(axis==="digitOnly")return larger(a.n,b.n);
    throw Error("mode");
}
function upper(pos,bad,axis,byClass){
    const kept=pos.filter(x=>!bad.some(t=>dominates(t,x,axis,byClass)));
    const emit=x=>kept.some(t=>dominates(x,t,axis,byClass));
    need(!bad.some(emit)&&pos.filter(emit).length===kept.length,"witness");
    return kept.length;
}
function classify(v){
    if(!v)return {d:10,yes:10,veto:10};
    need(v.length===14&&v.every(x=>Number.isInteger(x)&&0<=x&&x<=2**26),"cost vector");
    const [m,n]=v.slice(0,10).sort((a,b)=>a-b);
    const d=v.indexOf(m),u=Math.min(...v.slice(10));
    const yes=m<=11408507&&1000*(n-m)>35*(n+m)?d:10;
    return {d,m,n,u,yes,veto:1000*(u-m)>35*(u+m)?yes:10};
}
function bounds(rows,panel){
    const pos=rows.filter((x,i)=>x.d!==10&&x.d===panel[i].label);
    const errors=rows.filter((x,i)=>x.d!==10&&x.d!==panel[i].label&&panel[i].kind==="digit");
    const unknown=rows.filter((x,i)=>x.d!==10&&panel[i].kind==="known");
    const novel=rows.filter((x,i)=>x.d!==10&&panel[i].kind==="novel");
    const limits={eligible:pos.length};
    for(const byClass of [false,true]){
        const range={};
        for(const axis of ["digitOnly","min","separate"]){
            const withoutUnknown=upper(pos,errors,axis,byClass);
            const known=upper(pos,errors.concat(unknown),axis,byClass);
            const all=upper(pos,errors.concat(unknown,novel),axis,byClass);
            need(withoutUnknown>=known&&known>=all,"more constraints");
            range[axis]=[withoutUnknown,known,all];
            const profile=shape(pos,errors.concat(unknown,novel),axis,byClass,6);
            need(all===profile.best[0],"zero budget");
            range[axis+"Budget"]=profile;
        }
        for(let j=0;j<3;j++)need(range.separate[j]>=range.min[j]&&
                                    range.separate[j]>=range.digitOnly[j],"projection");
        limits[byClass?"byDigit":"shared"]=range;
    }
    return limits;
}
function groupStats(indices,predictions,panel){
    const counts={};
    for(const [key,values] of Object.entries(predictions)){
        const xs=[0,0,0,0,0,0,0];
        for(const i of indices){
            const d=values[i],{kind,label}=panel[i],accepted=d!==10;
            if(kind==="digit")xs[!accepted?2:d===label?0:1]++;
            else xs[(kind==="known"?3:5)+Number(!accepted)]++;
        }
        counts[key]=xs;
    }
    return counts;
}
function contrast(indices,a,b,panel){
    const changes={gained:0,lost:0,oldSlotToNew:0,wrongStopped:0,wrongAdded:0,
                   knownStopped:0,knownAdded:0,novelStopped:0,novelAdded:0};
    for(const i of indices){
        const d=a[i],v=b[i],{kind,label}=panel[i];
        if(kind==="digit"){
            changes.gained+=Number(d!==label&&v===label);
            changes.lost+=Number(d===label&&v!==label);
            changes.oldSlotToNew+=Number(d!==10&&v!==10&&d!==v);
            changes.wrongStopped+=Number(d!==10&&d!==label&&v===10);
            changes.wrongAdded+=Number(d===10&&v!==10&&v!==label);
        }else{
            changes[kind+"Stopped"]+=Number(d!==10&&v===10);
            changes[kind+"Added"]+=Number(d===10&&v!==10);
        }
    }
    return changes;
}
function analyze(panel,p,sha){
    const vocabulary="zero one two three four five six seven eight nine cancel no stop undo ok left rotate down".split(" ");
    const items=panel.exam.map((r,i)=>[sha(panel.order+r.sha),{...r,word:vocabulary[i%18]}]).sort().map(t=>t[1]);
    need(items.length===108&&p.rows.length===108&&p.evidence.length===108,"records");
    const ids=items.map((_,i)=>i);
    const pred=Object.fromEntries(p.heads.map((name,j)=>[name,p.rows.map(row=>row[j])]));
    const rows3=[],rows6=[],improved=Array(14).fill(0);
    let valid=0,changedDigit=0,winCostReduced=0;
    for(const [i,entry] of p.evidence.entries()){
        if(entry){
            const [a,b,v,w]=entry;
            need([a,b].every(x=>Number.isInteger(x)&&x>=0&&x<60),"nearest");
            need(pred.static[i]===Math.trunc(a/2)%10&&pred.nearest[i]===Math.trunc(b/2)%10,"projection");
            valid++;
            for(let k=0;k<14;k++){
                need(w[k]<=v[k],"order statistic");
                improved[k]+=Number(w[k]<v[k]);
            }
        }
        const s=classify(entry&&entry[2]),l=classify(entry&&entry[3]);
        rows3.push(s);rows6.push(l);
        changedDigit+=Number(s.d!==l.d);
        winCostReduced+=Number(entry&&s.m>l.m||false);
        for(const [r,suffix] of [[s,3],[l,6]]){
            need(pred["balanced"+suffix][i]===r.d&&pred["pos"+suffix][i]===r.yes&&
                 pred["veto"+suffix][i]===r.veto,"proposal");
        }
    }
    need(p.comparisons===168*valid&&p.valid===valid,"cost");
    const contrasts={};
    for(const [x,y] of [["balanced3","balanced6"],["balanced3","pos3"],["balanced6","pos6"],
                        ["pos3","veto3"],["pos6","veto6"],["pos3","pos6"],["veto3","veto6"],["pos3","veto6"]])
        contrasts[x+"_"+y]=contrast(ids,pred[x],pred[y],items);
    const bySpeaker=[];
    for(const group of Array.from(new Set(items.map(r=>r.group))).sort((a,b)=>a-b)){
        const subset=ids.filter(i=>items[i].group===group);
        need(subset.length===18,"family");
        bySpeaker.push(groupStats(subset,pred,items));
    }
    const word={};
    for(const kind of ["digit","known","novel"]){
        const filtered=ids.filter(i=>items[i].kind===kind);
        const selected=k=>filtered.filter(i=>pred[k][i]!==10);
        const tags=Object.keys(pred).map(k=>[k,Array.from({length:10},(_,d)=>
            selected(k).filter(i=>kind==="digit"?items[i].label===d&&pred[k][i]===d:pred[k][i]===d).length)]);
        word[kind]=Object.fromEntries(tags);
    }
    const byWord={};
    for(const name of vocabulary){
        const ix=ids.filter(i=>items[i].word===name);
        need(ix.length===6,"word coverage");
        byWord[name]=Object.fromEntries(Object.keys(pred).map(k=>{
            const attempted=ix.filter(i=>pred[k][i]!==10);
            const correct=attempted.filter(i=>pred[k][i]===items[i].label);
            return [k,[attempted.length,correct.length]];
        }));
    }
    return {valid,improved,changedDigit,winCostReduced,byWord,overall:groupStats(ids,pred,items),bySpeaker,contrasts,word,
            frontier3:bounds(rows3,items),frontier6:bounds(rows6,items)};
}
function tests(){
    const rows=Array.from({length:8},(_,i)=>{
        const m=1+(i&1),n=m*(1+((i>>1)&1)),u=m*(1+((i>>2)&1));
        return {m,n,u,d:i%3};
    });
    let checked=0;
    for(const mode of ["digitOnly","min","separate"])for(const typed of [false,true]){
        const feasible=[];
        const inside=(mask,i)=>Boolean(mask&(1<<i));
        for(let mask=0;mask<256;mask++){
            if(rows.every((b,i)=>!inside(mask,i)||rows.every((a,j)=>!dominates(a,b,mode,typed)||inside(mask,j))))
                feasible.push(mask);
        }
        for(let mask=0;mask<256;mask++){
            const yes=rows.filter((_,i)=>inside(mask,i)),no=rows.filter((_,i)=>!inside(mask,i));
            const best=Math.max(...feasible.filter(box=>(box&mask)===box)
                .map(box=>rows.filter((_,i)=>inside(box,i)).length));
            need(upper(yes,no,mode,typed)===best,"enumeration");
            const curve=shape(yes,no,mode,typed,6);
            for(let k=0;k<=6;k++){
                const count=(bits)=>rows.filter((_,i)=>inside(bits,i)).length;
                const oracle=Math.max(...feasible.filter(box=>count(box&~mask)<=k).map(box=>count(box&mask)));
                need(curve.best[k]===oracle,"budget");
            }
            checked++;
        }
    }
    return {checked,budgetChecks:7*checked};
}
function rebuild(evidence,meta,version,sha){
    const canon=x=>Array.isArray(x)?x.map(canon):x&&typeof x==="object"?
      Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])])):x;
    const check=(v,spec)=>{
        const raw=JSON.stringify(canon(v))+"\n";
        need(raw.length===spec.bytes&&sha(raw)===spec.sha256,"sealed bytes");
        return spec.sha256;
    };
    const heads=["static","nearest","balanced3","balanced6","pos3","veto3","pos6","veto6"];
    const rows=evidence.map(q=>{
        if(!q)return Array(8).fill(10);
        const a=classify(q[2]),b=classify(q[3]);
        return [Math.trunc(q[0]/2)%10,Math.trunc(q[1]/2)%10,a.d,b.d,a.yes,a.veto,b.yes,b.veto];
    });
    const p={signal:meta.queries.sha256,source:meta.files["saycomp_infer.py"],weights:meta.bank.sha256,vm:meta.vm,
             heads,rows,evidence,valid:evidence.filter(Boolean).length,comparisons:168*evidence.filter(Boolean).length,
             per_head:{static:60,nearest:60,balanced3:60,balanced6:120,pos3:60,veto3:84,pos6:120,veto6:168},prior:meta.prior};
    const anchor=check(p,meta.prediction),proposal=check({anchor,heads,rows},meta.offer);
    let restored=0;
    const txs=new Set();
    const entries=rows.map((line,i)=>line.map((d,j)=>{
        if(d===10)return null;
        const tx=sha(JSON.stringify(["test-memory","add",anchor,heads[j],i,d,1]));
        need(!txs.has(tx),"non-unique trial");txs.add(tx);
        const table=Array(10).fill(100),before=sha(JSON.stringify(table));
        table[d]++;restored++;
        return [d,tx,sha(JSON.stringify(table)),before];
    }));
    const denied={absent:rows.length*heads.length,empty:rows.length*heads.length-restored};
    for(const k of ["batch","wrong_head","index","slot","operation","quantity","external","unsupported",
                    "repeat","after_undo"])denied[k]=restored;
    const receipt={anchor,proposal,rows:entries,denied,restored,sqlite:version,external_calls:0,devices:0};
    check(receipt,meta.receipt);
    return {prediction:p,receipt};
}
function verify(evidence,meta,panel,scores,independent,version,sha){
    const {prediction:p,receipt:q}=rebuild(evidence,meta,version,sha);
    need(sha(panel)==="5f10e85659ee1cb36b17c71e104d4a70367748697372bdae62c9d2ccc7558d0a"&&p.vm.rank===648&&
         scores.prediction===q.anchor&&scores.proposal===q.proposal&&scores.receipt===meta.receipt.sha256&&
         p.weights===scores.weights&&p.signal===scores.signal,"identity");
    need(q.restored===scores.stored_and_reversed&&q.restored===independent.stored&&
         [scores,independent].every(r=>Object.entries(q.denied).every(([k,n])=>r.denied[k]===n)),"transactions");
    const result=analyze(JSON.parse(panel),p,sha);
    const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
    const stats=(t,unit)=>{
        const [d,u,n]=["digit","known","novel"].map(k=>unit===null?t[k].total:t[k].groups[unit]);
        return [d.correct,d.wrong,d.abstain,u.unknown_stored,u.abstain,n.unknown_stored,n.abstain];
    };
    for(const [k,v] of Object.entries(result.overall)){
        const t=scores.heads[k];
        need(equal(v,stats(t,null)),"totals");
        for(const [j,r] of result.bySpeaker.entries())need(equal(r[k],stats(t,6+j)),"speaker");
        for(const kind of ["digit","known","novel"]){
            const x=t[kind].total;
            need(equal(independent.summaries[k][kind],[x.n,x.correct,x.wrong,x.abstain,x.unknown_stored,x.strict]),"audit");
        }
    }
    return {controls:tests(),digests:{prediction:q.anchor,offer:q.proposal,receipt:meta.receipt.sha256,sqlite:version,
            uniqueTransactions:q.restored},...result};
}
if(typeof module!=="undefined")module.exports={analyze,groupStats,contrast};
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const read=p=>fs.readFileSync(path.join(__dirname,p),"utf8");
    const json=k=>JSON.parse(read("saycomp_"+k+".json"));
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    console.log(JSON.stringify(verify(json("evidence"),json("seal"),read("saycomp_panel.json"),
                                      json("scores"),json("independent"),"3.45.1",sha)));
}
